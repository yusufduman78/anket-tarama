"""Derlenmiş uygulamayı uçtan uca dene: açılış, tarayıcıda arayüz, form basma, stüdyo, okuma, karar ve Excel (#163).

    python -m pip install -r requirements-deneme.txt
    python uygulama/paket/dene.py "<Anket Tarama çalıştırılabilir dosyası>"

Uygulama Python'u göremeyen bir ortamla ve geçici oturum klasörüyle açılır; Ollama'ya dokunulmaz.
"""
from __future__ import annotations

import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import zipfile

import httpx

from tarayici_dene import TARAYICILAR, arayuzu_dene

KOK = Path(__file__).resolve().parents[2]
TARAMALAR = KOK / "docs" / "arastirma" / "pilot-ornekleri" / "tarama-2026-12-09"
PORT = 8890


def ortam() -> dict:
    """Python, venv ve paket yolu taşımayan ortam."""
    sil = ("PYTHON", "VIRTUAL_ENV", "CONDA", "PIP_")
    temiz = {k: v for k, v in os.environ.items() if not k.upper().startswith(sil) and k.upper() != "PATH"}
    if os.name == "nt":
        kok = os.environ.get("SystemRoot", r"C:\Windows")
        temiz["PATH"] = rf"{kok}\System32;{kok}"
    else:
        temiz["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin"
    return temiz


def lisanslari_dene(kaynaklar: Path) -> None:
    """Proje lisansı, Python bileşenlerinin envanteri ve web arayüzü bildirimleri pakette mi (#170, #173)?"""
    envanter = (kaynaklar / "UCUNCU-TARAF.md").read_text(encoding="utf-8")
    # Doğrudan (OpenCV, PyMuPDF) ve dolaylı (Starlette, h11) bağımlılıklar.
    for ad in ("Python", "opencv-python-headless", "pymupdf", "starlette", "h11"):
        assert f"**{ad} " in envanter, f"Envanterde yok: {ad}"
    assert "LICENSE-3RD-PARTY.txt" in envanter, "OpenCV üçüncü taraf bildirimi eksik"
    yollar = [yol for satir in envanter.splitlines() if satir.startswith("- ") for yol in re.findall(r"`([^`]+)`", satir)]
    for yol in ("LICENSE", *yollar):
        assert (kaynaklar / yol).is_file() and (kaynaklar / yol).stat().st_size > 0, f"Paket lisansı eksik: {yol}"
    web = (kaynaklar / "uygulama" / "web" / "dist" / "lisanslar.txt").read_text(encoding="utf-8")
    for ad in ("react", "@radix-ui/react-dialog", "@fontsource-variable/inter"):
        assert f"\n{ad} " in web, f"Web lisans listesinde yok: {ad}"
    print(f"lisans ve bildirimler: tamam ({len(yollar)} dosya)")


def dene(c: httpx.Client) -> None:
    def al(yanit: httpx.Response) -> httpx.Response:
        assert yanit.status_code < 300, (yanit.request.url, yanit.status_code, yanit.text[:500])
        return yanit

    assert '<div id="root"' in al(c.get("/")).text
    assert len(al(c.get("/api/sablonlar")).json()["sablonlar"]) == 3
    baski = al(c.post("/api/baskilar", json={"sablon_id": "aday-v2", "adet": 2})).json()["baski"]
    assert al(c.get(f"/api/baskilar/{baski['id']}/pdf")).content.startswith(b"%PDF")
    print("form basma: tamam")

    tanimlar = al(c.get("/api/studyo")).json()["yerlesik_tanimlar"]
    onizleme = al(c.post("/api/studyo/onizle", json=tanimlar[0])).json()
    assert onizleme.get("sayfalar"), list(onizleme)
    print("stüdyo: tamam")

    dosyalar = [("pdf", (y.name, y.read_bytes(), "application/pdf")) for y in sorted(TARAMALAR.glob("nusha-0[67].pdf"))]
    veri = {"arka_planda": "true", "el_yazisi_motoru": "kirpma"}
    j = al(c.post("/api/oturumlar/oku", files=dosyalar, data=veri)).json()
    kimlik = j.get("oturum_id") or j["oturum"]["oturum_id"]
    son = time.monotonic() + 120
    while (d := al(c.get(f"/api/oturumlar/{kimlik}/durum")).json())["oturum"]["okuma_durumu"] == "okunuyor":
        assert time.monotonic() < son, "okuma bitmedi"
        time.sleep(1)
    assert d["oturum"]["okuma_durumu"] == "tamam", d["oturum"]
    assert [f["form_id"] for f in d["oturum"]["formlar"]] == ["N-000006", "N-000007"], d["oturum"]["formlar"]
    print("okuma: tamam", d["ozet"])

    karar = {"form_id": "N-000007", "alan_kodu": "OLCEK_17", "islem": "duzelt", "son_deger": "2", "operator": "deneme"}
    al(c.post(f"/api/oturumlar/{kimlik}/karar", json=karar))
    excel = al(c.get(f"/api/oturumlar/{kimlik}/excel")).content
    assert "xl/workbook.xml" in zipfile.ZipFile(io.BytesIO(excel)).namelist()
    print("karar ve Excel: tamam")


def main() -> int:
    program = Path(sys.argv[1]).resolve()
    kaynaklar = program.parent / "_internal" if os.name == "nt" else program.parent.parent / "Resources"
    lisanslari_dene(kaynaklar)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici:
        surec = subprocess.Popen(
            [str(program), "--penceresiz", "--tarayici-acma", "--kurulum-yok", "--port", str(PORT),
             "--oturum-klasoru", str(Path(gecici) / "veri" / "oturumlar")],
            env=ortam(), cwd=gecici,
        )
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{PORT}", timeout=60) as c:
                bas = time.monotonic()
                while True:
                    try:
                        c.get("/api/saglik").raise_for_status()
                        break
                    except httpx.HTTPError:
                        assert surec.poll() is None, f"uygulama kapandı ({surec.returncode})"
                        assert time.monotonic() - bas < 90, "uygulama açılmadı"
                        time.sleep(0.5)
                print(f"açılış: {time.monotonic() - bas:.1f} sn")
                for kanal in TARAYICILAR:
                    arayuzu_dene(f"http://127.0.0.1:{PORT}", kanal)
                dene(c)
        except BaseException:
            gunluk = Path(gecici) / "veri" / "gunluk.txt"
            print("--- günlük ---\n" + (gunluk.read_text(encoding="utf-8") if gunluk.is_file() else "(yok)"))
            raise
        finally:
            surec.kill()
            surec.wait(10)
    print("Derlenmiş uygulama denemesi geçti.")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
