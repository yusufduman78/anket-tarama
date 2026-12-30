"""El yazısı motorunu arka planda hazırla (#163).

Uygulama açılır açılmaz kullanılabilir; bu sırada arka planda:

1. Ollama kurulu değilse kurulur (macOS: kullanıcının `~/Applications` klasörüne,
   Windows: kullanıcı hesabına sessiz kurulum; Linux'ta yönetici izni gerektiği için yalnız yol gösterilir),
2. kapalıysa başlatılır,
3. eksik hibrit modelleri Ollama'nın HTTP API'siyle indirilir.

Her adımın durumu `durum()` ile okunur; arayüz `/api/elyazisi/durum` üzerinden ilerleme çubuğu gösterir.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import ssl
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

import certifi

from prototip.elyazisi.motor import VARSAYILAN_ACIK_MODEL, VARSAYILAN_KISA_MODEL, ollama_modellerini_listele
from prototip.yerel_ag import yerel_ac

from .ollama_baslatici import PENCERESIZ, ollama_komutu_bul, ollama_sunucusunu_baslat

OLLAMA_URL = "http://127.0.0.1:11434"
HIBRIT_MODELLERI = (VARSAYILAN_KISA_MODEL, VARSAYILAN_ACIK_MODEL)
MAC_OLLAMA_INDIRME = "https://ollama.com/download/Ollama-darwin.zip"
WINDOWS_OLLAMA_INDIRME = "https://ollama.com/download/OllamaSetup.exe"
# İndirilen paket yalnız Ollama'nın kendi imzasını taşıyorsa kurulur (#165 incelemesi).
OLLAMA_APPLE_EKIP = "3MU9H2V9Y9"  # Developer ID Application: Infra Technologies, Inc (Ollama)
OLLAMA_WINDOWS_YAYINCI = "Ollama Inc."
ACILIS_BEKLEME_SN = 45.0

# Aşamalar: arayüz bunlara göre metin seçer.
BEKLIYOR = "bekliyor"
OLLAMA_KURULUYOR = "ollama_kuruluyor"
OLLAMA_BASLATILIYOR = "ollama_baslatiliyor"
INDIRILIYOR = "indiriliyor"
HAZIR = "hazir"
OLLAMA_YOK = "ollama_yok"
HATA = "hata"
SURUYOR = (BEKLIYOR, OLLAMA_KURULUYOR, OLLAMA_BASLATILIYOR, INDIRILIYOR)

Ilerleme = Callable[[int, int], None]  # (inen bayt, toplam bayt; bilinmiyorsa 0)


def eksik_modeller(kurulu: list[str], gereken: tuple[str, ...] = HIBRIT_MODELLERI) -> list[str]:
    """Kurulu listede olmayan modeller (etiketsiz ad `:latest` sayılır)."""
    kume = set(kurulu)
    return [m for m in dict.fromkeys(gereken) if m not in kume and not (":" not in m and f"{m}:latest" in kume)]


def model_cek(model: str, ilerleme: Ilerleme, url: str = OLLAMA_URL) -> None:
    """`/api/pull` akışını okuyup ilerlemeyi bildir; Ollama hata döndürürse RuntimeError."""
    istek = urllib.request.Request(
        f"{url}/api/pull",
        data=json.dumps({"model": model, "stream": True}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    katmanlar: dict[str, tuple[int, int]] = {}
    with yerel_ac(istek, timeout=60) as yanit:
        for satir in yanit:
            if not satir.strip():
                continue
            parca = json.loads(satir)
            if parca.get("error"):
                raise RuntimeError(str(parca["error"]))
            ozet = parca.get("digest")
            if ozet and parca.get("total"):
                katmanlar[ozet] = (int(parca.get("completed") or 0), int(parca["total"]))
                ilerleme(sum(c for c, _ in katmanlar.values()), sum(t for _, t in katmanlar.values()))
            if parca.get("status") == "success":
                return
    raise RuntimeError("indirme yarıda kesildi")


def _tls_baglami() -> ssl.SSLContext:
    """Sistemin kök sertifikalarına certifi'ninkileri ekle.

    python.org'un macOS kurulumu "Install Certificates" çalıştırılana kadar kök sertifikasızdır;
    yalnız varsayılan bağlamla indirme CERTIFICATE_VERIFY_FAILED verir.
    """
    baglam = ssl.create_default_context()
    baglam.load_verify_locations(cafile=certifi.where())
    return baglam


def dosya_indir(url: str, hedef: Path, ilerleme: Ilerleme) -> None:
    with urllib.request.urlopen(url, timeout=60, context=_tls_baglami()) as yanit, open(hedef, "wb") as cikti:
        toplam = int(yanit.headers.get("Content-Length") or 0)
        inen = 0
        while blok := yanit.read(1 << 20):
            cikti.write(blok)
            inen += len(blok)
            ilerleme(inen, toplam)


class ImzaHatasi(RuntimeError):
    """İndirilen Ollama paketi beklenen yayıncının geçerli imzasını taşımıyor."""


Calistir = Callable[..., subprocess.CompletedProcess]


def mac_imzasini_dogrula(uygulama: Path, calistir: Calistir = subprocess.run) -> None:
    """Paket bütünüyle imzalı ve Ollama'nın Apple ekibine ait değilse ImzaHatasi."""
    dogrula = calistir(["codesign", "--verify", "--deep", "--strict", str(uygulama)], capture_output=True, text=True)
    if dogrula.returncode != 0:
        raise ImzaHatasi(f"Ollama paketinin imzası geçersiz: {(dogrula.stderr or '').strip()[:200]}")
    bilgi = calistir(["codesign", "-dv", str(uygulama)], capture_output=True, text=True)
    if f"TeamIdentifier={OLLAMA_APPLE_EKIP}" not in (bilgi.stderr or "") + (bilgi.stdout or ""):
        raise ImzaHatasi("Ollama paketi beklenen geliştiricinin imzasını taşımıyor.")


def _powershell_yolu() -> str:
    """Tam yol: Windows, çıplak adı önce çalışma klasöründe arar."""
    return os.environ.get("SystemRoot", r"C:\Windows") + r"\System32\WindowsPowerShell\v1.0\powershell.exe"


def windows_imzasini_dogrula(kurulum: Path, calistir: Calistir = subprocess.run) -> None:
    """Authenticode imzası geçerli ve yayıncısı Ollama Inc. değilse ImzaHatasi."""
    betik = (
        "$ErrorActionPreference = 'Stop'; "
        "Import-Module (Join-Path $PSHOME 'Modules/Microsoft.PowerShell.Security/Microsoft.PowerShell.Security.psd1'); "
        "$s = Get-AuthenticodeSignature -LiteralPath $env:ANKET_OLLAMA_IMZA_DOSYASI; "
        "$s.Status.ToString(); "
        "if ($s.SignerCertificate) { $s.SignerCertificate.GetNameInfo('SimpleName', $false) }"
    )
    ortam = dict(os.environ, ANKET_OLLAMA_IMZA_DOSYASI=str(kurulum))
    # Üst süreç pwsh ise Windows PowerShell kendi sistem modüllerini yüklesin.
    ortam.pop("PSModulePath", None)
    sonuc = calistir(
        [_powershell_yolu(), "-NoProfile", "-NonInteractive", "-Command", betik],
        capture_output=True, text=True, errors="replace", env=ortam, creationflags=PENCERESIZ,
    )
    satirlar = (sonuc.stdout or "").strip().splitlines()
    durum = satirlar[0].strip() if satirlar else ""
    yayinci = satirlar[1].strip() if len(satirlar) > 1 else ""
    if sonuc.returncode != 0 or durum != "Valid":
        raise ImzaHatasi(f"Ollama kurulum dosyasının imzası doğrulanamadı ({durum or 'yanıt yok'}).")
    if yayinci != OLLAMA_WINDOWS_YAYINCI:
        raise ImzaHatasi("Ollama kurulum dosyası beklenen yayıncının imzasını taşımıyor.")


def ollama_kur(ilerleme: Ilerleme, sistem: str | None = None, calistir: Calistir = subprocess.run) -> str | None:
    """Ollama'yı kullanıcı hesabına kur; kurulan `ollama` komutunun yolunu ya da None döndür.

    İndirilen paket çalıştırılmadan/yerine konmadan önce imzası doğrulanır.
    """
    sistem = sistem or platform.system()
    if sistem == "Darwin":
        hedef = Path.home() / "Applications" / "Ollama.app"
        with tempfile.TemporaryDirectory() as gecici:
            zip_yolu = Path(gecici) / "Ollama-darwin.zip"
            dosya_indir(MAC_OLLAMA_INDIRME, zip_yolu, ilerleme)
            acik = Path(gecici) / "acik"
            # ditto uygulama paketindeki bağlantıları ve izinleri korur.
            calistir(["ditto", "-x", "-k", str(zip_yolu), str(acik)], check=True)
            mac_imzasini_dogrula(acik / "Ollama.app", calistir)
            hedef.parent.mkdir(exist_ok=True)
            if hedef.exists():
                shutil.rmtree(hedef)
            shutil.move(str(acik / "Ollama.app"), str(hedef))
        return ollama_komutu_bul()
    if sistem == "Windows":
        with tempfile.TemporaryDirectory() as gecici:
            kurulum = Path(gecici) / "OllamaSetup.exe"
            dosya_indir(WINDOWS_OLLAMA_INDIRME, kurulum, ilerleme)
            windows_imzasini_dogrula(kurulum, calistir)
            calistir([str(kurulum), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], check=True)
        return ollama_komutu_bul()
    return None  # Linux: kurulum yönetici izni ister; arayüz komutu gösterir.


class ModelHazirlayici:
    """Ollama kurulumu, açılışı ve model indirmesini tek arka plan işinde yürütür."""

    def __init__(
        self,
        ollama_kurulsun: bool = True,
        model_indirilsin: bool = True,
        kayit: Callable[[str], None] | None = None,
        *,
        listele: Callable[[], tuple[bool, list[str]]] = ollama_modellerini_listele,
        komut_bul: Callable[[], str | None] = ollama_komutu_bul,
        sunucu_baslat: Callable[[str], bool] = ollama_sunucusunu_baslat,
        kur: Callable[[Ilerleme], str | None] = ollama_kur,
        cek: Callable[[str, Ilerleme], None] = model_cek,
        acilis_bekleme_sn: float = ACILIS_BEKLEME_SN,
    ):
        self.ollama_kurulsun = ollama_kurulsun
        self.model_indirilsin = model_indirilsin
        self._kayit = kayit or (lambda _metin: None)
        self._listele, self._komut_bul, self._sunucu_baslat = listele, komut_bul, sunucu_baslat
        self._kur, self._cek = kur, cek
        self._acilis_bekleme_sn = acilis_bekleme_sn
        self._kilit = threading.Lock()
        self._is: threading.Thread | None = None
        self._son_yuzde = -1
        self._durum: dict = {"asama": BEKLIYOR, "model": None, "inen": 0, "toplam": 0,
                             "sira": 0, "model_sayisi": 0, "mesaj": None}

    def durum(self) -> dict:
        with self._kilit:
            return dict(self._durum)

    def baslat(self) -> bool:
        """Arka plan işini başlat (zaten sürüyorsa ya da bittiyse yeniden başlatmaz, hata sonrası dener)."""
        with self._kilit:
            if self._is is not None and self._is.is_alive():
                return False
            if self._durum["asama"] == HAZIR:
                return False
            self._is = threading.Thread(target=self._calis_guvenli, name="model-hazirlik", daemon=True)
            self._is.start()
            return True

    def bekle(self, zaman_asimi: float | None = None) -> None:
        if self._is is not None:
            self._is.join(zaman_asimi)

    def _guncelle(self, **alanlar) -> None:
        with self._kilit:
            self._durum.update(alanlar)

    def _ilerleme(self, etiket: str) -> Ilerleme:
        def bildir(inen: int, toplam: int) -> None:
            self._guncelle(inen=inen, toplam=toplam)
            yuzde = int(100 * inen / toplam) if toplam else -1
            if yuzde >= 0 and yuzde // 10 != self._son_yuzde // 10:
                self._son_yuzde = yuzde
                self._kayit(f"  {etiket}: %{yuzde} ({inen / 1e9:.1f}/{toplam / 1e9:.1f} GB)")
        self._son_yuzde = -1
        return bildir

    def _calis_guvenli(self) -> None:
        try:
            self._calis()
        except Exception as exc:  # ağ kesintisi, disk dolu vb.: uygulama açık kalsın, arayüz tekrar denetsin
            self._guncelle(asama=HATA, mesaj=str(exc) or exc.__class__.__name__)
            self._kayit(f"El yazısı hazırlığı tamamlanamadı: {exc}")

    def _calis(self) -> None:
        self._guncelle(asama=BEKLIYOR, mesaj=None, inen=0, toplam=0)
        ok, modeller = self._listele()
        if not ok:
            komut = self._komut_bul()
            if komut is None and self.ollama_kurulsun:
                self._guncelle(asama=OLLAMA_KURULUYOR)
                self._kayit("Ollama kurulu değil; indirilip kuruluyor (bir kez)...")
                komut = self._kur(self._ilerleme("Ollama"))
            if komut is None:
                self._guncelle(asama=OLLAMA_YOK)
                self._kayit("Ollama bulunamadı; el yazısı motorsuz okunup incelemeye düşer.")
                return
            self._guncelle(asama=OLLAMA_BASLATILIYOR, inen=0, toplam=0)
            self._sunucu_baslat(komut)
            son = time.monotonic() + self._acilis_bekleme_sn
            while not ok and time.monotonic() < son:
                time.sleep(1.0)
                ok, modeller = self._listele()
            if not ok:
                self._guncelle(asama=HATA, mesaj="Ollama başlatıldı ama yanıt vermedi.")
                self._kayit("Ollama başlatıldı ama yanıt vermedi.")
                return
        eksik = eksik_modeller(modeller)
        if eksik and self.model_indirilsin:
            for sira, model in enumerate(eksik, 1):
                self._guncelle(asama=INDIRILIYOR, model=model, sira=sira, model_sayisi=len(eksik), inen=0, toplam=0)
                self._kayit(f"El yazısı modeli indiriliyor ({sira}/{len(eksik)}): {model}")
                self._cek(model, self._ilerleme(model))
        elif eksik:
            self._guncelle(asama=HATA, mesaj=f"Eksik model: {', '.join(eksik)}")
            return
        self._guncelle(asama=HAZIR, model=None, mesaj=None)
        self._kayit("El yazısı modelleri hazır.")
