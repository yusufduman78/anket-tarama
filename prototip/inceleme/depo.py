"""#17 Katman A/B ve #18 insan incelemesi kuyruğu için yerel karar deposu."""
from __future__ import annotations

import csv
import json
import shutil
import tempfile
import threading
from collections.abc import Callable, Iterable
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from prototip.birlesik.akisi import (
    INCELEME_KUYRUGU_SUTUNLARI,
    KATMAN_A_SUTUNLARI,
    TUM_ALAN_SIRASI,
)
from prototip.birlesik.sozlesme_kirpici import sozlesme_alan_haritasi

BEKLEYEN_KARAR = "insan incelemesi gerekli"
KABUL_KARARLARI = {"otomatik kabul", "incelemede onaylandi", "incelemede duzeltildi"}
GECERLI_ISLEMLER = {"onayla", "duzelt", "bos", "coklu", "okunaksiz", "goruntu_eksik"}
OLCEK_GECERLI_SIKLAR = {"1", "2", "3", "4", "5"}
SECENEKLI_TURLER = {"olcek", "tek_secim", "evet_hayir", "coklu_secim"}
COKLU_KABUL_TURLERI = {"coklu_secim"}
VARSAYILAN_OLCEK_SECENEKLER = [{"kod": str(i), "etiket": str(i)} for i in range(1, 6)]
INCELEME_GUNLUGU = "inceleme_gunlugu.jsonl"
# Geri alma ve karar süresi için her kararın önceki/sonraki hâli bu alanlarla günlüğe yazılır (#103).
KARAR_DURUM_ALANLARI = (
    "inceleme_karari",
    "durum",
    "son_deger",
    "duzelten_kullanici",
    "duzeltme_zamani_utc",
)
EN_UZUN_KARAR_SURESI_SN = 24 * 60 * 60  # bundan uzun süre kart açık bırakılmış sayılır, süre yazılmaz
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
    "tekrarlanan_sayfa",
    "kose_bulunamadi",
    "kose_tutarsiz",
    "optik_kod_okunamadi",
    "nusha_kodu_okunamadi",
    "farkli_nusha_kodlari",
    "tekrarlanan_nusha",
}

KATMAN_B_SUTUNLARI = (
    ["form_id", "sablon_surumu", "birlesik_form_sayisi"]
    + list(TUM_ALAN_SIRASI)
    + ["otomatik_kabul_sayisi", "inceleme_sayisi", "eksik_alan_sayisi",
       "sayfa_sira_hatasi", "kaynak_girdi"]
)


def _oncelik_hesapla(satir: dict, soru_turu: str | None = None) -> int:
    """#18 dört aşamalı öncelik: 1=sayfa/form, 2=ölçek/seçenekli, 3=kısa alan, 4=açık uçlu."""
    if satir.get("bolum") == "form" or satir.get("inceleme_gerekcesi") in ONCELIK_1_GEREKCELERI:
        return 1
    etkin_tur = soru_turu or satir.get("soru_turu")
    if satir.get("bolum") in SECENEKLI_TURLER or etkin_tur in SECENEKLI_TURLER:
        return 2
    if satir.get("bolum") in {"ust_bilgi", "kisa_yazi"} or etkin_tur in {"kisa_yazi", "kutucuklu_sayi"}:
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


def _secenek_tek_dogrula(deger: str | None, gecerli_kodlar: list[str]) -> str:
    """Tek seçimli alan değerinin sözleşmedeki geçerli kodlardan biri olduğunu doğrular."""
    temiz = "" if deger is None else str(deger).strip()
    if temiz not in set(gecerli_kodlar):
        kod_listesi = ", ".join(gecerli_kodlar)
        raise ValueError(f"Seçenek değeri geçerli kodlardan biri olmalıdır ({kod_listesi})")
    return temiz


def _secenek_coklu_dogrula(
    deger: str | None,
    gecerli_kodlar: list[str],
    en_az: int = 2,
) -> str | None:
    """Çoklu seçim değerinin sözleşmedeki geçerli ve tekil kodlardan oluştuğunu doğrular."""
    if deger is None or str(deger).strip() == "":
        return None
    parcalar = [p.strip() for p in str(deger).split(";")]
    kod_sirasi = {kod: idx for idx, kod in enumerate(gecerli_kodlar)}
    if (
        len(parcalar) < en_az
        or any(p not in kod_sirasi for p in parcalar)
        or len(set(parcalar)) != len(parcalar)
    ):
        kod_listesi = ", ".join(gecerli_kodlar)
        raise ValueError(
            f"Çoklu seçim değeri noktalı virgülle ayrılmış en az {en_az} farklı geçerli kod olmalıdır ({kod_listesi})"
        )
    return ";".join(sorted(parcalar, key=lambda p: kod_sirasi[p]))


def _utc_simdi() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def _utc_metin(an: datetime) -> str:
    return an.strftime("%Y-%m-%dT%H:%M:%SZ")


def _utc_coz(metin: str | None) -> datetime | None:
    """`2026-12-08T09:15:00Z` ya da `...000Z` biçimindeki zamanı çöz; geçersizse None."""
    if not metin or not isinstance(metin, str):
        return None
    try:
        an = datetime.fromisoformat(metin.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if an.tzinfo is None:
        return None
    return an.astimezone(timezone.utc)


def _karar_suresi(acilis_utc: str | None, kapanis: datetime) -> tuple[str | None, float | None]:
    """Kartın açılış zamanından karar süresini hesapla. Geçersiz ya da makul olmayan değerde süre yazılmaz."""
    acilis = _utc_coz(acilis_utc)
    if acilis is None:
        return None, None
    sure = (kapanis - acilis).total_seconds()
    # İstemci saati birkaç saniye ileride olabilir; küçük eksi farkı sıfıra çek.
    if -5 <= sure < 0:
        sure = 0.0
    if not 0 <= sure <= EN_UZUN_KARAR_SURESI_SN:
        return _utc_metin(acilis), None
    return _utc_metin(acilis), round(sure, 1)


class IncelemeDeposu:
    """Katman A kayıtlarını yükler, #18 inceleme kararlarını işler ve Katman A/B/Kuyruk yazar."""

    def __init__(
        self,
        cikti_klasoru: Path | str,
        goruntu_kokleri: list[Path | str] | None = None,
        geometri_yolu: Path | str | None = None,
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
        self._sozlesme_alanlar = (
            sozlesme_alan_haritasi(geometri_yolu) if geometri_yolu is not None else {}
        )
        self._kilit = threading.Lock()

        self.satirlar: list[dict] = self._satirlari_yukle()
        self._mevcut_sira_hatasi: dict[str, bool] = self._katman_b_sira_hatasi_oku()

    def _alan_meta(self, satir: dict) -> tuple[str, list[dict[str, str]], str]:
        """Sözleşmeden (veya eski form varsayılanından) soru türü, seçenekler ve soru metni döndür."""
        kod = satir.get("alan_kodu", "")
        if kod in self._sozlesme_alanlar:
            meta = self._sozlesme_alanlar[kod]
            return (
                meta["soru_turu"],
                [dict(s) for s in meta["secenekler"]],
                meta["soru_metni"],
            )

        bolum = satir.get("bolum", "")
        tur = satir.get("soru_turu") or (
            "olcek"
            if bolum == "olcek"
            else "kisa_yazi"
            if bolum == "ust_bilgi"
            else "acik_uclu"
            if bolum == "acik_uclu"
            else bolum
        )
        if tur == "evet_hayir":
            secenekler = [{"kod": "1", "etiket": "Evet"}, {"kod": "2", "etiket": "Hayır"}]
        elif tur in SECENEKLI_TURLER:
            secenekler = [dict(s) for s in VARSAYILAN_OLCEK_SECENEKLER]
        else:
            secenekler = []
        return str(tur), secenekler, str(satir.get("soru_metni") or "")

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
            tur, secenekler, soru_metni = self._alan_meta(s)
            p = _oncelik_hesapla(s, soru_turu=tur)
            if oncelik is not None and p != oncelik:
                continue
            kopya = {"oncelik": p}
            kopya.update(s)
            kopya["soru_turu"] = tur
            kopya["soru_metni"] = soru_metni
            kopya["secenekler"] = secenekler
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
                    tur, _, _ = self._alan_meta(s)
                    dagilim[str(_oncelik_hesapla(s, soru_turu=tur))] += 1
            return {
                "toplam": len(self.satirlar),
                "otomatik_kabul": otomatik,
                "incelemede_onaylandi": onay,
                "incelemede_duzeltildi": duzelt,
                "bekleyen": bekleyen,
                "oncelik_dagilimi": dagilim,
            }

    def _katman_b_alan_sirasi(self) -> list[str]:
        sira = list(self._sozlesme_alanlar.keys()) if self._sozlesme_alanlar else list(TUM_ALAN_SIRASI)
        mevcut = set(sira)
        for r in self.satirlar:
            kod = r.get("alan_kodu")
            if not kod or kod == "FORM_ESLESME" or r.get("bolum") == "form":
                continue
            if kod not in mevcut:
                sira.append(kod)
                mevcut.add(kod)
        return sira

    def _katman_b_sutunlari(self) -> list[str]:
        return (
            ["form_id", "sablon_surumu", "birlesik_form_sayisi"]
            + self._katman_b_alan_sirasi()
            + ["otomatik_kabul_sayisi", "inceleme_sayisi", "eksik_alan_sayisi",
               "sayfa_sira_hatasi", "kaynak_girdi"]
        )

    def _katman_b_satirlari(self) -> list[dict]:
        alan_sirasi = self._katman_b_alan_sirasi()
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
            for kod in alan_sirasi:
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

    def _disa_aktar_kilitli(self, klasor: Path | None = None) -> None:
        hedef = self.cikti_klasoru if klasor is None else klasor
        with open(hedef / "katman_a.jsonl", "w", encoding="utf-8") as f:
            for s in self.satirlar:
                f.write(json.dumps(s, ensure_ascii=False) + "\n")
        _csv_yaz(hedef / "katman_a.csv", KATMAN_A_SUTUNLARI, self.satirlar)
        _csv_yaz(
            hedef / "inceleme_kuyrugu.csv",
            INCELEME_KUYRUGU_SUTUNLARI,
            self._kuyruk_olustur(),
        )
        _csv_yaz(
            hedef / "katman_b.csv",
            self._katman_b_sutunlari(),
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
        acilis_utc: str | None = None,
    ) -> dict:
        """Operatör kararını uygula; `ham_deger` ve `guven_puani` değişmez kalır (#18).

        `acilis_utc` kartın ekranda açıldığı zamandır; verilirse karar süresi
        `inceleme_gunlugu.jsonl` dosyasına yazılır (#103, #50). Katman A/B sütunları değişmez.
        """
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

            tur, secenekler, _ = self._alan_meta(hedef)
            gecerli_kodlar = [s["kod"] for s in secenekler]
            secenekli = tur in SECENEKLI_TURLER and bool(gecerli_kodlar)
            coklu_izinli = tur in COKLU_KABUL_TURLERI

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
                if not secenekli:
                    raise ValueError("Çoklu seçimi yalnızca seçenekli alanlarda kullanılabilir")
                if durum and durum != "çoklu":
                    raise ValueError(f"'coklu' işlemi için geçersiz durum: {durum}")
                yeni_deger = _secenek_coklu_dogrula(
                    son_deger,
                    gecerli_kodlar,
                    en_az=1 if coklu_izinli else 2,
                )
                yeni_karar = "incelemede duzeltildi"
                yeni_durum = "çoklu"
            elif islem == "duzelt":
                if son_deger is None or str(son_deger).strip() == "":
                    raise ValueError("Düzeltme işlemi için geçerli bir değer girilmelidir")
                temiz = str(son_deger).strip()
                if secenekli:
                    if coklu_izinli:
                        parca_sayisi = len([p for p in temiz.split(";") if p.strip()])
                        yeni_durum = durum or ("çoklu" if parca_sayisi > 1 else "tek seçim")
                    else:
                        yeni_durum = durum or "tek seçim"
                else:
                    yeni_durum = durum or "okunabilir"

                if yeni_durum in {"boş", "okunaksız", "görüntü eksik", "belirsiz"}:
                    raise ValueError(f"Düzeltme işlemi için geçersiz durum: {yeni_durum}")
                if secenekli:
                    if yeni_durum == "tek seçim":
                        yeni_deger = _secenek_tek_dogrula(temiz, gecerli_kodlar)
                    elif yeni_durum == "çoklu":
                        yeni_deger = _secenek_coklu_dogrula(
                            temiz,
                            gecerli_kodlar,
                            en_az=1 if coklu_izinli else 2,
                        )
                    else:
                        raise ValueError(f"Seçenekli alan için geçersiz durum: {yeni_durum}")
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
                    ("tek seçim" if secenekli else "okunabilir")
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
                elif secenekli:
                    if yeni_durum == "tek seçim":
                        yeni_deger = _secenek_tek_dogrula(onay_deger, gecerli_kodlar)
                    elif yeni_durum == "çoklu":
                        yeni_deger = _secenek_coklu_dogrula(
                            onay_deger,
                            gecerli_kodlar,
                            en_az=1 if coklu_izinli else 2,
                        )
                    else:
                        raise ValueError(f"Seçenekli alan için geçersiz durum: {yeni_durum}")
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

            # Günlük yazılabilirse kararı belleğe ve Katman A/B çıktılarına uygula.
            kayit = self._karar_kaydi(
                hedef, islem, operator, acilis_utc, yeni_karar, yeni_durum, yeni_deger,
            )
            self._gunluge_yaz(kayit)
            hedef.update(kayit["sonraki"])
            self._disa_aktar_kilitli()
            return dict(hedef)

    @staticmethod
    def _karar_kaydi(
        hedef: dict, islem: str, operator: str, acilis_utc: str | None,
        karar: str, durum: str | None, deger: str | None,
    ) -> dict:
        kapanis = _utc_simdi()
        kapanis_utc = _utc_metin(kapanis)
        acilis, sure = _karar_suresi(acilis_utc, kapanis)
        return {
            "tur": "karar",
            "form_id": hedef["form_id"],
            "alan_kodu": hedef["alan_kodu"],
            "islem": islem,
            "operator": operator.strip(),
            "acilis_utc": acilis,
            "kapanis_utc": kapanis_utc,
            "sure_sn": sure,
            "onceki": {k: hedef.get(k) for k in KARAR_DURUM_ALANLARI},
            "sonraki": {
                "inceleme_karari": karar,
                "durum": durum,
                "son_deger": deger,
                "duzelten_kullanici": operator.strip(),
                "duzeltme_zamani_utc": kapanis_utc,
            },
        }

    def el_yazisi_toplu_kaydet(
        self, form_id: str, yanitlar: list[tuple[str, str, str]],
        operator: str, kirpim_coz: Callable[[str], Path], acilis_utc: str | None = None,
    ) -> int:
        """Aynı nüshada görülmüş el yazısı önerilerini, her alanı ayrı günlükleyerek kaydet."""
        if not operator.strip():
            raise ValueError("Operatör kimliği boş olamaz")
        kodlar = {kod for kod, _, _ in yanitlar}
        if not yanitlar or len(kodlar) != len(yanitlar):
            raise ValueError("En az bir farklı alan seçin.")
        with self._kilit:
            hedefler = {s["alan_kodu"]: s for s in self.satirlar
                        if s["form_id"] == form_id and s["alan_kodu"] in kodlar}
            kararlar = []
            for kod, beklenen, deger in yanitlar:
                hedef = hedefler.get(kod)
                if hedef is None or hedef["inceleme_karari"] != BEKLEYEN_KARAR:
                    raise ValueError(f"{kod} artık incelemede beklemiyor. Listeyi yenileyin.")
                tur, _, _ = self._alan_meta(hedef)
                oneri = str(hedef.get("norm_deger") or hedef.get("ham_deger") or "").strip()
                temiz = deger.strip()
                if tur not in {"kisa_yazi", "acik_uclu"} or hedef.get("durum") != "okunabilir" or not oneri or not temiz:
                    raise ValueError(f"{kod} toplu onaya uygun değil. Alanı tek tek inceleyin.")
                if oneri != beklenen.strip():
                    raise ValueError(f"{kod} önerisi değişmiş. Listeyi yenileyin.")
                try:
                    kirpim_coz(hedef.get("kirpim_referansi") or "")
                except (FileNotFoundError, PermissionError, ValueError) as exc:
                    raise ValueError(f"{kod} için inceleme görüntüsü bulunamadı.") from exc
                degisti = temiz != oneri
                kararlar.append(self._karar_kaydi(
                    hedef, "duzelt" if degisti else "onayla", operator, acilis_utc,
                    "incelemede duzeltildi" if degisti else "incelemede onaylandi", "okunabilir", temiz,
                ))
            toplu_islem_id = uuid4().hex
            # Pencerenin açık kaldığı süre toplu işleme aittir ve bir kez sayılır.
            for sira, kayit in enumerate(kararlar):
                kayit["toplu_islem_id"] = toplu_islem_id
                if sira > 0:
                    kayit["sure_sn"] = None
                hedefler[kayit["alan_kodu"]].update(kayit["sonraki"])
            try:
                self._toplu_ciktilari_yaz(kararlar)
            except OSError:
                for kayit in kararlar:
                    hedefler[kayit["alan_kodu"]].update(kayit["onceki"])
                raise
        return len(kararlar)

    def _toplu_ciktilari_yaz(self, kararlar: list[dict]) -> None:
        """Bir çıktı yazılamazsa önceki dosyaları geri koy."""
        # Yedek temizliği, diske yerleşmiş bir kararı başarısız saydırmasın.
        with tempfile.TemporaryDirectory(dir=self.cikti_klasoru, ignore_cleanup_errors=True) as gecici:
            klasor = Path(gecici)
            yedek = klasor / "onceki"
            yedek.mkdir()
            self._disa_aktar_kilitli(klasor)
            gunluk = self.cikti_klasoru / INCELEME_GUNLUGU
            if gunluk.is_file():
                shutil.copyfile(gunluk, klasor / INCELEME_GUNLUGU)
            self._gunluge_ekle(kararlar, klasor)
            dosyalar = [p for p in klasor.iterdir() if p.is_file()]
            for dosya in dosyalar:
                mevcut = self.cikti_klasoru / dosya.name
                if mevcut.exists():
                    shutil.copyfile(mevcut, yedek / dosya.name)
            degisenler = []
            try:
                for dosya in dosyalar:
                    dosya.replace(self.cikti_klasoru / dosya.name)
                    degisenler.append(dosya.name)
            except OSError:
                for ad in reversed(degisenler):
                    mevcut = self.cikti_klasoru / ad
                    eski = yedek / ad
                    if eski.exists():
                        eski.replace(mevcut)
                    else:
                        mevcut.unlink()
                raise

    def _gunluge_yaz(self, kayit: dict) -> None:
        self._gunluge_ekle((kayit,))

    def _gunluge_ekle(self, kayitlar: Iterable[dict], klasor: Path | None = None) -> None:
        hedef = self.cikti_klasoru if klasor is None else klasor
        with open(hedef / INCELEME_GUNLUGU, "a", encoding="utf-8") as f:
            f.write("".join(json.dumps(kayit, ensure_ascii=False) + "\n" for kayit in kayitlar))

    def gunluk(self) -> list[dict]:
        """İnceleme günlüğünü (karar süreleri ve geri almalar) sırayla döndür."""
        yol = self.cikti_klasoru / INCELEME_GUNLUGU
        if not yol.is_file():
            return []
        kayitlar = []
        with open(yol, encoding="utf-8") as f:
            for satir in f:
                if satir.strip():
                    try:
                        kayitlar.append(json.loads(satir))
                    except json.JSONDecodeError:
                        continue  # yarım yazılmış son satır geri almayı engellemesin
        return kayitlar

    def karar_geri_al(self, form_id: str, alan_kodu: str, operator: str) -> dict:
        """Alanın son kararını geri al ve alanı kararın önceki hâline döndür.

        Yalnızca alanın şu anki hâli günlükteki son kararla aynıysa geri alınır; arada
        başka bir değişiklik olduysa (ör. başka bir pencereden yeni karar) `ValueError` verilir.
        """
        if not operator or not operator.strip():
            raise ValueError("Operatör kimliği boş olamaz")
        with self._kilit:
            hedef = next(
                (s for s in self.satirlar if s["form_id"] == form_id and s["alan_kodu"] == alan_kodu),
                None,
            )
            if hedef is None:
                raise KeyError(f"Kayıt bulunamadı: {form_id} / {alan_kodu}")

            # Bu alanın geri alınmamış son kararını bul (geri almalar sırayla eşleşir).
            bekleyen: list[dict] = []
            for kayit in self.gunluk():
                if kayit.get("form_id") != form_id or kayit.get("alan_kodu") != alan_kodu:
                    continue
                if kayit.get("tur") == "karar":
                    bekleyen.append(kayit)
                elif kayit.get("tur") == "geri_al" and bekleyen:
                    bekleyen.pop()
            if not bekleyen:
                raise ValueError(f"{alan_kodu} için geri alınacak karar yok")
            son = bekleyen[-1]
            mevcut = {k: hedef.get(k) for k in KARAR_DURUM_ALANLARI}
            if mevcut != son.get("sonraki"):
                raise ValueError(
                    f"{alan_kodu} son karardan sonra değişmiş; geri alma güvenli değil, alanı yeniden inceleyin"
                )

            self._gunluge_yaz({
                "tur": "geri_al",
                "form_id": form_id,
                "alan_kodu": alan_kodu,
                "operator": operator.strip(),
                "zaman_utc": _utc_metin(_utc_simdi()),
                "geri_alinan_kapanis_utc": son.get("kapanis_utc"),
            })
            hedef.update({k: son["onceki"].get(k) for k in KARAR_DURUM_ALANLARI})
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
