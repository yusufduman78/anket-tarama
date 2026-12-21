import { CircleAlert, Download, LoaderCircle, RotateCw } from "lucide-react";
import { useEffect, useState } from "react";
import { type ElYazisiHazirlik as Hazirlik, elYazisiDurumuGetir, elYazisiHazirla, hazirlikSuruyor } from "../api";
import { cn } from "../lib/utils";
import { Button } from "./ui/button";

const GB = 1e9;

function boyut(bayt: number): string {
  return bayt >= GB ? `${(bayt / GB).toFixed(1)} GB` : `${Math.round(bayt / 1e6)} MB`;
}

function modelAdi(model: string | null): string {
  if (!model) return "el yazısı modeli";
  if (model.toLowerCase().includes("mogan")) return "uzun yazı modeli (MoganOCR)";
  return `kısa alan modeli (${model})`;
}

function baslik(h: Hazirlik): string {
  switch (h.asama) {
    case "ollama_kuruluyor":
      return "El yazısı okuyucu (Ollama) kuruluyor";
    case "ollama_baslatiliyor":
      return "El yazısı okuyucu açılıyor";
    case "indiriliyor":
      return `İndiriliyor${h.model_sayisi > 1 ? ` (${h.sira}/${h.model_sayisi})` : ""}: ${modelAdi(h.model)}`;
    case "ollama_yok":
      return "El yazısı okuyucu (Ollama) kurulamadı";
    case "hata":
      return "El yazısı hazırlığı yarım kaldı";
    default:
      return "El yazısı okuyucu hazırlanıyor";
  }
}

/**
 * İlk açılışta Ollama kurulumu ve model indirmesi sürerken bütün ekranların üstünde durur (#163).
 * Bitince kendiliğinden kaybolur; bu sırada okuma yapılabilir ama el yazısı incelemeye düşer.
 */
export function ElYazisiHazirlik() {
  const [hazirlik, setHazirlik] = useState<Hazirlik | null>(null);
  const [yeniden, setYeniden] = useState(0);

  useEffect(() => {
    let aktif = true;
    let zamanlayici: number | undefined;
    const sor = () =>
      elYazisiDurumuGetir()
        .then((d) => {
          if (!aktif) return;
          setHazirlik(d.hazirlik ?? null);
          if (hazirlikSuruyor(d.hazirlik)) zamanlayici = window.setTimeout(sor, 1500);
        })
        .catch(() => {
          if (aktif) zamanlayici = window.setTimeout(sor, 5000);
        });
    sor();
    return () => {
      aktif = false;
      window.clearTimeout(zamanlayici);
    };
  }, [yeniden]);

  if (!hazirlik || hazirlik.asama === "hazir") return null;

  const suruyor = hazirlikSuruyor(hazirlik);
  const oran = hazirlik.toplam > 0 ? Math.min(100, Math.round((100 * hazirlik.inen) / hazirlik.toplam)) : null;
  const tekrarDene = () => {
    elYazisiHazirla()
      .then((y) => setHazirlik(y.hazirlik))
      .catch(() => undefined)
      .finally(() => setYeniden((n) => n + 1));
  };

  return (
    <section
      role="status"
      aria-live="polite"
      className={cn("border-b", suruyor ? "border-vurgu/30 bg-vurgu/5" : "border-uyari/30 bg-uyari/5")}
    >
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 sm:px-6">
        {suruyor ? (
          hazirlik.asama === "indiriliyor" || hazirlik.asama === "ollama_kuruluyor" ? (
            <Download className="size-4 shrink-0 text-vurgu" aria-hidden="true" />
          ) : (
            <LoaderCircle className="size-4 shrink-0 animate-spin text-vurgu" aria-hidden="true" />
          )
        ) : (
          <CircleAlert className="size-4 shrink-0 text-uyari" aria-hidden="true" />
        )}
        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-wrap items-baseline justify-between gap-x-3 text-sm">
            <span className="font-medium">{baslik(hazirlik)}</span>
            {suruyor && hazirlik.toplam > 0 && (
              <span className="text-xs tabular-nums text-muted-foreground">
                {boyut(hazirlik.inen)} / {boyut(hazirlik.toplam)} · %{oran}
              </span>
            )}
          </div>
          {suruyor && (
            <div
              role="progressbar"
              aria-label={baslik(hazirlik)}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={oran ?? undefined}
              className="relative h-1.5 overflow-hidden rounded-full bg-muted"
            >
              {oran === null ? (
                <div className="absolute inset-y-0 w-1/3 animate-[ilerleme-kayan_1.4s_ease-in-out_infinite] rounded-full bg-vurgu/80" />
              ) : (
                <div className="h-full rounded-full bg-vurgu transition-[width] duration-500" style={{ width: `${oran}%` }} />
              )}
            </div>
          )}
          <p className="text-xs text-muted-foreground">
            {suruyor
              ? "Yalnız ilk açılışta, bir kez iner. Uygulamayı kapatmayın. Bu sırada tarama yapabilirsiniz; el yazılı alanlar incelemede size sorulur."
              : hazirlik.asama === "ollama_yok"
                ? "Ollama'yı https://ollama.com/download adresinden kurup uygulamayı yeniden açın. O zamana kadar el yazılı alanları incelemede siz girersiniz."
                : `${hazirlik.mesaj ? `${hazirlik.mesaj}. ` : ""}İnternet bağlantısını ve boş disk alanını (en az 10 GB) kontrol edip tekrar deneyin.`}
          </p>
        </div>
        {hazirlik.asama === "hata" && (
          <Button size="sm" variant="outline" onClick={tekrarDene}>
            <RotateCw aria-hidden="true" />
            Tekrar dene
          </Button>
        )}
      </div>
    </section>
  );
}
