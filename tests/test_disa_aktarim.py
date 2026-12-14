"""Sonuçların soru adlı tablosu ve Excel dosyası (`uygulama/api/disa_aktarim.py`) testleri (#103)."""

import io
import json
import unittest
import zipfile
from xml.dom import minidom
from xml.etree import ElementTree

from uygulama.api.disa_aktarim import kisisel_sutunsuz, soru_sozlugu, sonuc_excel, sonuc_tablosu, xlsx_yaz

GEOMETRI = {
    "ust_alanlar": [{"alan_kodu": "UST_BOLUM", "soru_turu": "kisa_yazi", "etiket": "Bölümü", "secenekler": "[]"}],
    "alanlar": [
        {
            "alan_kodu": "UST_CINSIYET",
            "soru_turu": "tek_secim",
            "etiket": "Cinsiyet",
            "secenekler": [{"kod": "1", "etiket": "Kadın"}, {"kod": "2", "etiket": "Erkek"}],
        }
    ],
    "olcek_satirlari": [
        {"alan_kodu": "OLCEK_01", "soru_turu": "olcek", "metin": "Birinci soru", "secenekler": [{"kod": "1", "etiket": "Katılıyorum"}]},
        {"alan_kodu": "OLCEK_02", "soru_turu": "olcek", "metin": "İkinci soru"},
    ],
    "acik_uclu_alanlar": [{"alan_kodu": "ACIK_01", "soru_turu": "acik_uclu", "metin": "Ne istersiniz?"}],
}


class DisaAktarimTestleri(unittest.TestCase):
    def test_soru_adlari_ve_sira(self):
        sozluk = soru_sozlugu(GEOMETRI)
        self.assertEqual(sozluk["OLCEK_02"]["ad"], "Soru 2")
        self.assertEqual(sozluk["ACIK_01"]["ad"], "Açık uçlu 1")
        self.assertEqual(sozluk["UST_CINSIYET"]["secenekler"], {"1": "Kadın", "2": "Erkek"})

        sutunlar = ["form_id", "sablon_surumu", "OLCEK_01", "OLCEK_02", "ACIK_01", "UST_CINSIYET", "UST_BOLUM", "kaynak_girdi"]
        satirlar = [{"form_id": "N-1", "OLCEK_01": "4", "UST_CINSIYET": "2", "UST_BOLUM": "Fizik", "kaynak_girdi": "a.pdf"}]
        basliklar, yeni = sonuc_tablosu(sutunlar, satirlar, sozluk)
        # Teknik sütunlar yok; sıra formdaki gibi (üst bilgi, ölçek, açık uçlu).
        self.assertEqual([b["kod"] for b in basliklar], ["form_id", "UST_BOLUM", "UST_CINSIYET", "OLCEK_01", "OLCEK_02", "ACIK_01"])
        self.assertEqual(yeni[0]["UST_CINSIYET"], "Erkek")  # seçenek adıyla
        self.assertEqual(yeni[0]["OLCEK_01"], "4")  # ölçek kodu sayı olarak kalır
        self.assertEqual(yeni[0]["OLCEK_02"], "")
        # Özet grafikleri için tür ve sıralı şıklar başlıkta gelir.
        cinsiyet = next(b for b in basliklar if b["kod"] == "UST_CINSIYET")
        self.assertEqual(cinsiyet["secenekler"], [{"kod": "1", "etiket": "Kadın"}, {"kod": "2", "etiket": "Erkek"}])
        self.assertEqual(next(b for b in basliklar if b["kod"] == "OLCEK_01")["tur"], "olcek")

    def test_sablonsuz_tablo_kodlari_korur(self):
        basliklar, _ = sonuc_tablosu(["form_id", "OLCEK_01"], [], {})
        self.assertEqual(basliklar[1]["ad"], "OLCEK_01")

    def test_xlsx_gecerli_ve_turleri_dogru(self):
        veri = xlsx_yaz([("Yanıtlar", [["Form", "Not"], ["N-1", "a < b & \x01c"], ["0532", 7]])])
        with zipfile.ZipFile(io.BytesIO(veri)) as z:
            for ad in z.namelist():
                minidom.parseString(z.read(ad))  # bütün parçalar geçerli XML
            sayfa = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
        self.assertIn("a &lt; b &amp; c", sayfa)  # kaçış ve yasak karakter temizliği
        self.assertIn('<c r="B3"><v>7</v></c>', sayfa)  # sayı hücresi
        self.assertIn("<t xml:space=\"preserve\">0532</t>", sayfa)  # baştaki sıfır metin olarak korunur
        self.assertIn('state="frozen"', sayfa)

    def test_excel_olcek_sayisini_ve_metin_yaniti_ayri_tutar(self):
        sozluk = soru_sozlugu(GEOMETRI)
        basliklar, satirlar = sonuc_tablosu(
            ["form_id", "UST_BOLUM", "OLCEK_01", "ACIK_01"],
            [{"form_id": "123", "UST_BOLUM": "1.20", "OLCEK_01": "1", "ACIK_01": "1٢"}],
            sozluk,
        )
        with zipfile.ZipFile(io.BytesIO(sonuc_excel(basliklar, satirlar, sozluk))) as z:
            sayfa = ElementTree.fromstring(z.read("xl/worksheets/sheet1.xml"))
        ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        hucreler = {hucre.attrib["r"]: hucre for hucre in sayfa.findall(".//s:row[@r='2']/s:c", ns)}
        for konum, beklenen in (("A2", "123"), ("B2", "1.20"), ("D2", "1٢")):
            with self.subTest(konum=konum):
                self.assertEqual(hucreler[konum].get("t"), "inlineStr")
                self.assertEqual(hucreler[konum].findtext("s:is/s:t", namespaces=ns), beklenen)
        self.assertIsNone(hucreler["C2"].get("t"))
        self.assertEqual(hucreler["C2"].findtext("s:v", namespaces=ns), "1")

    def test_sonuc_excel_iki_sayfa(self):
        sozluk = soru_sozlugu(GEOMETRI)
        basliklar, satirlar = sonuc_tablosu(["form_id", "OLCEK_01"], [{"form_id": "N-1", "OLCEK_01": "1"}], sozluk)
        with zipfile.ZipFile(io.BytesIO(sonuc_excel(basliklar, satirlar, sozluk))) as z:
            calisma = z.read("xl/workbook.xml").decode("utf-8")
            sorular = z.read("xl/worksheets/sheet2.xml").decode("utf-8")
        self.assertIn('name="Yanıtlar"', calisma)
        self.assertIn("Birinci soru", sorular)
        self.assertIn("1 = Katılıyorum", sorular)


    def test_okunamayan_form_excele_bos_satir_olarak_girmez(self):
        sutunlar = ["form_id", "birlesik_form_sayisi", "OLCEK_01"]
        satirlar = [
            {"form_id": "N-1", "birlesik_form_sayisi": "1", "OLCEK_01": "3"},
            {"form_id": "ESLESMEYEN-1", "birlesik_form_sayisi": "0", "OLCEK_01": ""},
        ]
        _, tablo = sonuc_tablosu(sutunlar, satirlar, {})
        self.assertEqual([s["form_id"] for s in tablo], ["N-1"])

    def test_xmlde_gecersiz_karakter_temizlenir(self):
        veri = xlsx_yaz([("S", [["h"], ["a\ufffeb\uffff"]])])
        with zipfile.ZipFile(io.BytesIO(veri)) as z:
            ElementTree.fromstring(z.read("xl/worksheets/sheet1.xml"))

    def test_indirilen_dosyada_karar_verenin_hesabi_yok(self):
        csv_icerik = "\ufeffform_id,alan_kodu,duzelten_kullanici,son_deger\r\nF1,OLCEK_01,ayse,\"3, kesin\"\r\n".encode("utf-8")
        temiz = kisisel_sutunsuz(csv_icerik, "katman_a.csv")
        self.assertTrue(temiz.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(
            temiz.decode("utf-8-sig"), 'form_id,alan_kodu,son_deger\r\nF1,OLCEK_01,"3, kesin"\r\n'
        )
        jsonl = '{"form_id": "F1", "duzelten_kullanici": "ayse", "son_deger": "Çok iyi"}\n'.encode("utf-8")
        temiz = kisisel_sutunsuz(jsonl, "katman_a.jsonl").decode("utf-8")
        self.assertNotIn("ayse", temiz)
        self.assertIn("Çok iyi", temiz)
        # Kırpım ve kaynak yolları bilgisayar hesabını içerir; yalnız dosya adı kalır.
        yollu = (
            "form_id,kirpim_referansi,kaynak_goruntu\r\n"
            "F1,/Users/ayse/Library/x/kirpimlar/F1_UST.png,C:\\Users\\ayse\\tarama.pdf\r\n"
        ).encode("utf-8")
        temiz = kisisel_sutunsuz(yollu, "inceleme_kuyrugu.csv").decode("utf-8")
        self.assertNotIn("ayse", temiz)
        self.assertIn("F1,F1_UST.png,tarama.pdf", temiz)
        temiz = kisisel_sutunsuz('{"kirpim_referansi": "/Users/ayse/k.png"}\n'.encode("utf-8"), "katman_a.jsonl")
        self.assertNotIn("ayse", temiz.decode("utf-8"))
        # Sütun yoksa dosya aynen döner.
        b = "form_id,OLCEK_01\n1,2\n".encode("utf-8")
        self.assertIs(kisisel_sutunsuz(b, "katman_b.csv"), b)

    def test_jsonl_yanit_icerisindeki_unicode_satir_ayiricilarini_korur(self):
        yanit = "Birinci satır\u2028ikinci satır\u0085son bölüm"
        kayit = {"form_id": "F1", "duzelten_kullanici": "sentetik-operatör", "son_deger": yanit}
        icerik = (json.dumps(kayit, ensure_ascii=False) + "\n").encode("utf-8")

        temiz = kisisel_sutunsuz(icerik, "katman_a.jsonl")
        self.assertEqual(json.loads(temiz), {"form_id": "F1", "son_deger": yanit})


if __name__ == "__main__":
    unittest.main()
