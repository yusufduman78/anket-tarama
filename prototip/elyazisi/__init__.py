"""El yazısı (üst kısa alanlar + açık uçlu yanıtlar) okuyucu paketi."""

from .kirpici import AlanKirpimi, kirp, kirp_hizali, kirp_sozlesme, on_isle_el_yazisi
from .motor import (
    HibritMetinMotoru,
    MetinMotoru,
    MotorSonucu,
    OllamaMotoru,
    SadeceKirpmaMotoru,
    TesseractMotoru,
    vlm_metin_temizle,
)
from .okuyucu import (
    cer,
    metin_normalize,
    oku,
    oku_sozlesme,
    sozluk_eslestir,
    turkce_kucult,
    wer,
)

__all__ = [
    "AlanKirpimi",
    "HibritMetinMotoru",
    "MetinMotoru",
    "MotorSonucu",
    "OllamaMotoru",
    "SadeceKirpmaMotoru",
    "TesseractMotoru",
    "cer",
    "kirp",
    "kirp_hizali",
    "kirp_sozlesme",
    "metin_normalize",
    "oku",
    "oku_sozlesme",
    "on_isle_el_yazisi",
    "sozluk_eslestir",
    "turkce_kucult",
    "vlm_metin_temizle",
    "wer",
]
