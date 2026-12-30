import { cn } from "../../lib/utils";

interface Props {
  adaylar: string[];
  deger: string;
  devreDisi: boolean;
  onSec: (ad: string) => void;
}

export function BenzerAdlar({ adaylar, deger, devreDisi, onSec }: Props) {
  if (adaylar.length < 2) return null;
  return (
    <div role="group" aria-label="Benzer adlar" className="space-y-1.5">
      <p className="text-sm text-muted-foreground">Listede benzer adlar var. Kâğıtta yazanı seçin:</p>
      <div className="flex flex-col gap-1.5">
        {adaylar.map((ad) => {
          const secili = deger.trim() === ad;
          return (
            <button key={ad} type="button" aria-pressed={secili} disabled={devreDisi}
              onClick={() => onSec(ad)}
              className={cn(
                "min-h-10 rounded-lg border px-3 py-1.5 text-left text-sm transition-colors outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 disabled:opacity-50",
                secili ? "border-vurgu bg-vurgu-zemin font-medium" : "border-border hover:border-primary/50 hover:bg-muted",
              )}
            >
              {ad}
            </button>
          );
        })}
      </div>
    </div>
  );
}
