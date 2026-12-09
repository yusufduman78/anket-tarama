"""Anket Tarama yerel web demosu için tek komutluk başlatıcı (#98, #75, #76).

Kullanım:
    python -m uygulama.baslat
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser

import uvicorn

from prototip.elyazisi.motor import VARSAYILAN_ACIK_MODEL, VARSAYILAN_KISA_MODEL, ollama_modellerini_listele

from .api.oturum import DEPO_KOKU, varsayilan_oturum_koku
from .api.sunucu import uygulama_olustur, yerel_host_dogrula


def web_derlemesi_gerekli_mi(web_dizini: Path, dist_dizini: Path | None = None) -> bool:
    """`dist/index.html` yoksa ya da arayüz kaynaklarından eskiyse True döndürür."""
    hedef_dist = dist_dizini if dist_dizini is not None else (web_dizini / "dist")
    index_html = hedef_dist / "index.html"
    if not index_html.is_file():
        return True
    dist_zamani = index_html.stat().st_mtime

    izlenecekler = [
        web_dizini / "index.html",
        web_dizini / "package.json",
        web_dizini / "vite.config.ts",
        web_dizini / "tsconfig.json",
    ]
    src_dizini = web_dizini / "src"
    if src_dizini.is_dir():
        izlenecekler.extend(p for p in src_dizini.rglob("*") if p.is_file())

    return any(yol.is_file() and yol.stat().st_mtime > dist_zamani for yol in izlenecekler)


def web_arayuzunu_derle(web_dizini: Path, zorla: bool = False) -> bool:
    """Gerekliyse `npm install` ve `npm run build` çalıştırır; derleme yapıldıysa True döner."""
    if not zorla and not web_derlemesi_gerekli_mi(web_dizini):
        return False
    npm_komutu = shutil.which("npm")
    if not npm_komutu:
        raise RuntimeError(
            "Node.js / npm bulunamadı; web arayüzünü derlemek için Node.js 20+ kurun."
        )
    if not (web_dizini / "node_modules").is_dir():
        subprocess.run([npm_komutu, "install"], cwd=str(web_dizini), check=True)
    subprocess.run([npm_komutu, "run", "build"], cwd=str(web_dizini), check=True)
    return True


HIBRIT_MODELLERI = (VARSAYILAN_KISA_MODEL, VARSAYILAN_ACIK_MODEL)


def ollama_komutu_bul() -> str | None:
    """`ollama` komutunu PATH'te, yoksa macOS/Windows'un olağan kurulum yerlerinde ara."""
    bulunan = shutil.which("ollama")
    if bulunan:
        return bulunan
    adaylar = [Path("/Applications/Ollama.app/Contents/Resources/ollama"), Path("/usr/local/bin/ollama")]
    yerel = os.environ.get("LOCALAPPDATA")
    if yerel:
        adaylar.append(Path(yerel) / "Programs" / "Ollama" / "ollama.exe")
    return next((str(a) for a in adaylar if a.is_file()), None)


def eksik_modeller(kurulu: list[str], gereken: tuple[str, ...] | None = None) -> list[str]:
    """Kurulu listede olmayan modeller (etiketsiz ad `:latest` sayılır); varsayılan: hibrit modelleri."""
    gereken = HIBRIT_MODELLERI if gereken is None else gereken
    kume = set(kurulu)
    return [m for m in dict.fromkeys(gereken) if m not in kume and not (":" not in m and f"{m}:latest" in kume)]


def ollama_hazirla(model_indir: bool = True, bekleme_sn: float = 20.0) -> tuple[bool, list[str]]:
    """Hibrit motor için Ollama'yı hazırla: kapalıysa başlat, eksik modelleri indir.

    Ollama kurulu değilse ya da açılmazsa uygulama yine çalışır; el yazısı motorsuz okunur.
    """
    ok, modeller = ollama_modellerini_listele()
    komut = ollama_komutu_bul()
    if not ok and komut:
        print("Ollama kapalı; başlatılıyor...", flush=True)
        secenek: dict = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "stdin": subprocess.DEVNULL}
        if os.name == "nt":
            secenek["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            secenek["start_new_session"] = True
        try:
            subprocess.Popen([komut, "serve"], **secenek)
        except OSError as exc:
            print(f"Ollama başlatılamadı: {exc}", flush=True)
        son = time.monotonic() + bekleme_sn
        while not ok and time.monotonic() < son:
            time.sleep(1.0)
            ok, modeller = ollama_modellerini_listele()
    if not ok:
        return ok, modeller
    eksik = eksik_modeller(modeller)
    if eksik and model_indir and komut:
        for model in eksik:
            print(f"Hibrit el yazısı modeli indiriliyor: {model} (bir kez; birkaç GB, sürebilir)...", flush=True)
            if subprocess.call([komut, "pull", model]) != 0:
                print(f"  {model} indirilemedi; bu model gereken alanlar incelemeye düşer.", flush=True)
        ok, modeller = ollama_modellerini_listele()
    elif eksik:
        print(f"Eksik hibrit model: {', '.join(eksik)} (indirmek için: ollama pull <model>)", flush=True)
    return ok, modeller


def bos_port_bul(host: str, baslangic_port: int = 8000, deneme_sayisi: int = 11) -> int:
    """Yalnızca izinli yerel host üzerinde bağlanılabilir ilk boş TCP portunu bulur (#19)."""
    yerel_host_dogrula(host)
    aile = socket.AF_INET6 if ":" in host else socket.AF_INET
    for port in range(baslangic_port, baslangic_port + deneme_sayisi):
        with socket.socket(aile, socket.SOCK_STREAM) as soket:
            try:
                soket.bind((host, port))
                return port
            except OSError:
                continue
    raise RuntimeError(
        f"{host} adresinde {baslangic_port}-{baslangic_port + deneme_sayisi - 1} aralığında boş port bulunamadı."
    )


def _tarayiciyi_hazir_olunca_ac(url: str, zaman_asimi_sn: float = 15.0) -> threading.Thread:
    """Yerel sunucu `/api/saglik` yanıtı verdiğinde varsayılan tarayıcıda açar."""

    def bekle_ve_ac() -> None:
        bitis = time.monotonic() + zaman_asimi_sn
        saglik_url = f"{url}/api/saglik"
        while time.monotonic() < bitis:
            try:
                with urllib.request.urlopen(saglik_url, timeout=1.0) as yanit:
                    if yanit.status == 200:
                        webbrowser.open(url)
                        return
            except (urllib.error.URLError, OSError, TimeoutError):
                time.sleep(0.25)

    is_parcacigi = threading.Thread(target=bekle_ve_ac, daemon=True)
    is_parcacigi.start()
    return is_parcacigi


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", default="127.0.0.1", help="yalnızca yerel host (varsayılan: 127.0.0.1)")
    ap.add_argument("--port", type=int, default=8000, help="başlangıç portu (doluysa sıradaki boş port seçilir)")
    ap.add_argument("--oturum-klasoru", default=None, help="tarama oturumlarının saklanacağı klasör")
    ap.add_argument("--yeniden-derle", action="store_true", help="web arayüzünü her durumda yeniden derle")
    ap.add_argument("--derleme-atla", action="store_true", help="web arayüzü derleme kontrolünü atla")
    ap.add_argument("--tarayici-acma", action="store_true", help="açılışta tarayıcıyı otomatik açma")
    ap.add_argument("--model-indirme", action="store_true", help="eksik Ollama modellerini indirme")
    ap.add_argument("--log-duzeyi", default="warning", help="Uvicorn günlük düzeyi (varsayılan: warning)")
    args = ap.parse_args(argv)

    yerel_host_dogrula(args.host)

    web_dizini = DEPO_KOKU / "uygulama" / "web"
    if not args.derleme_atla:
        if args.yeniden_derle or web_derlemesi_gerekli_mi(web_dizini):
            print("Web arayüzü derleniyor (uygulama/web/dist)...", flush=True)
        try:
            web_arayuzunu_derle(web_dizini, zorla=args.yeniden_derle)
        except RuntimeError as exc:
            # Sürüm zip'inde arayüz derlenmiş gelir; Node.js yoksa mevcut derlemeyle devam et.
            if not (web_dizini / "dist" / "index.html").is_file():
                raise
            print(f"Uyarı: {exc} Hazır derlenmiş arayüz kullanılıyor.", flush=True)

    secilen_port = bos_port_bul(args.host, args.port)
    host_metni = f"[{args.host}]" if ":" in args.host else args.host
    url = f"http://{host_metni}:{secilen_port}"
    oturum_koku = Path(args.oturum_klasoru) if args.oturum_klasoru else varsayilan_oturum_koku()
    ollama_ok, modeller = ollama_hazirla(model_indir=not args.model_indirme)

    print("", flush=True)
    print("============================================================", flush=True)
    print("  Anket Tarama Yerel Uygulaması (Demo)", flush=True)
    print("============================================================", flush=True)
    if secilen_port != args.port:
        print(f"  Not       : {args.port} dolu olduğu için {secilen_port} seçildi.", flush=True)
    print(f"  Adres     : {url}", flush=True)
    print(f"  Oturumlar : {oturum_koku}", flush=True)
    if ollama_ok:
        eksik = eksik_modeller(modeller)
        if eksik:
            print(f"  Ollama    : Açık; eksik hibrit model: {', '.join(eksik)}", flush=True)
        else:
            print(f"  Ollama    : Hazır; hibrit modeller kurulu ({len(modeller)} model)", flush=True)
    else:
        print("  Ollama    : Kapalı veya kurulu değil; el yazısı motorsuz okunup incelemeye düşer", flush=True)
    print("  Durdurma  : Bu pencerede Ctrl+C tuşlayın veya pencereyi kapatın.", flush=True)
    print("============================================================", flush=True)

    if not args.tarayici_acma:
        _tarayiciyi_hazir_olunca_ac(url)

    app = uygulama_olustur(oturum_koku=args.oturum_klasoru)
    uvicorn.run(app, host=args.host, port=secilen_port, log_level=args.log_duzeyi)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
