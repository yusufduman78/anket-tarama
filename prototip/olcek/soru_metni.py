"""Basılı soru metniyle satır doğrulama (karar kaydı 0001, "Soru satırını doğrulama").

Satır yükseklikleriyle yapılan hizalama, aynı yükseklikteki satırların yer değiştirmesini
ya da farklı bir baskı sürümünü fark edemez. Bu modül her ölçek satırının soru sütununu
OCR ile okur ve hizalamanın atadığı sorunun basılı metniyle karşılaştırır.

Karar (her satır için):
- doğrulandı: beklenen soruya benzerlik ≥ ESIK, en iyi eşleşme beklenen soru ve ikinci en iyi
  sorudan en az FARK önde. (9. ve 11. soru gibi birbirine çok benzeyen sorular için.)
- çelişki: metin kesin olarak başka bir soruyu gösteriyor (o soruya benzerlik ≥ ESIK ve FARK
  önde). Hizalamanın kaydığı anlamına gelir; o sayfanın bütün satırları incelemeye gider.
- doğrulanamadı: metin hiçbir soruya yeterince benzemiyor; yalnızca o satır incelemeye gider.

OCR için Tesseract (Türkçe dil dosyasıyla) gerekir. Konum TESSERACT ve TESSDATA_PREFIX ortam
değişkenleriyle verilebilir; verilmezse yaygın Windows, macOS ve Linux kurulum yolları denenir.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass

import cv2
import numpy as np

ESIK = 0.85          # beklenen soruya en az benzerlik
FARK = 0.05          # en iyi eşleşmenin ikinciden en az farkı
OCR_BUYUTME = 2      # 150 dpi görüntü OCR öncesi bu katla büyütülür
SOL_KENAR = 150      # soru sütununun varsayılan sol sınırı; okuyucu şablon geometrisinden verir
MOZAIK_ARALIGI = 24  # mozaikte hücreler arasına bırakılan beyaz boşluk (büyütülmüş piksel)

_SADE = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def normalize(metin: str) -> str:
    """Küçük harf, Türkçe karakterleri sadeleştir, noktalama ve fazla boşluğu at.

    OCR sık sık İ/I, ı/i ve ş/s gibi harfleri karıştırır; karşılaştırma bunlara duyarsızdır."""
    metin = metin.replace("İ", "i").replace("I", "ı").lower().translate(_SADE)
    metin = re.sub(r"[^a-z0-9 ]+", " ", metin)
    return " ".join(metin.split())


def benzerlik(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, normalize(a), normalize(b)).ratio()


TESSERACT_ADAYLARI = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    "/opt/homebrew/bin/tesseract",
    "/usr/local/bin/tesseract",
    "/opt/local/bin/tesseract",
    "/usr/bin/tesseract",
)

TESSDATA_ADAYLARI = tuple(
    p for p in (
        os.path.join(os.environ["LOCALAPPDATA"], "tessdata") if os.environ.get("LOCALAPPDATA") else None,
        r"C:\Program Files\Tesseract-OCR\tessdata",
        "/opt/homebrew/share/tessdata",
        "/usr/local/share/tessdata",
        "/opt/local/share/tessdata",
        "/usr/share/tesseract-ocr/5/tessdata",
        "/usr/share/tesseract-ocr/4.00/tessdata",
        "/usr/share/tessdata",
    )
    if p
)


def _tesseract() -> str:
    for aday in (os.environ.get("TESSERACT"), shutil.which("tesseract"), *TESSERACT_ADAYLARI):
        if aday and os.path.exists(aday):
            return aday
    raise FileNotFoundError("Tesseract bulunamadı (TESSERACT ortam değişkeniyle yolunu verin)")


class TurkceVeriYok(FileNotFoundError):
    """Tesseract'ın Türkçe dil dosyası (tur.traineddata) bulunamadı."""


def _tessdata() -> str | None:
    """tur.traineddata içeren klasör. TESSDATA_PREFIX açıkça verilmişse yalnızca o klasör kullanılır;
    içinde Türkçe veri yoksa başka klasöre sessizce geçilmez, hata verilir."""
    acik = os.environ.get("TESSDATA_PREFIX")
    if acik:
        if os.path.exists(os.path.join(acik, "tur.traineddata")):
            return acik
        raise TurkceVeriYok(f"TESSDATA_PREFIX={acik} klasöründe tur.traineddata yok")
    for aday in TESSDATA_ADAYLARI:
        if os.path.exists(os.path.join(aday, "tur.traineddata")):
            return aday
    return None


def _kurulum_yardimi() -> str:
    return ("Türkçe dil dosyasını (tur.traineddata, https://github.com/tesseract-ocr/tessdata_best) "
            "bir klasöre koyup TESSDATA_PREFIX ile gösterin ya da şu klasörlerden birine koyun: "
            + ", ".join(TESSDATA_ADAYLARI)
            + ". Soru metni doğrulaması olmadan ölçmek için olc.py'yi --ocrsuz ile çalıştırın.")


@dataclass
class SatirDogrulama:
    metin: str
    beklenen: str | None       # hizalamanın atadığı alan kodu (birden çok ise ilk)
    en_iyi: str | None
    benzerlik: float           # beklenen soruya benzerlik
    en_iyi_benzerlik: float
    ikinci_benzerlik: float
    karar: str                 # "doğrulandı" | "çelişki" | "doğrulanamadı"

    def ozet(self) -> dict:
        return {"okunan_metin": self.metin, "en_iyi_eslesme": self.en_iyi,
                "benzerlik": round(self.benzerlik, 3), "en_iyi_benzerlik": round(self.en_iyi_benzerlik, 3),
                "ikinci_benzerlik": round(self.ikinci_benzerlik, 3), "karar": self.karar}


class MetinDogrulayici:
    def __init__(self, metin_dosyasi: str | None = None):
        metin_dosyasi = metin_dosyasi or os.path.join(os.path.dirname(__file__), "soru_metinleri.json")
        with open(metin_dosyasi, encoding="utf-8") as f:
            self.sorular: dict[str, str] = json.load(f)["sorular"]
        self.tesseract = _tesseract()
        self.ortam = dict(os.environ)
        try:
            tessdata = _tessdata()
        except TurkceVeriYok as e:
            raise TurkceVeriYok(f"{e}. {_kurulum_yardimi()}") from None
        if tessdata:
            self.ortam["TESSDATA_PREFIX"] = tessdata
        # Türkçe veriyi başlangıçta doğrula: ilk OCR çağrısında ham hata yerine burada açık hata.
        r = subprocess.run([self.tesseract, "--list-langs"], capture_output=True, env=self.ortam)
        diller = r.stdout.decode("utf-8", "replace").split()
        if r.returncode != 0 or "tur" not in diller:
            raise TurkceVeriYok(f"Tesseract Türkçe dil dosyasını bulamadı ({self.tesseract}, "
                                f"TESSDATA_PREFIX={self.ortam.get('TESSDATA_PREFIX', 'tanımsız')}). "
                                + _kurulum_yardimi())

    # ------------------------------------------------------------------ OCR

    def satir_metinleri(self, gri: np.ndarray, x1: int, satirlar: list[tuple[int, int]],
                        cizgi: np.ndarray | None = None, x0: int = SOL_KENAR) -> list[str]:
        """Bir sayfadaki her ölçek satırının soru hücresini (x0..x1) okur. x0, şablon geometrisindeki
        ölçek tablosunun sol çerçevesidir (çerçeve çizgisi cizgi ile silinir)."""
        return self._mozaik_oku(gri, x0, x1, satirlar, cizgi)

    def _mozaik_oku(self, gri, x0, x1, satirlar, cizgi) -> list[str]:
        """Mozaik okuma (satir_metinleri'nin gövdesi).

        Hücreler ayrı ayrı kesilip aralarında boşluk bırakılarak alt alta dizilir ("mozaik") ve
        tek bir Tesseract çağrısıyla okunur; kelimeler dikey konumlarına göre hücrelere geri dağıtılır.
        - cizgi (okuyucu.tablo_cizgileri) verilirse tablo çizgisi pikselleri beyaza çevrilir.
        - Her hücre büyütülüp kendi Otsu eşiğiyle siyah-beyaza çevrilir; gölgeli fotoğrafta tek
          bir sayfa eşiği hücrelerin bir kısmını silebiliyor.
        Başlık bölgesi ve gri bantlar mozaiğe girmez; sayfa düzeni çözümlemesini bozmaz.
        """
        parcalar, konumlar, y = [], [], 0
        for y0, y1 in satirlar:
            hucre = gri[y0:y1, x0:x1].copy()
            if cizgi is not None:
                hucre[cizgi[y0:y1, x0:x1]] = 255
            hucre = cv2.resize(hucre, None, fx=OCR_BUYUTME, fy=OCR_BUYUTME, interpolation=cv2.INTER_CUBIC)
            _, hucre = cv2.threshold(hucre, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            parcalar += [hucre, np.full((MOZAIK_ARALIGI, hucre.shape[1]), 255, np.uint8)]
            konumlar.append((y, y + hucre.shape[0]))
            y += hucre.shape[0] + MOZAIK_ARALIGI
        if not parcalar:
            return []
        _, buf = cv2.imencode(".png", np.vstack(parcalar))
        r = subprocess.run([self.tesseract, "stdin", "stdout", "-l", "tur", "--psm", "6",
                            "-c", "tessedit_create_tsv=1"],
                           input=buf.tobytes(), capture_output=True, env=self.ortam)
        if r.returncode != 0:
            hata = r.stderr.decode("utf-8", "replace").strip().splitlines()
            raise RuntimeError(f"Tesseract OCR çağrısı başarısız (çıkış kodu {r.returncode}): "
                               f"{hata[-1] if hata else 'ayrıntı yok'}. {_kurulum_yardimi()}")
        kelimeler = []
        for satir in r.stdout.decode("utf-8").splitlines()[1:]:
            p = satir.split("	")
            if len(p) == 12 and p[11].strip() and float(p[10]) >= 0:
                kelimeler.append((int(p[7]) + int(p[9]) / 2, p[11].strip()))
        return [" ".join(k for orta, k in kelimeler if a < orta < b) for a, b in konumlar]

    # ------------------------------------------------------------------ karar

    def karar(self, metin: str, beklenen_kodlar: list[str]) -> SatirDogrulama:
        """Okunan metni beklenen soru(lar)la karşılaştır. Birden çok kod, birleşen satırdır;
        bu durumda metin o soruların birleşimiyle karşılaştırılır."""
        beklenen_metin = " ".join(self.sorular[k] for k in beklenen_kodlar)
        skor = {k: benzerlik(metin, v) for k, v in self.sorular.items()}
        if len(beklenen_kodlar) > 1:
            skor["+".join(beklenen_kodlar)] = benzerlik(metin, beklenen_metin)
        sirali = sorted(skor.items(), key=lambda kv: -kv[1])
        (en_iyi, s1), (_, s2) = sirali[0], sirali[1]
        hedef = "+".join(beklenen_kodlar)
        s_beklenen = skor[hedef]
        if en_iyi == hedef and s1 >= ESIK and s1 - s2 >= FARK:
            k = "doğrulandı"
        elif en_iyi not in (hedef, *beklenen_kodlar) and s1 >= ESIK and s1 - s2 >= FARK:
            # Metin kesin olarak beklenen soruların dışında bir soruyu gösteriyor. Birleşen satırda
            # metnin yalnızca bir parçası okunmuşsa (en iyi eşleşme beklenen sorulardan biri) çelişki değil.
            k = "çelişki"
        else:
            k = "doğrulanamadı"
        return SatirDogrulama(metin, beklenen_kodlar[0] if beklenen_kodlar else None, en_iyi,
                              s_beklenen, s1, s2, k)
