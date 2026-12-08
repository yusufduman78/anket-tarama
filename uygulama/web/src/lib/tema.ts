import { useCallback, useEffect, useState } from "react";

export type Tema = "acik" | "koyu" | "sistem";

const ANAHTAR = "anket-tarama.tema";

function kayitliTema(): Tema {
  try {
    const deger = window.localStorage.getItem(ANAHTAR);
    if (deger === "acik" || deger === "koyu" || deger === "sistem") return deger;
  } catch {
    // localStorage kapalıysa açık temaya düşülür.
  }
  // Ekranlar ortak bileşenlere geçene kadar varsayılan açık tema (#103).
  return "acik";
}

function sistemKoyuMu(): boolean {
  return window.matchMedia("(prefers-color-scheme: dark)").matches;
}

/** `<html>` öğesine `dark` sınıfını ekler ya da kaldırır. */
export function temayiUygula(tema: Tema) {
  const koyu = tema === "koyu" || (tema === "sistem" && sistemKoyuMu());
  document.documentElement.classList.toggle("dark", koyu);
  document.documentElement.style.colorScheme = koyu ? "dark" : "light";
}

/**
 * Tema seçimini localStorage'da tutar; "sistem" seçiliyken işletim sisteminin
 * açık/koyu ayarındaki değişikliği izler.
 */
export function useTema() {
  const [tema, setTemaDurumu] = useState<Tema>(kayitliTema);

  useEffect(() => {
    temayiUygula(tema);
    if (tema !== "sistem") return;
    const sorgu = window.matchMedia("(prefers-color-scheme: dark)");
    const dinle = () => temayiUygula("sistem");
    sorgu.addEventListener("change", dinle);
    return () => sorgu.removeEventListener("change", dinle);
  }, [tema]);

  const setTema = useCallback((yeni: Tema) => {
    try {
      window.localStorage.setItem(ANAHTAR, yeni);
    } catch {
      // Kaydedilemese de oturum boyunca geçerli olur.
    }
    setTemaDurumu(yeni);
  }, []);

  const koyu = tema === "koyu" || (tema === "sistem" && sistemKoyuMu());
  return { tema, setTema, koyu } as const;
}
