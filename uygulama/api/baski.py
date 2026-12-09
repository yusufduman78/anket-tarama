"""Numaralı nüsha baskıları ve SQLite baskı defteri (#105).

Her nüsha kodlu form (ör. `aday-v2`) basılırken her kâğıda benzersiz bir nüsha numarası verilir.
Aynı numara iki kâğıda basılırsa okuyucu o formları ayıramaz ve incelemeye gönderir; bu yüzden
hangi numaraların basıldığı yerel bir SQLite defterinde tutulur ve yeni baskı her zaman en son
basılan numaradan devam eder.

Numaralar şablondan bağımsız, **bütün baskılar için ortaktır**: farklı şablonlardan basılmış
kâğıtlar aynı tarama yığınına karışsa da iki kâğıt aynı numarayı taşımaz.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys
import threading

from prototip.sozlesme.nusha_kodu import MAX_NUSHA_NO, nusha_kodu_etiketi, nusha_kodu_sozlesmesini_dogrula

EN_FAZLA_ADET = 2000  # tek baskıda en çok nüsha (2 sayfalık formda 4000 sayfa)

_SEMA = """
CREATE TABLE IF NOT EXISTS baskilar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sablon_id TEXT NOT NULL,
    sablon_surumu TEXT NOT NULL,
    ilk_no INTEGER NOT NULL,
    son_no INTEGER NOT NULL,
    adet INTEGER NOT NULL,
    sayfa_sayisi INTEGER NOT NULL,
    dosya TEXT NOT NULL,
    olusturma_utc TEXT NOT NULL,
    CHECK (ilk_no >= 1 AND son_no >= ilk_no AND adet = son_no - ilk_no + 1)
);
CREATE INDEX IF NOT EXISTS baskilar_son_no ON baskilar (son_no);
"""


class BaskiHatasi(ValueError):
    """Kullanıcıya gösterilecek baskı hatası (geçersiz adet, nüsha kodsuz şablon, numara taşması)."""


def _uretici():
    """`aday_form_uret` modülünü (docs altındaki üretici) içe aktar."""
    from .oturum import ADAY_FORM_KLASORU

    if str(ADAY_FORM_KLASORU) not in sys.path:
        sys.path.insert(0, str(ADAY_FORM_KLASORU))
    import aday_form_uret  # noqa: PLC0415

    return aday_form_uret


class BaskiDefteri:
    """Basılan nüsha numara aralıklarını SQLite'ta tutar ve numaralı baskı PDF'lerini üretir."""

    def __init__(self, kok: str | Path):
        self.kok = Path(kok)
        self.kok.mkdir(parents=True, exist_ok=True)
        self.db_yolu = self.kok / "baskilar.sqlite3"
        self.pdf_klasoru = self.kok / "baskilar"
        # Aynı süreçte iki baskı aynı numaraları almasın diye numara ayırma + üretim + kayıt tek kilit altında.
        self._kilit = threading.Lock()
        with self._baglan() as db:
            db.executescript(_SEMA)

    @contextmanager
    def _baglan(self):
        # Bağlantı her işlemde açılıp kapanır: Windows'ta açık kalan dosya tanıtıcısı klasör silmeyi engeller.
        db = sqlite3.connect(self.db_yolu, timeout=30, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            yield db
        finally:
            db.close()

    @staticmethod
    def _kayit(satir: sqlite3.Row) -> dict:
        k = dict(satir)
        k["ilk_etiket"] = nusha_kodu_etiketi(k["ilk_no"])
        k["son_etiket"] = nusha_kodu_etiketi(k["son_no"])
        return k

    def sonraki_no(self) -> int:
        with self._baglan() as db:
            son = db.execute("SELECT COALESCE(MAX(son_no), 0) FROM baskilar").fetchone()[0]
        return int(son) + 1

    def listele(self) -> list[dict]:
        with self._baglan() as db:
            satirlar = db.execute("SELECT * FROM baskilar ORDER BY id DESC").fetchall()
        return [self._kayit(s) for s in satirlar]

    def getir(self, baski_id: int) -> dict | None:
        with self._baglan() as db:
            satir = db.execute("SELECT * FROM baskilar WHERE id = ?", (baski_id,)).fetchone()
        return self._kayit(satir) if satir else None

    def pdf_yolu(self, kayit: dict) -> Path:
        return self.pdf_klasoru / kayit["dosya"]

    def bas(self, sablon_id: str, geometri_yolu: Path, bos_pdf: Path, adet: int, pdf_kilidi=None) -> dict:
        """`adet` nüshalık numaralı baskı PDF'ini üretir; numaraları deftere işler ve kaydı döndürür.

        PDF yazılmadan numaralar deftere işlenmez; deftere yazılamazsa üretilen PDF silinir. Böylece
        defterdeki her aralık gerçekten indirilebilen bir dosyaya karşılık gelir.
        """
        if isinstance(adet, bool) or not isinstance(adet, int) or not 1 <= adet <= EN_FAZLA_ADET:
            raise BaskiHatasi(f"Nüsha sayısı 1 ile {EN_FAZLA_ADET} arasında olmalı.")
        geometri = json.loads(Path(geometri_yolu).read_text(encoding="utf-8"))
        if not nusha_kodu_sozlesmesini_dogrula(geometri):
            raise BaskiHatasi(
                "Bu şablonda nüsha numarası yok; numaralı baskı yalnız nüsha kodlu şablonlarla (ör. aday-v2) yapılabilir."
            )
        uretici = _uretici()
        with self._kilit, self._baglan() as db:
            # Başka bir süreç (ikinci sunucu) aynı anda numara alamasın diye yazma kilidi.
            db.execute("BEGIN IMMEDIATE")
            try:
                ilk = int(db.execute("SELECT COALESCE(MAX(son_no), 0) FROM baskilar").fetchone()[0]) + 1
                son = ilk + adet - 1
                if son > MAX_NUSHA_NO:
                    raise BaskiHatasi(
                        f"Nüsha numaraları tükeniyor: en çok {MAX_NUSHA_NO - ilk + 1} nüsha daha basılabilir."
                    )
                zaman = datetime.now(timezone.utc)
                dosya = f"{geometri['sablon_surumu']}-{nusha_kodu_etiketi(ilk)}-{nusha_kodu_etiketi(son)}.pdf"
                hedef = self.pdf_klasoru / dosya
                kilit = pdf_kilidi if pdf_kilidi is not None else threading.Lock()
                with kilit:
                    uretici.numarali_nushalar_uret(Path(bos_pdf), geometri, list(range(ilk, son + 1)), hedef)
                try:
                    imlec = db.execute(
                        "INSERT INTO baskilar (sablon_id, sablon_surumu, ilk_no, son_no, adet, sayfa_sayisi, dosya,"
                        " olusturma_utc) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (sablon_id, geometri["sablon_surumu"], ilk, son, adet, adet * int(geometri["toplam_sayfa"]),
                         dosya, zaman.isoformat(timespec="seconds")),
                    )
                    db.execute("COMMIT")
                except BaseException:
                    hedef.unlink(missing_ok=True)
                    raise
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        return self.getir(int(imlec.lastrowid))
