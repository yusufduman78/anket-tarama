"""Derlenmiş masaüstü uygulamasının girişi (macOS `.app`, Windows `.exe`) (#163).

Python kurulumu istemez: yerel sunucu bu süreçte açılır, arayüz varsayılan tarayıcıda görünür.
Küçük pencere uygulamanın açık olduğunu gösterir; kapatılınca sunucu da kapanır. Uygulama zaten
açıksa ikinci kez başlatmak yeni sunucu açmaz, açık olanı tarayıcıda gösterir.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import socket
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
import webbrowser

ANA_MAKINE = "127.0.0.1"
ILK_PORT = 8000
PORT_DENEMESI = 11
ACILIS_BEKLEME_SN = 60.0
AD = "Anket Tarama"


def gunluk_ac(klasor: Path) -> Path:
    """Penceresiz pakette stdout/stderr yoktur; çıktıyı destek için bir günlük dosyasına yaz."""
    klasor.mkdir(parents=True, exist_ok=True)
    yol = klasor / "gunluk.txt"
    akis = open(yol, "w", encoding="utf-8", buffering=1)  # noqa: SIM115 - süreç boyunca açık kalır
    sys.stdout = sys.stderr = akis
    return yol


def anket_tarama_mi(url: str, zaman_asimi_sn: float = 2.0) -> bool:
    """Bu adreste çalışan, arayüzü hazır bir Anket Tarama sunucusu var mı?"""
    try:
        with urllib.request.urlopen(f"{url}/api/saglik", timeout=zaman_asimi_sn) as yanit:
            bilgi = json.load(yanit)
    except (OSError, ValueError):
        return False
    return (isinstance(bilgi, dict) and "prototip.sozlesme" in (bilgi.get("moduller") or [])
            and bool(bilgi.get("web_arayuz_hazir")))


def port_sec(ilk_port: int = ILK_PORT, acik_olani_kullan: bool = True) -> tuple[int, bool]:
    """(port, zaten_acik): uygulamanın hâlihazırda çalıştığı port, yoksa ilk boş port.

    Açık uygulama ilk boş porttan daha ileride olabilir (açılırken öndeki port doluydu, sonra boşaldı);
    bu yüzden boş port bulununca da aralığın kalanına bakılır.
    """
    bos: int | None = None
    for port in range(ilk_port, ilk_port + PORT_DENEMESI):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as soket:
            try:
                soket.bind((ANA_MAKINE, port))
                dolu = False
            except OSError:
                dolu = True
        if not dolu:
            bos = port if bos is None else bos
            if not acik_olani_kullan:
                break
            continue
        if acik_olani_kullan and anket_tarama_mi(f"http://{ANA_MAKINE}:{port}"):
            return port, True
    if bos is not None:
        return bos, False
    raise RuntimeError(f"{ilk_port}-{ilk_port + PORT_DENEMESI - 1} aralığında boş port bulunamadı.")


class Sunucu:
    """FastAPI uygulamasını ayrı iş parçacığında çalıştırır; ana iş parçacığı pencereye kalır."""

    def __init__(self, port: int, oturum_klasoru: str | None, otomatik_kurulum: bool = True):
        self.url = f"http://{ANA_MAKINE}:{port}"
        self.hata: str | None = None
        self.uygulama = None
        self._port = port
        self._oturum_klasoru = oturum_klasoru
        self._otomatik_kurulum = otomatik_kurulum
        self._uvicorn = None
        self._is = threading.Thread(target=self._calis, name="sunucu", daemon=True)

    def baslat(self) -> None:
        self._is.start()

    def _calis(self) -> None:
        try:
            # Ağır paketler burada yüklenir; pencere beklemeden açılır.
            import uvicorn

            from uygulama.api.model_hazirlik import ModelHazirlayici
            from uygulama.api.sunucu import uygulama_olustur

            hazirlayici = ModelHazirlayici(
                ollama_kurulsun=self._otomatik_kurulum, model_indirilsin=self._otomatik_kurulum, kayit=print,
            )
            self.uygulama = uygulama_olustur(
                oturum_koku=self._oturum_klasoru,
                ollama_otomatik_baslat=self._otomatik_kurulum,
                model_hazirlayici=hazirlayici,
            )
            if self._otomatik_kurulum:
                hazirlayici.baslat()
            ayar = uvicorn.Config(self.uygulama, host=ANA_MAKINE, port=self._port, log_level="warning")
            self._uvicorn = uvicorn.Server(ayar)
            self._uvicorn.run()
            if not self._uvicorn.started:
                self.hata = "Yerel sunucu başlatılamadı."
        except (Exception, SystemExit) as exc:  # uvicorn port hatasında SystemExit verir
            traceback.print_exc()
            self.hata = str(exc) or exc.__class__.__name__

    def hazir_mi(self) -> bool:
        return self._uvicorn is not None and self._uvicorn.started

    def okuma_suruyor_mu(self) -> bool:
        if self.uygulama is None:
            return False
        try:
            oturumlar = self.uygulama.state.yonetici.oturumlari_listele()
        except Exception:  # kapanışı engellemesin
            return False
        return any(o.get("okuma_durumu") == "okunuyor" for o in oturumlar)

    def durdur(self, zaman_asimi_sn: float = 5.0) -> None:
        if self._uvicorn is not None:
            self._uvicorn.should_exit = True
            self._is.join(zaman_asimi_sn)


def pencereyi_ac(sunucu: Sunucu, gunluk: Path, tarayici_ac: bool = True) -> None:
    import tkinter as tk
    from tkinter import messagebox

    kok = tk.Tk()
    kok.title(AD)
    kok.resizable(False, False)
    govde = tk.Frame(kok, padx=28, pady=22)
    govde.pack()
    durum = tk.StringVar(value="Açılıyor…")
    tk.Label(govde, text=AD, font=("TkDefaultFont", 16, "bold")).pack()
    tk.Label(govde, textvariable=durum, justify="center", pady=10).pack()
    dugmeler = tk.Frame(govde)
    dugmeler.pack()
    ac = tk.Button(dugmeler, text="Tarayıcıda aç", state="disabled", command=lambda: webbrowser.open(sunucu.url))
    ac.pack(side="left", padx=4)

    def kapat() -> None:
        if sunucu.okuma_suruyor_mu() and not messagebox.askokcancel(
            AD, "Tarama hâlâ okunuyor. Şimdi kapatırsanız okuma yarıda kalır.", parent=kok
        ):
            return
        kok.destroy()

    tk.Button(dugmeler, text="Kapat", command=kapat).pack(side="left", padx=4)
    kok.protocol("WM_DELETE_WINDOW", kapat)
    if sys.platform == "darwin":
        kok.createcommand("tk::mac::Quit", kapat)
        kok.createcommand("tk::mac::ReopenApplication", lambda: (kok.deiconify(), webbrowser.open(sunucu.url)))

    son = time.monotonic() + ACILIS_BEKLEME_SN

    def izle() -> None:
        if sunucu.hazir_mi():
            durum.set("Uygulama çalışıyor ve tarayıcıda açılır.\nBu pencereyi kapatırsanız uygulama da kapanır.")
            ac.config(state="normal")
            if tarayici_ac:
                webbrowser.open(sunucu.url)
        elif sunucu.hata and anket_tarama_mi(sunucu.url):
            # Art arda iki kez başlatıldı: aynı portu öteki kopya aldı, bu kopya sessizce çekilir.
            if tarayici_ac:
                webbrowser.open(sunucu.url)
            kok.destroy()
        elif sunucu.hata or time.monotonic() > son:
            messagebox.showerror(AD, f"Uygulama açılamadı: {sunucu.hata or 'zaman aşımı'}\n\nGünlük: {gunluk}", parent=kok)
            kok.destroy()
        else:
            kok.after(200, izle)

    kok.after(100, izle)
    kok.mainloop()


def penceresiz_calistir(sunucu: Sunucu) -> int:
    """Derleme sonrası otomatik deneme için: pencere açmadan süreç öldürülene kadar çalış."""
    while sunucu.hata is None:
        time.sleep(0.5)
    return 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", type=int, default=ILK_PORT)
    ap.add_argument("--oturum-klasoru", default=None)
    ap.add_argument("--tarayici-acma", action="store_true", help="açılışta tarayıcıyı açma")
    ap.add_argument("--kurulum-yok", action="store_true", help="Ollama'yı ve modelleri kurma/başlatma")
    ap.add_argument("--penceresiz", action="store_true", help="durum penceresini gösterme (otomatik deneme)")
    args, _ = ap.parse_known_args(argv)  # macOS Finder kendi argümanını ekleyebilir

    if args.oturum_klasoru:
        veri_klasoru = Path(args.oturum_klasoru).parent
    else:
        from uygulama.api.yollar import varsayilan_oturum_koku

        veri_klasoru = varsayilan_oturum_koku().parent

    port, acik = port_sec(args.port, acik_olani_kullan=args.oturum_klasoru is None)
    if acik:
        if not args.tarayici_acma:
            webbrowser.open(f"http://{ANA_MAKINE}:{port}")
        return 0

    gunluk = gunluk_ac(veri_klasoru)
    sunucu = Sunucu(port, args.oturum_klasoru, otomatik_kurulum=not args.kurulum_yok)
    sunucu.baslat()
    if args.penceresiz:
        return penceresiz_calistir(sunucu)
    pencereyi_ac(sunucu, gunluk, tarayici_ac=not args.tarayici_acma)
    sunucu.durdur()
    sys.stdout.flush()
    os._exit(0)  # süren okuma ya da indirme iş parçacığı süreci açık tutmasın


if __name__ == "__main__":
    raise SystemExit(main())
