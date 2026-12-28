"""Çalışan uygulamanın arayüzünü gerçek tarayıcıda dene: dosya türleri, tasarım ve düğmeler (#177).

    python -m pip install -r requirements-deneme.txt
    python uygulama/paket/tarayici_dene.py http://127.0.0.1:8000 [chrome msedge]

Bilgisayarda kurulu Chrome/Edge kullanılır, tarayıcı indirilmez.
"""
from __future__ import annotations

import os
import sys

from playwright.sync_api import expect, sync_playwright

# Operatörün Windows'ta kullanabileceği iki tarayıcı da denenir.
TARAYICILAR = ("chrome", "msedge") if os.name == "nt" else ("chrome",)
BEKLENEN_TURLER = {"stylesheet": {"text/css"}, "script": {"text/javascript", "application/javascript"}}


def arayuzu_dene(adres: str, kanal: str) -> None:
    with sync_playwright() as p:
        tarayici = p.chromium.launch(channel=kanal)
        try:
            sayfa = tarayici.new_page(viewport={"width": 1280, "height": 800}, locale="tr-TR")
            sayfa.set_default_timeout(15_000)
            hatalar: list[str] = []
            yanitlar: list = []
            sayfa.on("pageerror", lambda h: hatalar.append(str(h)))
            sayfa.on("console", lambda m: hatalar.append(m.text) if m.type == "error" else None)
            sayfa.on("response", yanitlar.append)
            sayfa.goto(adres, wait_until="load")

            # 1. CSS ve JS yüklendi, doğru türle geldi.
            gorulen = set()
            for y in yanitlar:
                kaynak = y.request.resource_type
                if kaynak in BEKLENEN_TURLER:
                    tur = y.headers.get("content-type", "").split(";")[0]
                    assert y.ok and tur in BEKLENEN_TURLER[kaynak], f"{y.url}: {y.status} {tur!r}"
                    gorulen.add(kaynak)
            assert gorulen == set(BEKLENEN_TURLER), f"yüklenen kaynaklar eksik: {gorulen}"

            # 2. Tara ekranı açıldı ve tasarım gerçekten uygulandı.
            # #177'de sayfa açılıyordu ama başlık bandı renksiz, logo dev boyuttaydı.
            expect(sayfa.get_by_role("heading", name="Tara", exact=True)).to_be_visible()
            bant = sayfa.locator("header").first
            renk = bant.evaluate("e => getComputedStyle(e).backgroundColor")
            assert renk not in ("rgba(0, 0, 0, 0)", "transparent"), "başlık bandının rengi yok, CSS uygulanmamış"
            logo = bant.locator("svg").first.bounding_box()
            assert logo and logo["width"] <= 64, f"logo boyutu beklenmedik, CSS uygulanmamış: {logo}"

            # 3. Düğmeler çalışıyor.
            sayfa.get_by_role("tab", name="Formlar").click()
            expect(sayfa.get_by_role("heading", name="Formlar", exact=True)).to_be_visible()
            sayfa.get_by_role("button", name="Ayarlar").click()
            expect(sayfa.get_by_role("button", name="Ayarlar")).to_have_attribute("aria-pressed", "true")

            assert not hatalar, f"tarayıcı hataları: {hatalar}"
            print(f"arayüz ({kanal} {tarayici.version}): tamam")
        finally:
            tarayici.close()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    for ad in sys.argv[2:] or TARAYICILAR:
        arayuzu_dene(sys.argv[1], ad)
