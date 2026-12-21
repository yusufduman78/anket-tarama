"""#154 araştırması. Aynı nüshanın açık uçlu alanlarını iki sırada tekrar oku.

Yalnız yerel ölçüm için. Referanslar okumayı veya öneriyi etkilemez.
Ham metin, belirteç ve görüntü yazdırılmaz.
"""
from __future__ import annotations

import argparse
from functools import lru_cache
from itertools import combinations
import json
import math
from pathlib import Path
import re
import sys

import cv2
import numpy as np

from .acik_kiyas import alanlari_al, fark_konumlari, ortak_duzeltme, puanla
from .kirpici import on_isle_el_yazisi
from .motor import OllamaMotoru, VARSAYILAN_ACIK_MODEL, VLM_MAX_KENAR, _boyut_sinirla
from .okuyucu import karakter_hatalari, metin_normalize


def tereddutler(ham: str, kayitlar: list[dict]) -> set[int] | None:
    """Bir sözcüğün herhangi bir parçasında p < 0,70 ise işaretle."""
    veri = bytearray()
    dusuk = []
    for kayit in kayitlar:
        puan = kayit.get("logprob")
        if not isinstance(puan, (int, float)) or not math.isfinite(puan) or puan > 0:
            return None
        if not isinstance(kayit.get("bytes"), list):
            return None
        try:
            parca = bytes(kayit["bytes"])
        except (TypeError, ValueError):
            return None
        veri.extend(parca)
        dusuk.extend([puan < math.log(0.70)] * len(parca))
    if not ham or veri != ham.encode("utf-8"):
        return None
    # Türkçe harflerin baytları iki farklı belirtece bölünebilir.
    secim = set()
    for i, eslesme in enumerate(re.finditer(r"\S+", ham)):
        bas = len(ham[:eslesme.start()].encode("utf-8"))
        son = bas + len(eslesme.group().encode("utf-8"))
        if any(dusuk[bas:son]):
            secim.add(i)
    return secim


class OlcumMotoru(OllamaMotoru):
    """Sadece bu deneyde Ollama'nın ürettiği belirteç puanlarını iste."""

    def _istek_gonder(self, govde):
        veri = super()._istek_gonder({**govde, "logprobs": True, "top_logprobs": 5})
        self.ham = veri.get("response") or ""
        self.puanlar = veri.get("logprobs") or []
        return veri


def sayfa(goruntuler):
    """Hazırlanmış gri alanları soldan hizala. Sadece sağa beyaz pay ekle."""
    genislik = max(g.shape[1] for g in goruntuler)
    return np.vstack([
        cv2.copyMakeBorder(g, 0, 0, 0, genislik - g.shape[1], cv2.BORDER_CONSTANT, value=255)
        for g in goruntuler
    ])


def esle(temel: list[str], metin: str) -> list[str] | None:
    """Satır sırasını koruyan benzersiz ve ayırt edilebilir bir dağılım ara."""
    satir = [metin_normalize(s) for s in metin.splitlines() if s.strip()]
    n = len(temel)
    # Bu deney en çok beş kutu ve on çıktı satırıyla sınırlı.
    if not 2 <= n <= 5 or not n <= len(satir) <= 10 or not all(temel):
        return None

    @lru_cache(maxsize=None)
    def uzaklik(i, parca):
        return karakter_hatalari(parca, temel[i])[0]

    en_iyi = None
    en_az = math.inf
    for bolmeler in combinations(range(1, len(satir)), n - 1):
        sinir = (0, *bolmeler, len(satir))
        aday = [" ".join(satir[a:b]) for a, b in zip(sinir, sinir[1:])]
        maliyet = sum(uzaklik(i, s) for i, s in enumerate(aday))
        if maliyet < en_az:
            en_az, en_iyi = maliyet, aday
        elif maliyet == en_az:
            en_iyi = None
    if en_iyi is None:
        return None
    for i, s in enumerate(en_iyi):
        # Başka bir alan en az bunun kadar yakınsa form için öneri verme.
        if any(uzaklik(j, s) <= uzaklik(i, s) for j in range(n) if i != j):
            return None
    return en_iyi


def oner(temel, duz, ters):
    ilk = esle(temel, duz)
    son = esle(temel[::-1], ters)
    if ilk is None or son is None:
        return list(temel), False
    return [
        ortak_duzeltme(t, a, b, kelime=False)
        for t, a, b in zip(temel, ilk, son[::-1], strict=True)
    ], True


def olc(kumeler):
    motor = OlcumMotoru(VARSAYILAN_ACIK_MODEL, on_isle=False)
    temel, oneriler, ref = [], [], []
    gereken = vurgu = isabet = puansiz = 0
    sure = ek_sure = 0.0
    kabul = deneme = kesilen = ilk_okuma_kesildi = 0
    for dosya, klasor in kumeler:
        girdi = json.loads(Path(dosya).read_text(encoding="utf-8"))
        if not isinstance(girdi, list):
            girdi = [girdi]
        alanlari_al(girdi)
        if len(girdi) != 1:
            raise ValueError("Her dosyada tek bir küme ve motor olmalı.")
        for no, form in enumerate(girdi[0]["formlar"], 1):
            resimler, yanitlar = [], []
            ilk_okuma_tam = True
            for alan in form["alan_ciktilari"]:
                kod = alan["alan_kodu"]
                if not kod.startswith("ACIK_"):
                    continue
                hedef = metin_normalize(alan["beklenen"])
                # Önceki koşunun görüntü tabanlı boşluk filtresini koru.
                if alan["durum"] == "boş":
                    metin, secim = "", None
                else:
                    if not re.fullmatch(r"ACIK_[0-9]{2}", kod):
                        raise ValueError("Beklenmeyen alan kodu.")
                    yol = Path(klasor) / f"form-{no:02d}_{kod}.png"
                    gri = cv2.imdecode(np.frombuffer(yol.read_bytes(), np.uint8), cv2.IMREAD_GRAYSCALE)
                    if gri is None:
                        raise ValueError("Görüntü açılamadı.")
                    g = on_isle_el_yazisi(gri, ust_bilgi=False, max_kenar=VLM_MAX_KENAR)
                    g = _boyut_sinirla(g, VLM_MAX_KENAR)
                    sonuc = motor.oku_kirpim(g, kod, "acik_uclu")
                    sure += sonuc.sure_sn
                    if sonuc.gerekce == "yanit_kesildi":
                        ilk_okuma_kesildi += 1
                        ilk_okuma_tam = False
                    elif sonuc.gerekce:
                        raise RuntimeError(sonuc.gerekce)
                    metin = metin_normalize(sonuc.metin)
                    secim = None
                    if not sonuc.gerekce and metin == metin_normalize(motor.ham):
                        secim = tereddutler(motor.ham, motor.puanlar)
                    resimler.append(g)
                if hedef:
                    hatalar = fark_konumlari(metin, hedef)
                    gereken += len(hatalar)
                    puansiz += secim is None
                    vurgu += len(secim or ())
                    isabet += sum(("kelime", i) in hatalar for i in secim or ())
                ref.append(hedef)
                temel.append(metin)
                oneriler.append(metin)
                if alan["durum"] != "boş":
                    yanitlar.append(len(temel) - 1)
            if not ilk_okuma_tam or not 2 <= len(resimler) <= 5:
                continue
            deneme += 1
            okumalar = []
            for sira in (resimler, resimler[::-1]):
                sonuc = motor.oku_kirpim(sayfa(sira), "ACIK_01", "acik_uclu")
                ek_sure += sonuc.sure_sn
                if sonuc.gerekce == "yanit_kesildi":
                    kesilen += 1
                    break
                if sonuc.gerekce:
                    raise RuntimeError(sonuc.gerekce)
                okumalar.append(sonuc.metin)
            if len(okumalar) != 2:
                continue
            yeni, uygun = oner([temel[i] for i in yanitlar], *okumalar)
            kabul += uygun
            for i, deger in zip(yanitlar, yeni, strict=True):
                oneriler[i] = deger
    return {
        "temel": puanla(temel, ref, temel),
        "oneri": puanla(oneriler, ref, temel),
        "form_deneme": deneme, "form_eslesen": kabul, "form_ek_okuma_kesildi": kesilen,
        "ilk_okuma_kesildi": ilk_okuma_kesildi,
        "dolu_puansiz": puansiz, "gereken": gereken, "vurgu": vurgu, "isabet": isabet,
        "temel_sn": round(sure, 3), "ek_sn": round(ek_sure, 3),
    }


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kume", nargs=2, action="append", required=True, metavar=("JSON", "KIRPIM"))
    print(json.dumps(olc(parser.parse_args().kume), indent=2))
