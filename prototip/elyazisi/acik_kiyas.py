"""#154: Aynı açık uçlu alanlara ait üç kiyasla --json çıktısını çevrimdışı karşılaştır."""
from __future__ import annotations

import argparse
from difflib import SequenceMatcher
import json
from pathlib import Path
import sys

from .okuyucu import GRAFEM, karakter_hatalari, kelime_hatalari, metin_normalize


def ortak_duzeltme(temel: str, ikinci: str, ucuncu: str, *, kelime: bool) -> str:
    """Yalnız iki alternatifin aynı aralığa önerdiği aynı değişiklikleri dene."""
    if not temel or not ikinci or not ucuncu:
        return temel
    parcala = str.split if kelime else GRAFEM.findall
    kaynak = parcala(temel)

    def degisiklikler(metin):
        aday = parcala(metin)
        hizalama = SequenceMatcher(None, kaynak, aday, autojunk=False)
        return {
            (i, j, tuple(aday[k:l]))
            for tur, i, j, k, l in hizalama.get_opcodes()
            if tur != "equal"
        }

    ortak = degisiklikler(ikinci) & degisiklikler(ucuncu)
    for bas, son, parca in sorted(ortak, reverse=True):
        kaynak[bas:son] = parca
    return metin_normalize((" " if kelime else "").join(kaynak))


def fark_konumlari(temel: str, aday: str) -> set[tuple[str, int]]:
    """Farklı sözcükleri ve eksik sözcüklerin eklenebileceği aralıkları işaretle."""
    konumlar = set()
    hizalama = SequenceMatcher(None, temel.split(), aday.split(), autojunk=False)
    for tur, bas, son, _, _ in hizalama.get_opcodes():
        if tur == "insert":
            konumlar.add(("aralik", bas))
        elif tur != "equal":
            konumlar.update(("kelime", i) for i in range(bas, son))
    return konumlar


def vurgu_olc(cevaplar):
    """İkinci motorun işaretlediği konumları, anahtarla bulunan farklarla karşılaştır."""
    isaretlenen = gereken = yakalanan = 0
    for ref, temel, _, ikinci in cevaplar:
        if not ref:
            continue
        vurgu = fark_konumlari(temel, ikinci)
        hata = fark_konumlari(temel, ref)
        isaretlenen += len(vurgu)
        gereken += len(hata)
        yakalanan += len(vurgu & hata)
    return {"isaretlenen": isaretlenen, "gereken": gereken, "yakalanan": yakalanan}


def alanlari_al(sonuclar: list[dict]) -> dict:
    alanlar = {}
    for sonuc in sonuclar:
        for form in sonuc["formlar"]:
            for alan in form["alan_ciktilari"]:
                kod = alan["alan_kodu"]
                if not kod.startswith("ACIK_"):
                    continue
                anahtar = (sonuc["hedef"], form["form"], kod)
                if anahtar in alanlar:
                    raise ValueError(f"Tekrarlanan alan: {anahtar}. Her dosyada tek yöntem olmalı.")
                if alan["beklenen_durum"] not in {"okunabilir", "boş"}:
                    raise ValueError(f"Eksik veya desteklenmeyen referans: {anahtar}")
                if alan["inceleme_gerekcesi"] == "motor_hatasi":
                    raise ValueError(f"Motor hatası: {anahtar}")
                alanlar[anahtar] = alan
    if not alanlar:
        raise ValueError("ACIK_ kodlu alan bulunamadı")
    return alanlar


def puanla(metinler, referanslar, temel):
    karakter_hata = grafem = kelime_hata = kelime = 0
    tam = iyilesen = bozulan = bosta_metin = 0
    for metin, ref, ilk in zip(metinler, referanslar, temel, strict=True):
        if not ref:
            bosta_metin += bool(metin)
            continue
        hata, uzunluk = karakter_hatalari(metin, ref)
        yanlis_kelime, adet = kelime_hatalari(metin, ref)
        onceki, _ = karakter_hatalari(ilk, ref)
        karakter_hata += hata
        grafem += uzunluk
        kelime_hata += yanlis_kelime
        kelime += adet
        tam += hata == 0
        iyilesen += hata < onceki
        bozulan += hata > onceki
    return {
        "cer": karakter_hata / grafem if grafem else None,
        "wer": kelime_hata / kelime if kelime else None,
        "karakter_hatasi": karakter_hata,
        "grafem": grafem,
        "kelime_hatasi": kelime_hata,
        "kelime": kelime,
        "tam": tam,
        "iyilesen": iyilesen,
        "bozulan": bozulan,
        "bosta_metin": bosta_metin,
    }


def karsilastir(temel, alternatif, ikinci_motor):
    if temel.keys() != alternatif.keys() or temel.keys() != ikinci_motor.keys():
        raise ValueError("Küme, form ve alan kimlikleri eşleşmiyor")
    cevaplar = []
    ekranda = []
    for anahtar in sorted(temel):
        kayitlar = [k[anahtar] for k in (temel, alternatif, ikinci_motor)]
        etiketler = {(a["beklenen_durum"], metin_normalize(a["beklenen"])) for a in kayitlar}
        if len(etiketler) != 1:
            raise ValueError(f"Referanslar farklı: {anahtar}")
        durum, ref = etiketler.pop()
        if (durum == "okunabilir") != bool(ref):
            raise ValueError(f"Tutarsız referans: {anahtar}")
        cevaplar.append((ref, *(metin_normalize(a["ham_deger"]) for a in kayitlar)))
        oneri = kayitlar[0].get("norm_deger")
        ekranda.append(metin_normalize(oneri if oneri is not None else kayitlar[0]["ham_deger"]))

    referanslar, ilk, diger, ikinci = zip(*cevaplar)
    metinler = {"temel": ilk, "temel_oneri": ekranda, "alternatif": diger, "ikinci_motor": ikinci}
    for ad, kelime in (("ortak_kelime", True), ("ortak_grafem", False)):
        metinler[ad] = [ortak_duzeltme(a, b, c, kelime=kelime) for _, a, b, c in cevaplar]
    uyum = [
        metin == ref
        for ref, metin, _, diger_motor in cevaplar
        if ref and metin and metin == diger_motor
    ]
    return {
        "dolu": sum(bool(r) for r in referanslar),
        "bos": referanslar.count(""),
        "iki_motor_uyum": len(uyum),
        "uyum_dogru": sum(uyum),
        "vurgu": vurgu_olc(cevaplar),
        "alan_sureleri_sn": [
            round(sum(a["sure_sn"] or 0 for a in kaynak.values()), 3)
            for kaynak in (temel, alternatif, ikinci_motor)
        ],
        "yontemler": {ad: puanla(t, referanslar, ilk) for ad, t in metinler.items()},
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    for ad in ("temel", "alternatif", "ikinci_motor"):
        parser.add_argument(ad, type=Path)
    args = parser.parse_args()
    yollar = (args.temel, args.alternatif, args.ikinci_motor)
    girdiler = [alanlari_al(json.loads(yol.read_text(encoding="utf-8"))) for yol in yollar]
    print(json.dumps(karsilastir(*girdiler), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
