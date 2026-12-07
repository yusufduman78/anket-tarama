"""El yazısı (üst kısa alanlar + açık uçlu yanıtlar) okuyucu paketi."""

from .kirpici import AlanKirpimi, kirp, kirp_hizali, kirp_sozlesme, on_isle_el_yazisi
from .motor import (
    VARSAYILAN_ACIK_MODEL,
    VARSAYILAN_KISA_MODEL,
    HibritMetinMotoru,
    MetinMotoru,
    MotorSonucu,
    OllamaMotoru,
    SadeceKirpmaMotoru,
    TesseractMotoru,
    motor_olustur,
    ollama_modellerini_listele,
    toplu_kirpim_oku,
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
    "VARSAYILAN_ACIK_MODEL",
    "VARSAYILAN_KISA_MODEL",
    "cer",
    "kirp",
    "kirp_hizali",
    "kirp_sozlesme",
    "metin_normalize",
    "motor_olustur",
    "oku",
    "oku_sozlesme",
    "ollama_modellerini_listele",
    "on_isle_el_yazisi",
    "sozluk_eslestir",
    "toplu_kirpim_oku",
    "turkce_kucult",
    "vlm_metin_temizle",
    "wer",
]
