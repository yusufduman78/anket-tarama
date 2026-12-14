import { Minus, Plus } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { Konum, OnizlemeSayfasi } from "../../api";
import { gerekceMetni } from "../../gerekceler";
import { cn } from "../../lib/utils";
import { Button } from "../ui/button";

export interface SayfaIsareti {
  anahtar: string;
  konum: Konum;
  bekliyor: boolean;
  etiket: string;
}

interface Props {
  sayfalar: OnizlemeSayfasi[];
  sayfaIdx: number;
  onSayfa: (idx: number) => void;
  /** Bu sayfadaki alanlar; bekleyenler fosforlu kalemle boyanır. */
  isaretler: SayfaIsareti[];
  seciliAnahtar: string | null;
  onSec: (anahtar: string) => void;
  ust?: string;
}

const OLCEKLER = [1, 1.25, 1.5, 2, 2.5];

/** Taranmış sayfanın tamamı; bakılacak alanlar sayfa üzerinde vurgulu (#103 kural 6). */
export function SayfaGorunumu({ sayfalar, sayfaIdx, onSayfa, isaretler, seciliAnahtar, onSec, ust }: Props) {
  const [olcekIdx, setOlcekIdx] = useState(0);
  const kap = useRef<HTMLDivElement>(null);
  const sayfa = sayfalar[sayfaIdx];

  // Seçili alan görünmüyorsa ortalanır; sayfa ya da ölçek değişince de.
  useEffect(() => {
    if (!seciliAnahtar) return;
    const hedef = kap.current?.querySelector<SVGGraphicsElement>(`[data-anahtar="${CSS.escape(seciliAnahtar)}"]`);
    hedef?.scrollIntoView({ block: "center", inline: "nearest", behavior: "smooth" });
  }, [seciliAnahtar, sayfaIdx, olcekIdx]);

  if (!sayfa) return null;
  const { genislik: w, yukseklik: h } = sayfa;
  const olcek = OLCEKLER[olcekIdx];

  return (
    <div className="flex h-full min-h-0 flex-col bg-muted">
      <div className="flex flex-wrap items-center gap-2 border-b border-border bg-card px-4 py-2 text-sm">
        {sayfalar.length > 1 ? (
          <div className="flex gap-1" role="group" aria-label="Sayfalar">
            {sayfalar.map((s, i) => (
              <button
                key={s.sira}
                type="button"
                aria-pressed={i === sayfaIdx}
                onClick={() => onSayfa(i)}
                className={cn(
                  "rounded-md px-2.5 py-1 text-xs font-medium",
                  i === sayfaIdx ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:bg-muted",
                  !s.hizalandi && "text-destructive",
                )}
              >
                {s.hizalandi ? `Sayfa ${s.sayfa_no}` : `${s.sira}. tarama`}
              </button>
            ))}
          </div>
        ) : (
          <span className="font-medium">Sayfa {sayfa.sayfa_no ?? sayfa.sira}</span>
        )}
        {ust && <span className="truncate text-xs text-muted-foreground">{ust}</span>}
        {sayfa.ters_cevrildi && <span className="text-xs text-muted-foreground">· ters taranmış, çevrildi</span>}
        <div className="ml-auto flex items-center gap-1">
          <Button variant="ghost" size="icon" className="size-7" disabled={olcekIdx === 0} onClick={() => setOlcekIdx((i) => i - 1)} aria-label="Uzaklaştır">
            <Minus aria-hidden="true" />
          </Button>
          <span className="w-10 text-center text-xs tabular-nums text-muted-foreground">%{Math.round(olcek * 100)}</span>
          <Button variant="ghost" size="icon" className="size-7" disabled={olcekIdx === OLCEKLER.length - 1} onClick={() => setOlcekIdx((i) => i + 1)} aria-label="Yakınlaştır">
            <Plus aria-hidden="true" />
          </Button>
        </div>
      </div>
      {!sayfa.hizalandi && (
        <p role="alert" className="bg-destructive/10 px-4 py-2 text-sm text-destructive">
          Bu sayfa okunamadı. {gerekceMetni(sayfa.gerekce) ?? ""}
        </p>
      )}
      <div ref={kap} className="min-h-0 flex-1 overflow-auto p-4">
        <div className="relative mx-auto bg-white shadow-md" style={{ width: `${olcek * 100}%`, maxWidth: olcek === 1 ? 900 : undefined }}>
          <img src={sayfa.goruntu_url} width={w} height={h} alt={`Taranmış sayfa ${sayfa.sayfa_no ?? sayfa.sira}`} className="block h-auto w-full" draggable={false} />
          <svg viewBox={`0 0 ${w} ${h}`} className="absolute inset-0 h-full w-full" role="group" aria-label="Sayfadaki alanlar">
            {isaretler.map((a) => {
              const secili = a.anahtar === seciliAnahtar;
              const pad = 6;
              return (
                <g
                  key={a.anahtar}
                  data-anahtar={a.anahtar}
                  role="button"
                  tabIndex={0}
                  aria-label={`${a.etiket}${a.bekliyor ? ", bakılacak" : ""}`}
                  aria-pressed={secili}
                  onClick={() => onSec(a.anahtar)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      e.stopPropagation();
                      onSec(a.anahtar);
                    }
                  }}
                  className="sayfa-alani cursor-pointer"
                >
                  <rect
                    x={a.konum.x * w - pad}
                    y={a.konum.y * h - pad}
                    width={a.konum.w * w + 2 * pad}
                    height={a.konum.h * h + 2 * pad}
                    rx={6}
                    className={cn(
                      a.bekliyor ? "fill-vurgu/25" : "fill-transparent",
                      secili ? "stroke-primary" : a.bekliyor ? "stroke-transparent" : "stroke-transparent hover:stroke-primary/40",
                    )}
                    strokeWidth={secili ? 5 : 3}
                  />
                </g>
              );
            })}
          </svg>
        </div>
      </div>
    </div>
  );
}
