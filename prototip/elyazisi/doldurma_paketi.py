"""El yazısı ölçüm kümesi için doldurma paketi: ne yazılacağı, numaralı formlar ve cevap anahtarı (#184).

    python -m prototip.elyazisi.doldurma_paketi uret --hedef paket
    python -m prototip.elyazisi.doldurma_paketi bol --paket paket --tarama tarama.pdf

`uret` şunları yazar:
- `yazma-listesi.pdf`: kişi başına bir sayfa, her forma ne yazacağı
- `formlar.pdf`: numaralı `aday-v2` nüshaları, yazma listesiyle aynı sırada
- `anahtar.json`: cevap anahtarı (listeden farklı yazılan yer burada düzeltilir)

`bol`, karışık taranmış sayfaları nüsha koduna göre ayırır; `gelistirme/` ve `kor/` klasörlerine
`kiyasla --klasor` ile ölçülebilen PDF'leri ve `beklenen.json` dosyasını yazar.
Küme düzeni ve gerekçeleri: `docs/arastirma/el-yazisi-olcum-kumesi.md`.
"""
from __future__ import annotations

import argparse
import contextlib
import html
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import pymupdf

from prototip.sablon.studyo import uretici
from prototip.sozlesme import okuyucu as sozlesme_okuyucu
from prototip.sozlesme.isaret_ornekleri import isaret_plani

from .kiyasla import ADAY_FORM_KLASORU, SABLONLAR
from .okuyucu import turkce_kucult

SURUM = "aday-v2"
FORM_SAYISI = 4  # kişi başına
GELISTIRME, KOR = "gelistirme", "kor"
ETIKETLER = {"UST_BOLUM": "Bölümü", "UST_PROGRAM": "Programı", "UST_UYRUK": "Uyruk",
             **{f"ACIK_{i:02d}": f"{i}. açık uçlu soru" for i in range(1, 6)}}

# (kâğıda yazılacak metin, listedeki karşılığı). Karşılığı None olan değer listede yoktur:
# okuyucu bunlara öneri vermemeli.
BOLUM_TAM = ("Adli Bilişim", "Bilgisayar Bilimleri", "Oyun Teknolojileri", "Anatomi", "Fizyoloji", "Nörobilim",
             "Ortodonti", "Beslenme ve Diyetetik", "Sosyal Hizmet", "Tıp Eğitimi", "Farmasötik Kimya", "İmmünoloji")
BOLUM_BENZER = ("Bilişim Sistemleri", "Yönetim Bilişim Sistemleri", "Sağlık Bilişimi", "Halk Sağlığı",
                "Halk Sağlığı Hemşireliği", "Hemşirelik", "Tıbbi Biyokimya", "Tıbbi Farmakoloji",
                "Farmasötik Teknoloji", "Farmasötik Toksikoloji")
BOLUM_KISA = (("YBS", "Yönetim Bilişim Sistemleri"), ("FTR", "Fizyoterapi ve Rehabilitasyon"),
              ("İSG", "İş Sağlığı ve Güvenliği"), ("Bilişim Sis.", "Bilişim Sistemleri"),
              ("Beslenme ve Diy.", "Beslenme ve Diyetetik"), ("Bilg. Bilimleri", "Bilgisayar Bilimleri"))
BOLUM_DISI = ("İstatistik", "Makine Mühendisliği", "Tarih", "Mimarlık", "İktisat", "Gazetecilik")
PROGRAM_TAM = ("Tezli Yüksek Lisans", "Tezsiz Yüksek Lisans", "Uzaktan Öğretim Tezsiz Yüksek Lisans", "Doktora")
PROGRAM_KISA = (("Tezli YL", "Tezli Yüksek Lisans"), ("Tezsiz YL", "Tezsiz Yüksek Lisans"),
                ("Tezsiz online", "Uzaktan Öğretim Tezsiz Yüksek Lisans"), ("Tezli", "Tezli Yüksek Lisans"),
                ("Uzaktan tezsiz", "Uzaktan Öğretim Tezsiz Yüksek Lisans"), ("Dr.", "Doktora"))
UYRUK_TAM = ("Türkiye", "Azerbaycan", "Suriye", "Nijerya", "Irak", "İran", "Özbekistan", "Kazakistan")
UYRUK_KISA = (("Türk", "Türkiye"), ("T.C.", "Türkiye"), ("Nijeryalı", "Nijerya"), ("Suriyeli", "Suriye"),
              ("Iraklı", "Irak"), ("Azeri", "Azerbaycan"))
UYRUK_YABANCI = ("Endonezya", "Pakistan", "Somali", "Etiyopya", "Güney Kore", "Türkmenistan")

# Soru başına yanıtlar. İlk 6'sı geliştirme, son 4'ü kör kısımda kullanılır; kör metinler geliştirmede geçmez.
YANITLAR = {
    "ACIK_01": ("Yapay zekâya giriş", "Veri madenciliği ve\nmakine öğrenmesi", "İleri istatistik", "Siber güvenlik uygulamaları",
                "Türkçe doğal dil işleme", "Araştırma yöntemleri dersi\ndaha uzun olsun",
                "Görüntü işleme", "Bulut bilişim ve\nağ yönetimi", "Bilimsel yazım", "Mobil uygulama geliştirme"),
    "ACIK_02": ("Yok", "Veri bilimi", "Yapay zekâ mühendisliği", "Dijital sağlık yüksek lisans\nprogramı açılmalı",
                "Evet, siber güvenlik", "İnsan bilgisayar etkileşimi",
                "Hayır", "Biyoenformatik", "Coğrafi bilgi sistemleri\nüzerine bir program", "Eğitim teknolojileri"),
    "ACIK_03": ("Hocaların ilgisi", "Kütüphanesi ve çalışma\nsalonları çok güzel", "Ulaşımı kolay", "Güler yüzlü çalışanlar",
                "Ders saatlerinin esnek olması", "Laboratuvarların yeni olması",
                "Danışmanım", "Öğrencilere değer verilmesi", "Uygulamalı dersler ve\ngüncel konular", "Sessiz ve düzenli ortamı"),
    "ACIK_04": ("Otopark yetersiz", "Kantin küçük ve pahalı", "İnternet çok yavaş", "Ders kayıtları sırasında\nsistem sürekli çöküyor",
                "Sınıflar soğuk", "Bir şey yok",
                "Asansör sık bozuluyor", "Yemekhane çok kalabalık", "Duyurular geç\nyapılıyor", "Işıklar yetersiz"),
    "ACIK_05": ("Ders programı daha erken\naçıklansın", "Bilgisayarlar yenilensin", "Hafta sonu dersleri olsun", "Öğrenci işleri hızlansın",
                "Hiçbir şey", "Çalışma odaları geç saate\nkadar açık kalsın",
                "Daha çok seminer olsun", "Kütüphane 24 saat açık olsun", "Web sitesi güncellensin", "Uygulama saatleri\nartırılmalı"),
}
GELISTIRME_YANIT_SAYISI = 6

BICIMLER = (
    "Tükenmez kalem, günlük yazınız. 1. sorudaki yanıtta bir kelimeyi yanlış yazıp üstünü çizin, doğrusunu yanına yazın.",
    "Tükenmez kalem, günlük yazınız. Kısaltmaları aynen yazın.",
    "Tükenmez kalem, TAMAMI BÜYÜK HARF.",
    "Kurşun kalem, bitişik el yazısı.",
)


def _buyut(metin: str) -> str:
    return metin.replace("i", "İ").replace("ı", "I").upper()


def _karistir(rng: random.Random, degerler) -> list:
    liste = list(degerler)
    rng.shuffle(liste)
    return liste


class _Sirayla:
    """Değerleri karışık sırada verir; hepsi kullanılmadan tekrar etmez."""

    def __init__(self, rng: random.Random, degerler):
        self.rng, self.degerler, self.kalan = rng, tuple(degerler), []

    def al(self):
        if not self.kalan:
            self.kalan = _karistir(self.rng, self.degerler)
        return self.kalan.pop()


def plan_uret(yazan: int = 10, kor: int = 4, tohum: int = 184, ilk_no: int = 5001,
               isaret: bool = False) -> dict:
    """Kim hangi nüshaya ne yazacak. Aynı girdiler her bilgisayarda aynı planı verir.

    `isaret`: her kişinin ilk nüshasındaki ölçek satırlarına işaret çeşitleri de verilir (#50).
    """
    if not 0 <= kor < yazan:
        raise ValueError("Kör kısımdaki kişi sayısı 0 ile toplam kişi sayısı arasında olmalı.")
    if not 1 <= ilk_no <= uretici.MAX_NUSHA_NO - yazan * FORM_SAYISI + 1:
        raise ValueError(f"Nüsha numaraları 1..{uretici.MAX_NUSHA_NO} aralığına sığmıyor.")
    formlar = {}
    for kisim, kisiler in ((GELISTIRME, range(1, yazan - kor + 1)), (KOR, range(yazan - kor + 1, yazan + 1))):
        rng = random.Random(f"{tohum}-{kisim}")
        sec = {ad: _Sirayla(rng, d) for ad, d in {
            "bolum_tam": BOLUM_TAM, "bolum_benzer": BOLUM_BENZER, "bolum_kisa": BOLUM_KISA, "bolum_disi": BOLUM_DISI,
            "program_tam": PROGRAM_TAM, "program_kisa": PROGRAM_KISA,
            "uyruk_tam": UYRUK_TAM, "uyruk_kisa": UYRUK_KISA, "uyruk_yabanci": UYRUK_YABANCI,
        }.items()}
        dilim = slice(None, GELISTIRME_YANIT_SAYISI) if kisim == GELISTIRME else slice(GELISTIRME_YANIT_SAYISI, None)
        yanit = {kod: _Sirayla(rng, liste[dilim]) for kod, liste in YANITLAR.items()}
        for kisi in kisiler:
            # Listede olan değerin karşılığı kendisidir; dışarıdan değerin karşılığı yoktur.
            ustler = [
                [(b := sec["bolum_tam"].al(), b), (p := sec["program_tam"].al(), p), (u := sec["uyruk_tam"].al(), u)],
                [sec["bolum_kisa"].al(), sec["program_kisa"].al(), sec["uyruk_kisa"].al()],
                [(b := sec["bolum_benzer"].al(), b), (p := sec["program_tam"].al(), p), (u := sec["uyruk_tam"].al(), u)],
                [(sec["bolum_disi"].al(), None), (p := sec["program_tam"].al(), p), (u := sec["uyruk_yabanci"].al(), u)],
            ]
            ustler[3][rng.choice((1, 2))] = None  # bir nüshada bir kısa alan boş
            for sira, ust in enumerate(ustler):
                no = ilk_no + (kisi - 1) * FORM_SAYISI + sira
                alanlar: dict[str, dict] = {}
                for kod, cift in zip(("UST_BOLUM", "UST_PROGRAM", "UST_UYRUK"), ust):
                    alanlar[kod] = _alan(*(cift or (None, None)), buyuk=sira == 2)
                # İlk nüshada 1. soru dolu kalır: üstü çizili kelime orada istenir.
                bos = set(rng.sample(sorted(YANITLAR)[1 if sira == 0 else 0:], rng.choice((1, 2))))
                for kod in YANITLAR:
                    alanlar[kod] = _alan(None if kod in bos else yanit[kod].al(), None, buyuk=sira == 2)
                if isaret and sira == 0:
                    alanlar.update(isaret_plani(random.Random(f"{tohum}-isaret-{kisi}")))
                formlar[f"F-{len(formlar) + 1:02d}"] = {
                    "yazan": f"Y{kisi}", "kisim": kisim, "nusha_no": no, "bicim": BICIMLER[sira], "alanlar": alanlar}
    return {"sablon_surumu": SURUM, "tohum": tohum, "formlar": formlar}


def _alan(deger: str | None, norm: str | None, buyuk: bool) -> dict:
    if deger is None:
        return {"durum": "boş", "deger": None}
    yazilan = _buyut(deger) if buyuk else deger
    kayit = {"durum": "okunabilir", "deger": yazilan}
    if norm is not None and turkce_kucult(norm) != turkce_kucult(yazilan):
        kayit["norm"] = norm
    return kayit


# --------------------------------------------------------------------------- PDF'ler

def _html_sayfasi(doc: pymupdf.Document, icerik: str) -> None:
    bosluk, _ = doc.new_page(width=595, height=842).insert_htmlbox(
        pymupdf.Rect(36, 30, 559, 815), icerik,
        css="*{font-family:sans-serif;font-size:10px} h2{font-size:15px} h3{font-size:10.5px;margin:7px 0 2px} "
            "p{margin:3px 0} td{border:0.5px solid #999;padding:1px 5px} .e{color:#555;width:110px}",
    )
    if bosluk < 0:
        raise RuntimeError("Yazma listesi sayfaya sığmadı.")


def _yazma_listesi(plan: dict, hedef: Path) -> None:
    kisiler = defaultdict(list)
    for kayit in plan["formlar"].values():
        kisiler[kayit["yazan"]].append(kayit)
    with pymupdf.open() as doc:
        for yazan, kayitlar in kisiler.items():
            isaretli = any("talimat" in a for k in kayitlar for a in k["alanlar"].values())
            olcek_notu = "için sonraki sayfaya bakın, orada geçmeyenler isteğe bağlıdır" if isaretli else "isteğe bağlıdır"
            parca = [f"<h2>{yazan} · Yazma listesi</h2><p>Kâğıdın altındaki numarayı bulun ve o forma aşağıdakileri "
                     "<b>aynen</b> yazın. Satırları burada göründüğü gibi bölün. Gerçek adınızı ya da numaranızı yazmayın. "
                     f"Farklı yazdığınız yer olursa buraya not edin. Ölçek ve Cinsiyet kutuları {olcek_notu}.</p>"
                     "<p><b>Taramalar herkese açık depoda yayımlanabilir.</b> El yazınızın yayımlanmasını istemiyorsanız "
                     "doldurmayın.</p>"]
            for k in kayitlar:
                parca.append(f"<h3>{uretici.nusha_kodu_etiketi(k['nusha_no'])} · {html.escape(k['bicim'])}</h3><table>")
                for kod, a in k["alanlar"].items():
                    if kod not in ETIKETLER:
                        continue
                    metin = html.escape(a["deger"]).replace("\n", "<br>") if a["deger"] else "<i>boş bırakın</i>"
                    parca.append(f"<tr><td class='e'>{ETIKETLER[kod]}</td><td>{metin}</td></tr>")
                parca.append("</table>")
            _html_sayfasi(doc, "".join(parca))
            for k in kayitlar:
                olcek = {kod: a for kod, a in k["alanlar"].items() if "talimat" in a}
                if olcek:
                    satirlar = "".join(f"<tr><td class='e'>{int(kod[-2:])}. soru</td><td>{html.escape(a['talimat'])}</td></tr>"
                                       for kod, a in olcek.items())
                    _html_sayfasi(doc, (
                        f"<h2>{yazan} · Ölçek işaretleri</h2><p><b>Yalnız {uretici.nusha_kodu_etiketi(k['nusha_no'])} "
                        "numaralı formda</b> ölçek sorularını aşağıdaki gibi işaretleyin. Kutular soldan sağa 1–5. "
                        "Kalem belirtilmeyen satırlarda tükenmez kalem kullanın. Satır karışırsa buraya not edin.</p>"
                        f"<table>{satirlar}</table>"))
        doc.save(hedef, garbage=4, deflate=True)


def paket_uret(hedef: Path, **ayar) -> dict:
    """Paketi `hedef` klasörüne yazar; dolu klasörün üzerine yazmaz."""
    if hedef.exists() and any(hedef.iterdir()):
        raise FileExistsError(f"{hedef} boş değil; düzeltilmiş anahtar silinmesin diye üzerine yazılmaz.")
    plan = plan_uret(**ayar)
    hedef.mkdir(parents=True, exist_ok=True)
    geometri_adi, bos_adi = SABLONLAR[SURUM]
    geometri = json.loads((ADAY_FORM_KLASORU / geometri_adi).read_text(encoding="utf-8"))
    nolar = [k["nusha_no"] for k in plan["formlar"].values()]
    uretici.numarali_nushalar_uret(ADAY_FORM_KLASORU / bos_adi, geometri, nolar, hedef / "formlar.pdf")
    _yazma_listesi(plan, hedef / "yazma-listesi.pdf")
    (hedef / "anahtar.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return plan


# --------------------------------------------------------------------------- taramayı ayırma

def tarama_bol(paket: Path, taramalar: list[Path], hedef: Path | None = None) -> dict:
    """Sayfaları nüsha koduna göre formlara ayırır. Eksik ya da çift sayfalı form yazılmaz, raporda görünür."""
    plan = json.loads((paket / "anahtar.json").read_text(encoding="utf-8"))
    hedef = paket if hedef is None else hedef
    hedef.mkdir(parents=True, exist_ok=True)
    kilit = hedef / ".bolme"
    try:
        kilit.mkdir()
    except FileExistsError as exc:
        raise FileExistsError(f"{hedef} klasöründe başka bir bölme sürüyor ya da yarıda kesilmiş. Yeni bir --hedef seçin "
                              f"veya süren bölme yoksa {kilit.name} klasörünü silin.") from exc
    try:
        # Kilit alındıktan sonra bakılır; o sırada biten başka bir bölmenin çıktısı ezilmez.
        if any((hedef / kisim).exists() for kisim in (GELISTIRME, KOR)):
            raise FileExistsError(f"{hedef} önceki bölme çıktısı içeriyor. Yeni bir --hedef seçin.")
        return _taramayi_yaz(plan, taramalar, hedef)
    finally:
        # Yanlış dosya adı gibi bir hatadan sonra aynı klasörle yeniden denenebilsin.
        with contextlib.suppress(OSError):
            kilit.rmdir()


def _taramayi_yaz(plan: dict, taramalar: list[Path], hedef: Path) -> dict:
    geometri_adi, bos_adi = SABLONLAR[plan["sablon_surumu"]]
    sozlesme = sozlesme_okuyucu.sozlesme_yukle(ADAY_FORM_KLASORU / geometri_adi, ADAY_FORM_KLASORU / bos_adi)
    toplam = sozlesme.geometri["toplam_sayfa"]
    bulunan: dict[int, dict[int, list[tuple[Path, int]]]] = defaultdict(lambda: defaultdict(list))
    okunamayan = []
    for tarama in taramalar:
        # Sayfalar tek tek yüklenir; 80 sayfalık deste aynı anda belleğe alınmaz.
        for sira, yukle in enumerate(sozlesme_okuyucu.sayfa_yukleyicileri(tarama)):
            h = sozlesme_okuyucu.sayfa_hizala(yukle(), sozlesme)
            if h.basarili:
                bulunan[h.nusha_no][h.sayfa].append((tarama, sira))
            else:
                okunamayan.append(f"{tarama.name} sayfa {sira + 1}: {h.gerekce}")
    rapor = {"yazilan": [], "eksik": [], "cift": [], "taranmayan": [], "okunamayan": okunamayan,
             "listede_olmayan": sorted(set(bulunan) - {k["nusha_no"] for k in plan["formlar"].values()})}
    kisimlar: dict[str, dict] = {}
    for ad, kayit in plan["formlar"].items():
        sayfalar = bulunan.get(kayit["nusha_no"], {})
        if not sayfalar:
            rapor["taranmayan"].append(ad)
        elif any(len(s) > 1 for s in sayfalar.values()):
            rapor["cift"].append(ad)
        elif len(sayfalar) < toplam:
            rapor["eksik"].append(ad)
        else:
            klasor = hedef / kayit["kisim"]
            klasor.mkdir(parents=True, exist_ok=True)
            dosya = f"form-{ad.removeprefix('F-')}.pdf"
            with pymupdf.open() as cikti:
                for no in sorted(sayfalar):
                    yol, sira = sayfalar[no][0]
                    with pymupdf.open(yol) as kaynak:
                        cikti.insert_pdf(kaynak, from_page=sira, to_page=sira)
                cikti.save(klasor / dosya, garbage=4, deflate=True)
            k = kisimlar.setdefault(kayit["kisim"], {"sablon_surumu": plan["sablon_surumu"], "yazanlar": {}, "dosyalar": {},
                                                     "referans_formlar": {}})
            k["yazanlar"][ad], k["dosyalar"][ad], k["referans_formlar"][ad] = kayit["yazan"], dosya, kayit["alanlar"]
            rapor["yazilan"].append(ad)
    for kisim, bek in kisimlar.items():
        (hedef / kisim / "beklenen.json").write_text(json.dumps(bek, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return rapor


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    u = alt.add_parser("uret", help="yazma listesini, numaralı formları ve cevap anahtarını üret")
    u.add_argument("--hedef", type=Path, required=True)
    u.add_argument("--yazan", type=int, default=10, help="toplam kişi")
    u.add_argument("--kor", type=int, default=4, help="kör kısımdaki kişi")
    u.add_argument("--ilk-no", type=int, default=5001, help="uygulamadan basılan numaralarla çakışmayan ilk nüsha numarası")
    u.add_argument("--tohum", type=int, default=184)
    u.add_argument("--isaret", action="store_true", help="her kişinin ilk nüshasına ölçek işareti çeşitleri de ekle (#50)")
    b = alt.add_parser("bol", help="taramayı formlara ayır ve ölçüm klasörlerini yaz")
    b.add_argument("--paket", type=Path, required=True)
    b.add_argument("--tarama", type=Path, action="append", required=True)
    b.add_argument("--hedef", type=Path, help="bölme çıktısı için yeni klasör (varsayılan: paket klasörü)")
    a = ap.parse_args(argv)
    try:
        if a.komut == "uret":
            plan = paket_uret(a.hedef, yazan=a.yazan, kor=a.kor, tohum=a.tohum, ilk_no=a.ilk_no, isaret=a.isaret)
            print(f"{len(plan['formlar'])} form hazır: {a.hedef}")
            return 0
        rapor = tarama_bol(a.paket, a.tarama, a.hedef)
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 1
    for ad, deger in rapor.items():
        print(f"{ad}: {len(deger)}" + (f" ({', '.join(map(str, deger))})" if deger and ad != "yazilan" else ""))
    return 2 if any(rapor[k] for k in ("eksik", "cift", "taranmayan", "okunamayan", "listede_olmayan")) else 0


if __name__ == "__main__":
    raise SystemExit(main())
