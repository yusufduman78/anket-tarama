"""Yerel insan incelemesi (HITL) HTTP sunucusu ve CLI (`#18`, `#19`).

Gizlilik kuralı (`AGENTS.md`, `#19`):
- Sunucu yalnızca yerel adreslere (`127.0.0.1`, `localhost`, `::1`) bağlanır.
- Arayüz haricî CDN/ağ çağrısı olmadan tamamen çevrimdışı çalışır.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .depo import IncelemeDeposu

YEREL_SUNUCULAR = {"127.0.0.1", "localhost", "::1"}
ARAYUZ_DOSYASI = Path(__file__).with_name("arayuz.html")


def sunucu_olustur(
    depo: IncelemeDeposu,
    host: str = "127.0.0.1",
    port: int = 8765,
) -> ThreadingHTTPServer:
    """Yalnızca yerel adrese bağlanan ThreadingHTTPServer örneği oluştur."""
    if host not in YEREL_SUNUCULAR:
        raise ValueError(
            f"Güvenlik kuralı (#19): İnceleme sunucusu yalnızca yerel adreste çalışabilir, verilen: {host}"
        )

    arayuz_html = ARAYUZ_DOSYASI.read_bytes()

    class IncelemeIstekIsleyici(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:
            return

        def _json_gonder(self, durum: int, veri: dict | list) -> None:
            govde = json.dumps(veri, ensure_ascii=False).encode("utf-8")
            self.send_response(durum)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(govde)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(govde)

        def do_GET(self) -> None:
            ayrilmis = urllib.parse.urlparse(self.path)
            yol = ayrilmis.path
            sorgu = urllib.parse.parse_qs(ayrilmis.query)

            if yol == "/":
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(arayuz_html)))
                self.end_headers()
                self.wfile.write(arayuz_html)
                return

            if yol == "/api/ozet":
                self._json_gonder(HTTPStatus.OK, depo.ozet())
                return

            if yol == "/api/kuyruk":
                oncelik_raw = sorgu.get("oncelik", [None])[0]
                try:
                    oncelik = int(oncelik_raw) if oncelik_raw else None
                except ValueError:
                    self._json_gonder(HTTPStatus.BAD_REQUEST, {"hata": "Geçersiz öncelik parametresi"})
                    return
                self._json_gonder(HTTPStatus.OK, {"kuyruk": depo.kuyruk(oncelik=oncelik)})
                return

            if yol == "/api/goruntu":
                hedef_yol = sorgu.get("yol", [""])[0]
                try:
                    dosya = depo.goruntu_yolu_dogrula(hedef_yol)
                except PermissionError as exc:
                    self._json_gonder(HTTPStatus.FORBIDDEN, {"hata": str(exc)})
                    return
                if dosya is None:
                    self._json_gonder(HTTPStatus.NOT_FOUND, {"hata": "Görüntü bulunamadı"})
                    return
                icerik = dosya.read_bytes()
                tur = "image/jpeg" if dosya.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", tur)
                self.send_header("Content-Length", str(len(icerik)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(icerik)
                return

            self._json_gonder(HTTPStatus.NOT_FOUND, {"hata": "Uç nokta bulunamadı"})

        def do_POST(self) -> None:
            ayrilmis = urllib.parse.urlparse(self.path)
            if ayrilmis.path != "/api/karar":
                self._json_gonder(HTTPStatus.NOT_FOUND, {"hata": "Uç nokta bulunamadı"})
                return

            uzunluk = int(self.headers.get("Content-Length", "0") or "0")
            if uzunluk <= 0 or uzunluk > 1_000_000:
                self._json_gonder(HTTPStatus.BAD_REQUEST, {"hata": "Geçersiz istek gövdesi"})
                return

            try:
                veri = json.loads(self.rfile.read(uzunluk).decode("utf-8"))
                kayit = depo.karar_kaydet(
                    form_id=veri.get("form_id", ""),
                    alan_kodu=veri.get("alan_kodu", ""),
                    islem=veri.get("islem", ""),
                    operator=veri.get("operator", ""),
                    son_deger=veri.get("son_deger"),
                    durum=veri.get("durum"),
                )
            except (json.JSONDecodeError, ValueError) as exc:
                self._json_gonder(HTTPStatus.BAD_REQUEST, {"hata": str(exc)})
                return
            except KeyError as exc:
                self._json_gonder(HTTPStatus.NOT_FOUND, {"hata": str(exc)})
                return

            self._json_gonder(HTTPStatus.OK, {"kayit": kayit, "ozet": depo.ozet()})

    return ThreadingHTTPServer((host, port), IncelemeIstekIsleyici)


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cikti", required=True, help="birlesik çıktılarının bulunduğu klasör (katman_a.jsonl/csv)")
    ap.add_argument("--kirpim-klasoru", action="append", default=[],
                    help="izinli kırpım/görüntü klasörü (tekrarlanabilir)")
    ap.add_argument("--geometri", default=None,
                    help="geometri.json sözleşme dosyası (soru metni, şık ve tür kuralları için)")
    ap.add_argument("--host", default="127.0.0.1", help="yerel sunucu adresi (varsayılan: 127.0.0.1)")
    ap.add_argument("--port", type=int, default=8765, help="port (varsayılan: 8765)")
    args = ap.parse_args(argv)

    depo = IncelemeDeposu(
        args.cikti,
        goruntu_kokleri=args.kirpim_klasoru,
        geometri_yolu=args.geometri,
    )
    sunucu = sunucu_olustur(depo, host=args.host, port=args.port)
    print(f"Yerel inceleme arayüzü hazır: http://{args.host}:{sunucu.server_address[1]}/")
    print("Durdurmak için Ctrl+C basın.")
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        print("\nSunucu kapatıldı.")
    finally:
        sunucu.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
