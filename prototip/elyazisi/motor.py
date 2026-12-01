"""El yazısı alanları için takılabilir yerel okuma motoru arayüzü ve adaptörleri.

Gizlilik kuralı (`AGENTS.md`, `#19` veri işleme ortamı):
- Tüm adaptörler yalnızca yerel (çevrimdışı / localhost) çalışma için tasarlanmıştır.
- `OllamaMotoru`, varsayılan olarak localhost dışındaki adreslere istek göndermez.
"""
from __future__ import annotations

import base64
import json
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Protocol

import cv2
import numpy as np

YEREL_SUNUCULAR = {"localhost", "127.0.0.1", "::1"}
VLM_MAX_KENAR = 1024  # 4 GB VRAM güvenliği için kırpım üst çözünürlük sınırı (#3)

KISA_ALAN_KOMUT = (
    "Bu görselde bir anket formunun kısa bilgi alanına yazılmış Türkçe metin var. "
    "Hiçbir ekleme, yorum veya düzeltme yapmadan yalnızca gördüğün metni aynen yaz. "
    "Metin yoksa yalnızca boş döndür."
)
ACIK_UCLU_KOMUT = (
    "Bu görselde bir anket formunun açık uçlu yanıt alanına yazılmış Türkçe metin var. "
    "Hiçbir özetleme, yorum veya ekleme yapmadan yalnızca gördüğün metni birebir transkript et. "
    "Metin yoksa yalnızca boş döndür."
)


@dataclass
class MotorSonucu:
    metin: str
    guven: float | None = None
    sure_sn: float = 0.0
    gerekce: str | None = None
    notlar: list[str] = field(default_factory=list)


class MetinMotoru(Protocol):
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
    """Yerel Ollama VLM adaptörü (ör. `qwen2.5vl:3b`, `qwen3-vl:2b`)."""

    def __init__(
        self,
        model: str = "qwen2.5vl:3b",
        url: str = "http://127.0.0.1:11434",
        zaman_asimi: float = 60.0,
    ) -> None:
        parsed = urllib.parse.urlparse(url)
        if parsed.hostname not in YEREL_SUNUCULAR:
            raise ValueError(
                f"Güvenlik kuralı (#19): Ollama adresi yerel olmalı (localhost/127.0.0.1), verilen: {url}"
            )
        self.model = model
        self.url = url.rstrip("/")
        self.zaman_asimi = zaman_asimi
        self.ad = f"ollama:{model}"

    def oku_kirpim(self, goruntu: np.ndarray, alan_kodu: str, bolum: str) -> MotorSonucu:
        t0 = time.perf_counter()
        kucuk = _boyut_sinirla(goruntu, VLM_MAX_KENAR)
        ok, buf = cv2.imencode(".png", kucuk)
        if not ok:
            return MotorSonucu(metin="", sure_sn=time.perf_counter() - t0, gerekce="goruntu_kodlama_hatasi")

        komut = KISA_ALAN_KOMUT if bolum == "ust_bilgi" else ACIK_UCLU_KOMUT
        istek_govdesi = json.dumps({
            "model": self.model,
            "prompt": komut,
            "images": [base64.b64encode(buf.tobytes()).decode("ascii")],
            "stream": False,
            "options": {"temperature": 0.0},
        }).encode("utf-8")

        req = urllib.request.Request(
            f"{self.url}/api/generate",
            data=istek_govdesi,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.zaman_asimi) as resp:
                veri = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            return MotorSonucu(
                metin="",
                sure_sn=time.perf_counter() - t0,
                gerekce="motor_hatasi",
                notlar=[f"{alan_kodu}: Ollama çağrısı başarısız ({exc})"],
            )

        metin = (veri.get("response") or "").strip()
        return MotorSonucu(metin=metin, guven=None, sure_sn=time.perf_counter() - t0)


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
