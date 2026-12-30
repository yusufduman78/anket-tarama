"""El yazısı alanları için takılabilir yerel okuma motoru arayüzü ve adaptörleri.

Gizlilik kuralı (`AGENTS.md`, `#19` veri işleme ortamı):
- Tüm adaptörler yalnızca yerel (çevrimdışı / localhost) çalışma için tasarlanmıştır.
- `OllamaMotoru`, varsayılan olarak localhost dışındaki adreslere istek göndermez.
"""
from __future__ import annotations

import base64
import json
import math
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Protocol

import cv2
import numpy as np

from ..yerel_ag import yerel_ac
from .kirpici import on_isle_el_yazisi

YEREL_SUNUCULAR = {"localhost", "127.0.0.1", "::1"}
VLM_MAX_KENAR = 1024  # 4 GB VRAM güvenliği için kırpım üst çözünürlük sınırı (#3)
VARSAYILAN_KISA_MODEL = "qwen3.5:4b"
VARSAYILAN_ACIK_MODEL = "hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0"

KISA_ALAN_KOMUT = (
    "Bu görselde bir anket formunun kısa bilgi kutusuna yazılmış tek bir yanıt var. "
    "Basılı kutu çerçevesini yok say. Yalnızca el yazısı veya basılı yanıt metnini Türkçe harflere "
    "(ç, ğ, ı, İ, ö, ş, ü) dikkat ederek aynen yaz; yorum, başlık, önek veya tırnak ekleme. "
    "Kutuda hiç yazı yoksa tamamen boş döndür."
)
ACIK_UCLU_KOMUT = (
    "Bu görselde bir anket formunun açık uçlu yanıt kutusuna yazılmış Türkçe el yazısı veya metin var. "
    "Basılı kutu çerçevesini yok say. Yalnızca kutunun içindeki metni hiçbir düzeltme, özetleme, "
    "yorum veya tırnak eklemeden satır düzenini koruyarak birebir yaz. "
    "Kutuda hiç yazı yoksa tamamen boş döndür."
)
# Yalnızca kısa bilgi kutularında kullanılan bağlam komutları (#81); açık uçluda saf metin komutu korunur.
ALAN_BAGLAMI = {
    "UST_BOLUM": (
        "Bu kutu anketin 'Bölümü' alanıdır (örneğin bir fakülte veya üniversite bölümü adı). "
        "Yalnızca yazılan metni Türkçe harflere (ç, ğ, ı, İ, ö, ş, ü) dikkat ederek aynen yaz. "
        "Kutuda yazı yoksa boş döndür; önek/yorum ekleme."
    ),
    "UST_PROGRAM": (
        "Bu kutu anketin 'Programı' alanıdır (örneğin öğrenim programı, anabilim dalı veya eğitim düzeyi). "
        "Yalnızca yazılan metni Türkçe harflere (ç, ğ, ı, İ, ö, ş, ü) dikkat ederek aynen yaz. "
        "Kutuda yazı yoksa boş döndür; önek/yorum ekleme."
    ),
    "UST_UYRUK": (
        "Bu kutu anketin 'Uyruk' alanıdır (örneğin ülke veya uyruk adı). "
        "Yalnızca yazılan metni Türkçe harflere (ç, ğ, ı, İ, ö, ş, ü) dikkat ederek aynen yaz. "
        "Kutuda yazı yoksa boş döndür; önek/yorum ekleme."
    ),
    "UST_CINSIYET": (
        "Bu kutu anketin 'Cinsiyet' alanıdır. "
        "Yalnızca yazılan metni Türkçe harflere (ç, ğ, ı, İ, ö, ş, ü) dikkat ederek aynen yaz. "
        "Kutuda yazı yoksa boş döndür; önek/yorum ekleme."
    ),
}
# Bilinen etiketler, şablondaki alan etiketinin sadeleştirilmiş biçimiyle eşlenir (ör. "Uyruk", "Uyruğu").
# Böylece ayarlanmış ipucu alan koduna değil, kâğıtta yazan başlığa bağlı olur.
_BILINEN_ETIKETLER = {
    "bölüm": "UST_BOLUM",
    "bölümü": "UST_BOLUM",
    "bölümünüz": "UST_BOLUM",
    "program": "UST_PROGRAM",
    "programı": "UST_PROGRAM",
    "programınız": "UST_PROGRAM",
    "uyruk": "UST_UYRUK",
    "uyruğu": "UST_UYRUK",
    "uyruğunuz": "UST_UYRUK",
    "cinsiyet": "UST_CINSIYET",
    "cinsiyeti": "UST_CINSIYET",
    "cinsiyetiniz": "UST_CINSIYET",
}
# 2. katman düzeltmede modele söylenen alan türü.
DUZELTME_BAGLAMI = {
    "UST_BOLUM": "üniversite bölümü adı",
    "UST_PROGRAM": "eğitim programı / fakülte adı",
    "UST_UYRUK": "uyruk / ülke adı",
    "UST_CINSIYET": "cinsiyet",
}
ETIKET_EN_UZUN = 60


def etiket_sadelestir(etiket: str | None) -> str:
    """Komuta girecek etiketi tek satıra indir, tırnak ve sondaki iki noktayı at, uzunluğu sınırla."""
    temiz = " ".join(str(etiket or "").replace("'", " ").replace('"', " ").split()).strip(" :：")
    return temiz[:ETIKET_EN_UZUN].strip()


def _etiket_anahtari(etiket: str) -> str:
    return etiket_sadelestir(etiket).replace("İ", "i").replace("I", "ı").lower()


def bilinen_alan(alan_kodu: str, etiket: str | None) -> str | None:
    """Ayarlanmış ipucunun hangi alana ait olduğunu bul.

    Etiket varsa yalnız etikete bakılır: yeni bir şablon `UST_UYRUK` kodunu başka bir soru için
    kullansa bile "Uyruk" ipucu verilmez. Etiket yoksa (eski taranmış şablon) alan koduna dönülür.
    """
    if etiket_sadelestir(etiket):
        return _BILINEN_ETIKETLER.get(_etiket_anahtari(etiket))
    return alan_kodu if alan_kodu in ALAN_BAGLAMI else None


def kisa_alan_komutu(alan_kodu: str, etiket: str | None = None) -> str:
    """Kısa yazı kutusu için okuma komutu: bilinen başlıkta ayarlanmış ipucu, yeni başlıkta etiketli genel ipucu."""
    bilinen = bilinen_alan(alan_kodu, etiket)
    if bilinen:
        return ALAN_BAGLAMI[bilinen]
    temiz = etiket_sadelestir(etiket)
    if not temiz:
        return KISA_ALAN_KOMUT
    return (
        f"Bu kutu anketin '{temiz}' alanıdır. "
        "Yalnızca yazılan metni Türkçe harflere (ç, ğ, ı, İ, ö, ş, ü) dikkat ederek aynen yaz. "
        "Kutuda yazı yoksa boş döndür; önek/yorum ekleme."
    )


def duzeltme_baglami(alan_kodu: str, etiket: str | None = None) -> str:
    bilinen = bilinen_alan(alan_kodu, etiket)
    if bilinen:
        return DUZELTME_BAGLAMI[bilinen]
    temiz = etiket_sadelestir(etiket)
    return f"'{temiz}' alanı" if temiz else "kısa anket alanı"


_YANKI_PARCALARI = (
    "basılı kutu çerçevesini yok say",
    "kutuda hiç yazı yoksa tamamen boş döndür",
    "yalnızca el yazısı veya basılı yanıt metnini",
    "yalnızca kutunun içindeki metni",
    # Kısa alan komutları (`ALAN_BAGLAMI`, `kisa_alan_komutu`)
    "bu kutu anketin '",
    "yalnızca yazılan metni türkçe harflere",
    "kutuda yazı yoksa boş döndür",
)

_META_BOS_IFADELER = {
    "boş",
    "[boş]",
    "(boş)",
    "bos",
    "[bos]",
    "(bos)",
    "metin yok",
    "[metin yok]",
    "(metin yok)",
    "yazı yok",
    "yazi yok",
    "[yazı yok]",
    "görselde metin yok",
    "görselde yazı yok",
    "gorselde metin yok",
    "boş alan",
    "boş kutu",
    "bos alan",
    "bos kutu",
    "empty",
    "[empty]",
    "(empty)",
    "none",
    "null",
    "n/a",
    "-",
    "<figure/>",
    "<figure>",
    "</figure>",
}
# MoganOCR boş kutuda sayfa düzeni etiketi döndürebiliyor (ör. `<header></header>`).
_DUZEN_ETIKETI_DESEN = re.compile(r"</?(?:figure|header|footer)\s*/?>", re.IGNORECASE)
_ONEK_DESEN = re.compile(
    r"^\s*(?:metin|yanıt|yanit|yazı|yazi|çıktı|cikti|transkript|cevap|text)\s*[:：\-]\s*",
    re.IGNORECASE,
)


def vlm_metin_temizle(metin: str) -> str:
    """VLM yanıtındaki markdown/önek/tırnak/yönerge yankısı gürültüsünü temizle; gerçek 'Yok.' yanıtını koru."""
    temiz = (metin or "").strip()
    if not temiz:
        return ""

    temiz = _DUZEN_ETIKETI_DESEN.sub("", temiz).strip()
    if not temiz:
        return ""

    # Markdown kod bloğu varsa içeriğini çıkar
    if temiz.startswith("```"):
        satirlar = temiz.splitlines()
        if satirlar and satirlar[0].startswith("```"):
            satirlar = satirlar[1:]
        if satirlar and satirlar[-1].strip() == "```":
            satirlar = satirlar[:-1]
        temiz = "\n".join(satirlar).strip()

    for _ in range(2):
        temiz = _ONEK_DESEN.sub("", temiz).strip()
        if len(temiz) >= 2 and (
            (temiz[0] == '"' and temiz[-1] == '"') or (temiz[0] == "'" and temiz[-1] == "'")
        ):
            temiz = temiz[1:-1].strip()

    kucuk = temiz.replace("İ", "i").replace("I", "ı").lower().strip(" .")
    if kucuk in _META_BOS_IFADELER or temiz.lower() in _META_BOS_IFADELER:
        # "Yok." ve "Yok" gerçek katılımcı yanıtıdır; burada kesinlikle elenmez.
        return ""
    if any(p in kucuk for p in _YANKI_PARCALARI):
        return ""
    return temiz


def supheli_kelime_indeksleri(ham: str, puanlar: list[dict]) -> list[int]:
    """Seçilen model belirteci 0,70 altındaysa ilgili sözcüğü işaretle (#154)."""
    baytlar = bytearray()
    dusuk = []
    for kayit in puanlar:
        if not isinstance(kayit, dict):
            return []
        puan = kayit.get("logprob")
        if not isinstance(puan, (int, float)) or not math.isfinite(puan) or puan > 0:
            return []
        parca = kayit.get("bytes")
        if not isinstance(parca, list):
            return []
        try:
            baytlar.extend(bytes(parca))
        except (TypeError, ValueError):
            return []
        dusuk.extend([puan < math.log(0.70)] * len(parca))
    if not ham or baytlar != ham.encode("utf-8"):
        return []

    sonuc = []
    for i, kelime in enumerate(re.finditer(r"\S+", ham)):
        bas = len(ham[:kelime.start()].encode("utf-8"))
        son = bas + len(kelime.group().encode("utf-8"))
        if any(dusuk[bas:son]):
            sonuc.append(i)
    return sonuc


@dataclass
class MotorSonucu:
    metin: str
    guven: float | None = None
    sure_sn: float = 0.0
    gerekce: str | None = None
    notlar: list[str] = field(default_factory=list)
    oneri: str | None = None
    supheli_kelimeler: list[int] = field(default_factory=list)


class MetinMotoru(Protocol):
    """`etiket_destekli = True` olan motorlara `oku_kirpim(..., etiket=...)` ile alan başlığı da verilir."""

    ad: str

    def oku_kirpim(self, goruntu: np.ndarray, alan_kodu: str, bolum: str) -> MotorSonucu:
        ...


class SadeceKirpmaMotoru:
    """VLM/OCR motoru olmadan kırpma ve boş kutu akışını doğrulamak için güvenli yer tutucu.

    Dolu kutuları otomatik kabul etmez; `motor_yapilandirilmadi` gerekçesiyle incelemeye düşürür.
    """

    ad = "kirpma"

    def oku_kirpim(self, goruntu: np.ndarray, alan_kodu: str, bolum: str) -> MotorSonucu:
        return MotorSonucu(metin="", guven=None, sure_sn=0.0, gerekce="motor_yapilandirilmadi")


def _boyut_sinirla(goruntu: np.ndarray, max_kenar: int = VLM_MAX_KENAR) -> np.ndarray:
    h, w = goruntu.shape[:2]
    en_uzun = max(h, w)
    if en_uzun <= max_kenar:
        return goruntu
    olcek = max_kenar / en_uzun
    yeni_w = max(1, int(round(w * olcek)))
    yeni_h = max(1, int(round(h * olcek)))
    return cv2.resize(goruntu, (yeni_w, yeni_h), interpolation=cv2.INTER_AREA)


class OllamaMotoru:
    """Yerel Ollama VLM adaptörü (ör. `qwen3.5:4b`, `hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0`)."""

    etiket_destekli = True

    def __init__(
        self,
        model: str = "qwen3.5:4b",
        url: str = "http://127.0.0.1:11434",
        zaman_asimi: float = 90.0,
        think: bool = False,
        on_isle: bool = True,
        alan_baglami: bool = True,
        son_duzeltme: bool = False,
        duzeltme_model: str | None = None,
        kisa_kenar_px: int = 0,
        kelime_vurgusu: bool = False,
    ) -> None:
        parsed = urllib.parse.urlparse(url)
        if parsed.hostname not in YEREL_SUNUCULAR:
            raise ValueError(
                f"Güvenlik kuralı (#19): Ollama adresi yerel olmalı (localhost/127.0.0.1), verilen: {url}"
            )
        self.model = model
        self.kelime_vurgusu = kelime_vurgusu and "moganocr-tr-1.5" in model.lower()
        self.url = url.rstrip("/")
        self.zaman_asimi = zaman_asimi
        self.think = think
        self.on_isle = on_isle
        self.alan_baglami = alan_baglami
        self.son_duzeltme = son_duzeltme
        self.duzeltme_model = duzeltme_model or model
        if type(kisa_kenar_px) is not int or not 0 <= kisa_kenar_px <= VLM_MAX_KENAR // 2:
            raise ValueError(f"Kısa alan kenar payı 0–{VLM_MAX_KENAR // 2} piksel olmalı.")
        self.kisa_kenar_px = kisa_kenar_px
        self.ad = f"ollama:{model}"

    def _istek_gonder(self, govde: dict) -> dict:
        istek_bytes = json.dumps(govde).encode("utf-8")
        req = urllib.request.Request(
            f"{self.url}/api/generate",
            data=istek_bytes,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with yerel_ac(req, timeout=self.zaman_asimi) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            # Eski çalışma ortamı belirteç puanını kabul etmiyorsa aynı okumayı sürdür.
            if exc.code == 400 and govde.get("logprobs"):
                return self._istek_gonder({k: v for k, v in govde.items() if k != "logprobs"})
            # Eski Ollama sürümleri 'think' parametresini desteklemezse 400 dönebilir -> yeniden dene.
            if exc.code == 400 and "think" in govde:
                sade_govde = {k: v for k, v in govde.items() if k != "think"}
                return self._istek_gonder(sade_govde)
            raise

    def _kisa_alan_duzelt(self, alan_kodu: str, ham_metin: str, etiket: str | None = None) -> str | None:
        """2. katman muhafazakâr Türkçe kısa alan düzeltmesi (`ham_deger` korunur)."""
        baglam = duzeltme_baglami(alan_kodu, etiket)
        komut = (
            f"Aşağıdaki metin el yazısı tanıma çıktısıdır (alan: {baglam}). "
            "Yalnızca bariz OCR harf/yazım hatalarını Türkçe imlaya göre düzelt; "
            "yabancı ifadeleri ve anlamı değiştirme, emin değilsen aynen bırak. "
            "Yalnızca düzeltilmiş metni yaz, yorum veya tırnak ekleme.\n\n"
            f"Ham metin: {ham_metin}\n"
            "Düzeltilmiş metin:"
        )
        govde = {
            "model": self.duzeltme_model,
            "prompt": komut,
            "stream": False,
            "think": self.think,
            "keep_alive": "5m",
            "options": {"temperature": 0.0, "num_predict": 96},
        }
        try:
            veri = self._istek_gonder(govde)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            return None
        temiz = vlm_metin_temizle(veri.get("response") or "")
        return temiz or None

    def oku_kirpim(
        self, goruntu: np.ndarray, alan_kodu: str, bolum: str, etiket: str | None = None
    ) -> MotorSonucu:
        t0 = time.perf_counter()
        hazir = (
            on_isle_el_yazisi(goruntu, ust_bilgi=(bolum == "ust_bilgi"), max_kenar=VLM_MAX_KENAR)
            if self.on_isle
            else goruntu
        )
        kucuk = _boyut_sinirla(hazir, VLM_MAX_KENAR)
        if bolum == "ust_bilgi" and self.kisa_kenar_px:
            pay = self.kisa_kenar_px
            beyaz = 255 if kucuk.ndim == 2 else (255,) * kucuk.shape[2]
            kucuk = _boyut_sinirla(
                cv2.copyMakeBorder(kucuk, pay, pay, pay, pay, cv2.BORDER_CONSTANT, value=beyaz),
                VLM_MAX_KENAR,
            )
        ok, buf = cv2.imencode(".png", kucuk)
        if not ok:
            return MotorSonucu(metin="", sure_sn=time.perf_counter() - t0, gerekce="goruntu_kodlama_hatasi")

        # Açık uçluda soru metni verilmez: #81'de soru yankısı CER'i %21,6'dan %34'e çıkarmıştı.
        if bolum != "ust_bilgi":
            komut = ACIK_UCLU_KOMUT
        elif self.alan_baglami:
            komut = kisa_alan_komutu(alan_kodu, etiket)
        else:
            komut = KISA_ALAN_KOMUT

        govde = {
            "model": self.model,
            "prompt": komut,
            "images": [base64.b64encode(buf.tobytes()).decode("ascii")],
            "stream": False,
            "think": self.think,
            "keep_alive": "5m",
            "options": {"temperature": 0.0, "num_predict": 160},
        }

        if self.kelime_vurgusu and bolum == "acik_uclu":
            govde["logprobs"] = True

        try:
            veri = self._istek_gonder(govde)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            return MotorSonucu(
                metin="",
                sure_sn=time.perf_counter() - t0,
                gerekce="motor_hatasi",
                notlar=[f"{alan_kodu}: Ollama çağrısı başarısız ({exc})"],
            )

        ham = veri.get("response") or ""
        metin = vlm_metin_temizle(ham)
        done_reason = veri.get("done_reason")
        if done_reason == "length":
            return MotorSonucu(
                metin=metin,
                guven=None,
                sure_sn=time.perf_counter() - t0,
                gerekce="yanit_kesildi",
                notlar=[f"{alan_kodu}: Ollama yanıtı belirteç sınırında (length) kesildi"],
            )

        oneri = None
        if self.son_duzeltme and bolum == "ust_bilgi" and metin:
            oneri = self._kisa_alan_duzelt(alan_kodu, metin, etiket)

        supheli = []
        notlar = []
        if govde.get("logprobs"):
            puanlar = veri.get("logprobs")
            if not isinstance(puanlar, list):
                # Ollama puanları reddetti ya da göndermedi: "vurgu yok" ile "vurgu alınamadı" ayrılsın.
                notlar.append(f"{alan_kodu}: belirteç puanı alınamadı; kelime vurgusu yok")
            elif metin == ham.strip():
                supheli = supheli_kelime_indeksleri(ham, puanlar)
        return MotorSonucu(
            metin=metin, guven=None, sure_sn=time.perf_counter() - t0, oneri=oneri,
            supheli_kelimeler=supheli, notlar=notlar,
        )


class HibritMetinMotoru:
    """Kısa alanlar ve açık uçlu yanıtlar için ayrı yerel motorlar kullanan hibrit adaptör (#81)."""

    etiket_destekli = True

    def __init__(self, kisa_motor: MetinMotoru, acik_motor: MetinMotoru) -> None:
        self.kisa_motor = kisa_motor
        self.acik_motor = acik_motor
        self.ad = f"hibrit({kisa_motor.ad}+{acik_motor.ad})"

    def oku_kirpim(
        self, goruntu: np.ndarray, alan_kodu: str, bolum: str, etiket: str | None = None
    ) -> MotorSonucu:
        hedef = self.kisa_motor if bolum == "ust_bilgi" else self.acik_motor
        if etiket is not None and getattr(hedef, "etiket_destekli", False):
            return hedef.oku_kirpim(goruntu, alan_kodu, bolum, etiket=etiket)
        return hedef.oku_kirpim(goruntu, alan_kodu, bolum)


class TesseractMotoru:
    """Yerel Tesseract CLI adaptörü (sentetik/basılı baseline için, ek Python paketi gerektirmez)."""

    def __init__(self, dil: str = "tur", ikili: str = "tesseract") -> None:
        self.dil = dil
        self.ikili = ikili
        self.ad = f"tesseract:{dil}"

    def oku_kirpim(self, goruntu: np.ndarray, alan_kodu: str, bolum: str) -> MotorSonucu:
        t0 = time.perf_counter()
        ok, buf = cv2.imencode(".png", goruntu)
        if not ok:
            return MotorSonucu(metin="", sure_sn=time.perf_counter() - t0, gerekce="goruntu_kodlama_hatasi")

        psm = "7" if bolum == "ust_bilgi" else "6"
        try:
            tamam = subprocess.run(
                [self.ikili, "stdin", "stdout", "-l", self.dil, "--psm", psm],
                input=buf.tobytes(),
                capture_output=True,
                check=False,
                timeout=30,
            )
        except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
            return MotorSonucu(
                metin="",
                sure_sn=time.perf_counter() - t0,
                gerekce="motor_hatasi",
                notlar=[f"{alan_kodu}: Tesseract çalıştırılamadı ({exc})"],
            )

        if tamam.returncode != 0:
            hata = tamam.stderr.decode("utf-8", errors="replace").strip()
            return MotorSonucu(
                metin="",
                sure_sn=time.perf_counter() - t0,
                gerekce="motor_hatasi",
                notlar=[f"{alan_kodu}: Tesseract hata kodu {tamam.returncode}: {hata}"],
            )
        metin = tamam.stdout.decode("utf-8", errors="replace").strip()
        return MotorSonucu(metin=metin, guven=None, sure_sn=time.perf_counter() - t0)


def ollama_modellerini_listele(
    url: str = "http://127.0.0.1:11434",
    zaman_asimi: float = 1.5,
) -> tuple[bool, list[str]]:
    """Yerel Ollama sunucusunun erişilebilirliğini ve kurulu model adlarını döndür (#19)."""
    parsed = urllib.parse.urlparse(url)
    if parsed.hostname not in YEREL_SUNUCULAR:
        raise ValueError(
            f"Güvenlik kuralı (#19): Ollama adresi yerel olmalı (localhost/127.0.0.1), verilen: {url}"
        )
    req = urllib.request.Request(f"{url.rstrip('/')}/api/tags", method="GET")
    try:
        with yerel_ac(req, timeout=zaman_asimi) as resp:
            veri = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return False, []
    modeller = sorted({str(m["name"]) for m in veri.get("models", []) if m.get("name")})
    return True, modeller


def motor_olustur(
    motor_tipi: str,
    *,
    model: str | None = None,
    acik_model: str | None = None,
    url: str = "http://127.0.0.1:11434",
    dil: str = "tur",
    son_duzeltme: bool = False,
    kelime_vurgusu: bool = False,
) -> MetinMotoru:
    """Ad veya seçeneklerden yerel el yazısı motoru oluştur."""
    if motor_tipi == "kirpma":
        return SadeceKirpmaMotoru()
    if motor_tipi == "tesseract":
        return TesseractMotoru(dil=dil)
    if motor_tipi == "ollama":
        return OllamaMotoru(
            model=model or VARSAYILAN_KISA_MODEL,
            url=url,
            son_duzeltme=son_duzeltme,
            kelime_vurgusu=kelime_vurgusu,
        )
    if motor_tipi == "hibrit":
        return HibritMetinMotoru(
            kisa_motor=OllamaMotoru(
                model=model or VARSAYILAN_KISA_MODEL,
                url=url,
                son_duzeltme=son_duzeltme,
            ),
            acik_motor=OllamaMotoru(
                model=acik_model or VARSAYILAN_ACIK_MODEL,
                url=url,
                son_duzeltme=False,
                kelime_vurgusu=kelime_vurgusu,
            ),
        )
    raise ValueError(f"Desteklenmeyen motor: {motor_tipi}")


def toplu_kirpim_oku(
    isler: list[tuple[np.ndarray, str, str]],
    motor: MetinMotoru,
    etiketler: dict[str, str] | None = None,
) -> list[MotorSonucu]:
    """Kırpımları yerel motorla oku; `HibritMetinMotoru` için iki geçişte VRAM değişimini önle.

    `isler`: `(goruntu, alan_kodu, bolum)` listesi. Çıktı sırası girdi sırasıyla birebir aynıdır.
    `etiketler`: alan kodu → şablondaki alan başlığı; yalnız `etiket_destekli` motorlara iletilir.
    """
    if not isler:
        return []
    etiketli = bool(etiketler) and getattr(motor, "etiket_destekli", False)

    def oku(goruntu: np.ndarray, kod: str, bolum: str) -> MotorSonucu:
        etiket = etiketler.get(kod) if etiketli else None
        if etiket:
            return motor.oku_kirpim(goruntu, kod, bolum, etiket=etiket)
        return motor.oku_kirpim(goruntu, kod, bolum)

    if not isinstance(motor, HibritMetinMotoru):
        return [oku(goruntu, kod, bolum) for goruntu, kod, bolum in isler]

    sonuclar: list[MotorSonucu | None] = [None] * len(isler)
    kisa_indeksler = [idx for idx, (_, _, bolum) in enumerate(isler) if bolum == "ust_bilgi"]
    acik_indeksler = [idx for idx, (_, _, bolum) in enumerate(isler) if bolum != "ust_bilgi"]
    for idx in kisa_indeksler + acik_indeksler:
        goruntu, kod, bolum = isler[idx]
        sonuclar[idx] = oku(goruntu, kod, bolum)
    return [s for s in sonuclar if s is not None]
