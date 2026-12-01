"""Yerel insan incelemesi (HITL) arayüzü ve karar kayıt deposu (`#18`, `#17`, `#19`)."""

from .depo import IncelemeDeposu
from .sunucu import sunucu_olustur

__all__ = ["IncelemeDeposu", "sunucu_olustur"]
