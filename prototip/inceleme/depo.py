"""#17 Katman A/B ve #18 insan incelemesi kuyruğu için yerel karar deposu."""
from __future__ import annotations

import csv
import json
import threading
from datetime import datetime, timezone
from pathlib import Path

from prototip.birlesik.akisi import (
    INCELEME_KUYRUGU_SUTUNLARI,
    KATMAN_A_SUTUNLARI,
    TUM_ALAN_SIRASI,
)

BEKLEYEN_KARAR = "insan incelemesi gerekli"
KABUL_KARARLARI = {"otomatik kabul", "incelemede onaylandi", "incelemede duzeltildi"}
GECERLI_ISLEMLER = {"onayla", "duzelt", "bos", "coklu", "okunaksiz", "goruntu_eksik"}
OLCEK_GECERLI_SIKLAR = {"1", "2", "3", "4", "5"}
BOS_DEGER_ISLEMLERI = {
    "bos": "boş",
    "okunaksiz": "okunaksız",
    "goruntu_eksik": "görüntü eksik",
}

ONCELIK_1_GEREKCELERI = {
    "eksik_sayfa",
    "yinelenen_sayfa",
    "belirsiz_eslesme",
    "sayfa_tipi_belirsiz",
    "yerlesim_belirsiz",
}

KATMAN_B_SUTUNLARI = (
    ["form_id", "sablon_surumu", "birlesik_form_sayisi"]
    + list(TUM_ALAN_SIRASI)
    + ["otomatik_kabul_sayisi", "inceleme_sayisi", "eksik_alan_sayisi",
       "sayfa_sira_hatasi", "kaynak_girdi"]
)


def _oncelik_hesapla(satir: dict) -> int:
    """#18 dört aşamalı öncelik: 1=sayfa/form, 2=ölçek, 3=kısa alan, 4=açık uçlu."""
    if satir.get("bolum") == "form" or satir.get("inceleme_gerekcesi") in ONCELIK_1_GEREKCELERI:
        return 1
    if satir.get("bolum") == "olcek":
        return 2
    if satir.get("bolum") == "ust_bilgi":
        return 3
    return 4


def _csv_yaz(yol: Path, sutunlar: tuple[str, ...] | list[str], satirlar: list[dict]) -> None:
    with open(yol, "w", encoding="utf-8-sig", newline="") as f:
        yazici = csv.DictWriter(f, fieldnames=sutunlar, extrasaction="ignore")
        yazici.writeheader()
        for s in satirlar:
            yazici.writerow({k: ("" if s.get(k) is None else s.get(k)) for k in sutunlar})


def _bos_none(deger: str | None) -> str | None:
    if deger is None or deger == "":
        return None
    return deger


def _olcek_tek_dogrula(deger: str | None) -> str:
    """Tek seçimli ölçek değerinin 1–5 arasında olduğunu doğrular."""
    temiz = "" if deger is None else str(deger).strip()
    if temiz not in OLCEK_GECERLI_SIKLAR:
        raise ValueError("Ölçek tek seçim değeri 1 ile 5 arasında olmalıdır")
    return temiz


def _olcek_coklu_dogrula(deger: str | None) -> str | None:
    """Çoklu ölçek değerinin en az iki farklı 1–5 şık kodundan oluştuğunu doğrular."""
    if deger is None or str(deger).strip() == "":
        return None
    parcalar = [p.strip() for p in str(deger).split(";")]
    if (
        len(parcalar) < 2
        or any(p not in OLCEK_GECERLI_SIKLAR for p in parcalar)
        or len(set(parcalar)) != len(parcalar)
    ):
        raise ValueError(
            "Ölçek çoklu değeri noktalı virgülle ayrılmış en az iki farklı 1–5 şık kodu olmalıdır"
        )
    return ";".join(sorted(parcalar, key=int))


class IncelemeDeposu:
    """Katman A kayıtlarını yükler, #18 inceleme kararlarını işler ve Katman A/B/Kuyruk yazar."""

    def __init__(
        self,
        cikti_klasoru: Path | str,
        goruntu_kokleri: list[Path | str] | None = None,
    ) -> None:
        self.cikti_klasoru = Path(cikti_klasoru)
        if not self.cikti_klasoru.is_dir():
            raise FileNotFoundError(f"Çıktı klasörü bulunamadı: {self.cikti_klasoru}")

        kokler = [self.cikti_klasoru.resolve()]
        for kok in goruntu_kokleri or []:
            cozulen = Path(kok).resolve()
            if cozulen not in kokler:
                kokler.append(cozulen)
        self.goruntu_kokleri = kokler
        self._kilit = threading.Lock()

        self.satirlar: list[dict] = self._satirlari_yukle()
        self._mevcut_sira_hatasi: dict[str, bool] = self._katman_b_sira_hatasi_oku()

    def _katman_b_sira_hatasi_oku(self) -> dict[str, bool]:
        yol = self.cikti_klasoru / "katman_b.csv"
        if not yol.is_file():
            return {}
        sonuc: dict[str, bool] = {}
        with open(yol, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                fid = r.get("form_id")
                if fid:
                    sonuc[fid] = str(r.get("sayfa_sira_hatasi", "")).lower() == "true"
        return sonuc

    def _satirlari_yukle(self) -> list[dict]:
        jsonl_yol = self.cikti_klasoru / "katman_a.jsonl"
        if jsonl_yol.is_file():
            with open(jsonl_yol, encoding="utf-8") as f:
                return [json.loads(satir) for satir in f if satir.strip()]

        csv_yol = self.cikti_klasoru / "katman_a.csv"
        if csv_yol.is_file():
            satirlar: list[dict] = []
            with open(csv_yol, encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    sayfa_raw = r.get("sayfa_no", "")
                    guven_raw = r.get("guven_puani", "")
                    satirlar.append({
                        "form_id": r["form_id"],
                        "sablon_surumu": r["sablon_surumu"],
                        "sayfa_no": int(sayfa_raw) if sayfa_raw else None,
                        "bolum": r["bolum"],
                        "alan_kodu": r["alan_kodu"],
                        "ham_deger": _bos_none(r.get("ham_deger")),
                        "norm_deger": _bos_none(r.get("norm_deger")),
                        "son_deger": _bos_none(r.get("son_deger")),
                        "durum": r["durum"],
                        "guven_puani": float(guven_raw) if guven_raw else None,
                        "inceleme_karari": r["inceleme_karari"],
                        "inceleme_gerekcesi": _bos_none(r.get("inceleme_gerekcesi")),
                        "duzelten_kullanici": _bos_none(r.get("duzelten_kullanici")),
                        "duzeltme_zamani_utc": _bos_none(r.get("duzeltme_zamani_utc")),
                        "kaynak_goruntu": r.get("kaynak_goruntu", ""),
                        "kirpim_referansi": _bos_none(r.get("kirpim_referansi")),
                    })
            return satirlar

        raise FileNotFoundError(
            f"{self.cikti_klasoru} içinde katman_a.jsonl veya katman_a.csv bulunamadı"
        )

    def _kuyruk_olustur(self, oncelik: int | None = None) -> list[dict]:
        sonuc: list[dict] = []
        for s in self.satirlar:
            if s.get("inceleme_karari") != BEKLEYEN_KARAR:
                continue
            p = _oncelik_hesapla(s)
            if oncelik is not None and p != oncelik:
                continue
            kopya = {"oncelik": p}
            kopya.update(s)
            sonuc.append(kopya)
        sonuc.sort(key=lambda r: (r["oncelik"], r["form_id"], r["alan_kodu"]))
        return sonuc

    def kuyruk(self, oncelik: int | None = None) -> list[dict]:
        """Bekleyen inceleme satırlarını #18 öncelik sırasıyla döndür."""
        with self._kilit:
            return self._kuyruk_olustur(oncelik=oncelik)

    def ozet(self) -> dict:
        """Genel ilerleme ve öncelik dağılımı özeti."""
        with self._kilit:
            dagilim = {"1": 0, "2": 0, "3": 0, "4": 0}
            otomatik = onay = duzelt = bekleyen = 0
            for s in self.satirlar:
                karar = s.get("inceleme_karari")
                if karar == "otomatik kabul":
                    otomatik += 1
                elif karar == "incelemede onaylandi":
                    onay += 1
                elif karar == "incelemede duzeltildi":
                    duzelt += 1
                else:
                    bekleyen += 1
                    dagilim[str(_oncelik_hesapla(s))] += 1
            return {
                "toplam": len(self.satirlar),
                "otomatik_kabul": otomatik,
                "incelemede_onaylandi": onay,
                "incelemede_duzeltildi": duzelt,
                "bekleyen": bekleyen,
                "oncelik_dagilimi": dagilim,
            }

    def _katman_b_satirlari(self) -> list[dict]:
        form_sirasi: list[str] = []
        gruplar: dict[str, list[dict]] = {}
        for s in self.satirlar:
            fid = s["form_id"]
            if fid not in gruplar:
                form_sirasi.append(fid)
                gruplar[fid] = []
            gruplar[fid].append(s)

        b_satirlari: list[dict] = []
        for fid in form_sirasi:
            fs = gruplar[fid]
            ilk = fs[0]
            alan_harita = {r["alan_kodu"]: r for r in fs}
            form_satiri = alan_harita.get("FORM_ESLESME")
            birlesik = 0 if (form_satiri is not None or any(r.get("bolum") == "form" for r in fs)) else 1

            satir: dict = {
                "form_id": fid,
                "sablon_surumu": ilk["sablon_surumu"],
                "birlesik_form_sayisi": birlesik,
            }
            for kod in TUM_ALAN_SIRASI:
                kayit = alan_harita.get(kod)
                satir[kod] = (
                    kayit["son_deger"]
                    if (kayit and kayit["inceleme_karari"] in KABUL_KARARLARI)
                    else None
                )

            satir["otomatik_kabul_sayisi"] = sum(
                1 for r in fs if r["bolum"] != "form" and r["inceleme_karari"] == "otomatik kabul"
            )
            satir["inceleme_sayisi"] = sum(
                1 for r in fs if r["inceleme_karari"] == BEKLEYEN_KARAR
            )
            satir["eksik_alan_sayisi"] = sum(
                1 for r in fs if r["durum"] == "görüntü eksik"
            )
            satir["sayfa_sira_hatasi"] = self._mevcut_sira_hatasi.get(fid, False)
            satir["kaynak_girdi"] = ilk.get("kaynak_goruntu", "")
            b_satirlari.append(satir)
        return b_satirlari

    def _disa_aktar_kilitli(self) -> None:
        with open(self.cikti_klasoru / "katman_a.jsonl", "w", encoding="utf-8") as f:
            for s in self.satirlar:
                f.write(json.dumps(s, ensure_ascii=False) + "\n")
        _csv_yaz(self.cikti_klasoru / "katman_a.csv", KATMAN_A_SUTUNLARI, self.satirlar)
        _csv_yaz(
            self.cikti_klasoru / "inceleme_kuyrugu.csv",
            INCELEME_KUYRUGU_SUTUNLARI,
            self._kuyruk_olustur(),
        )
        _csv_yaz(
            self.cikti_klasoru / "katman_b.csv",
            KATMAN_B_SUTUNLARI,
            self._katman_b_satirlari(),
        )

    def karar_kaydet(
        self,
        form_id: str,
        alan_kodu: str,
        islem: str,
        operator: str,
        son_deger: str | None = None,
        durum: str | None = None,
    ) -> dict:
        """Operatör kararını uygula; `ham_deger` ve `guven_puani` değişmez kalır (#18)."""
        if not operator or not operator.strip():
            raise ValueError("Operatör kimliği boş olamaz")
        if islem not in GECERLI_ISLEMLER:
            raise ValueError(f"Geçersiz inceleme işlemi: {islem}")

        with self._kilit:
            hedef = next(
                (s for s in self.satirlar if s["form_id"] == form_id and s["alan_kodu"] == alan_kodu),
                None,
            )
            if hedef is None:
                raise KeyError(f"Kayıt bulunamadı: {form_id} / {alan_kodu}")

            if hedef.get("bolum") == "form" or hedef.get("alan_kodu") == "FORM_ESLESME":
                raise ValueError(
                    "Sayfa eşleşmesi (FORM_ESLESME) kayıtları sıradan alan işlemleriyle kapatılamaz; "
                    "sayfalar ilişkilendirilip form yeniden okunmalıdır"
                )

            if islem in BOS_DEGER_ISLEMLERI:
                if son_deger is not None and str(son_deger).strip() != "":
                    raise ValueError(f"'{islem}' işlemi değer alamaz; son_deger boş olmalıdır")
                beklenen_durum = BOS_DEGER_ISLEMLERI[islem]
                if durum and durum != beklenen_durum:
                    raise ValueError(f"'{islem}' işlemi için geçersiz durum: {durum}")
                yeni_karar = "incelemede duzeltildi"
                yeni_durum = beklenen_durum
                yeni_deger: str | None = None
            elif islem == "coklu":
                if hedef["bolum"] != "olcek":
                    raise ValueError("Çoklu seçimi yalnızca ölçek alanlarında kullanılabilir")
                if durum and durum != "çoklu":
                    raise ValueError(f"'coklu' işlemi için geçersiz durum: {durum}")
                yeni_deger = _olcek_coklu_dogrula(son_deger)
                yeni_karar = "incelemede duzeltildi"
                yeni_durum = "çoklu"
            elif islem == "duzelt":
                if son_deger is None or str(son_deger).strip() == "":
                    raise ValueError("Düzeltme işlemi için geçerli bir değer girilmelidir")
                temiz = str(son_deger).strip()
                yeni_durum = durum or ("tek seçim" if hedef["bolum"] == "olcek" else "okunabilir")
                if yeni_durum in {"boş", "okunaksız", "görüntü eksik", "belirsiz"}:
                    raise ValueError(f"Düzeltme işlemi için geçersiz durum: {yeni_durum}")
                if hedef["bolum"] == "olcek":
                    if yeni_durum == "tek seçim":
                        yeni_deger = _olcek_tek_dogrula(temiz)
                    elif yeni_durum == "çoklu":
                        yeni_deger = _olcek_coklu_dogrula(temiz)
                    else:
                        raise ValueError(f"Ölçek alanı için geçersiz durum: {yeni_durum}")
                else:
                    if yeni_durum != "okunabilir":
                        raise ValueError(f"Metin alanı düzeltmesi için geçersiz durum: {yeni_durum}")
                    yeni_deger = temiz
                yeni_karar = "incelemede duzeltildi"
            else:  # islem == "onayla"
                onerilen_raw = (
                    hedef.get("norm_deger")
                    if hedef.get("norm_deger") not in (None, "")
                    else hedef.get("ham_deger")
                )
                onerilen_deger = None if onerilen_raw in (None, "") else str(onerilen_raw).strip()
                mevcut_durum = hedef.get("durum")
                varsayilan_onay_durumu = (
                    ("tek seçim" if hedef["bolum"] == "olcek" else "okunabilir")
                    if mevcut_durum == "belirsiz"
                    else mevcut_durum
                )

                onay_deger = son_deger if son_deger is not None else onerilen_raw
                if durum:
                    yeni_durum = durum
                else:
                    yeni_durum = varsayilan_onay_durumu

                if yeni_durum in {"boş", "okunaksız", "görüntü eksik"}:
                    if son_deger is not None and str(son_deger).strip() != "":
                        raise ValueError(f"'{yeni_durum}' durumunda son_deger boş olmalıdır")
                    yeni_deger = None
                elif hedef["bolum"] == "olcek":
                    if yeni_durum == "tek seçim":
                        yeni_deger = _olcek_tek_dogrula(onay_deger)
                    elif yeni_durum == "çoklu":
                        yeni_deger = _olcek_coklu_dogrula(onay_deger)
                    else:
                        raise ValueError(f"Ölçek alanı için geçersiz durum: {yeni_durum}")
                else:
                    if onay_deger in (None, "") or str(onay_deger).strip() == "":
                        raise ValueError("Onaylanacak önerilen değer yok; lütfen değer girin veya durum seçin")
                    yeni_deger = str(onay_deger).strip()

                deger_degisti = yeni_deger != onerilen_deger
                durum_degisti = bool(durum) and (yeni_durum != varsayilan_onay_durumu)
                yeni_karar = (
                    "incelemede duzeltildi"
                    if (deger_degisti or durum_degisti)
                    else "incelemede onaylandi"
                )

            hedef["inceleme_karari"] = yeni_karar
            hedef["durum"] = yeni_durum
            hedef["son_deger"] = yeni_deger
            hedef["duzelten_kullanici"] = operator.strip()
            hedef["duzeltme_zamani_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            self._disa_aktar_kilitli()
            return dict(hedef)

    def goruntu_yolu_dogrula(self, referans: str) -> Path | None:
        """Görsel yolunu yalnızca izinli kökler içinde çözer; dışarı kaçışı reddeder (#19)."""
        if not referans or not referans.strip():
            return None
        ref = referans.strip()
        # Koordinat kutusu referansı (ör. "310,204,1164,226") dosya değildir.
        if "," in ref and not any(sep in ref for sep in ("/", "\\")):
            return None

        ref_path = Path(ref)
        if ref_path.is_absolute():
            cozulen = ref_path.resolve()
            if not any(cozulen.is_relative_to(kok) for kok in self.goruntu_kokleri):
                raise PermissionError("İzinli klasör dışındaki görüntü yoluna erişim reddedildi")
            return cozulen if cozulen.is_file() else None

        if ".." in ref_path.parts:
            raise PermissionError("Üst dizin geçişi (..) içeren görüntü yolu reddedildi")

        for kok in self.goruntu_kokleri:
            aday = (kok / ref_path).resolve()
            if not aday.is_relative_to(kok):
                raise PermissionError("İzinli klasör dışındaki görüntü yoluna erişim reddedildi")
            if aday.is_file():
                return aday

            # Göreli yol alt klasör öneki içeriyorsa doğrudan dosya adıyla da kontrol et.
            if len(ref_path.parts) > 1:
                isim_aday = (kok / ref_path.name).resolve()
                if isim_aday.is_relative_to(kok) and isim_aday.is_file():
                    return isim_aday

        return None
