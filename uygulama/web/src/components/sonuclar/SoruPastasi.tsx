import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "../ui/dialog";
import { yaziRengi, yuzde } from "./renkler";

export interface SoruDagilimi {
  baslik: string;
  secenekler: { kod: string; etiket: string }[];
  sayim: number[];
  renkler: string[];
  /** "1 form incelemede · 2 form boş" gibi; yoksa boş. */
  yanitsiz: string;
}

const YARICAP = 100;

function nokta(oran: number, r: number): [number, number] {
  const aci = oran * 2 * Math.PI - Math.PI / 2;
  return [r * Math.cos(aci), r * Math.sin(aci)];
}

function dilimYolu(bas: number, son: number): string {
  const [x0, y0] = nokta(bas, YARICAP);
  const [x1, y1] = nokta(son, YARICAP);
  return `M0 0L${x0} ${y0}A${YARICAP} ${YARICAP} 0 ${son - bas > 0.5 ? 1 : 0} 1 ${x1} ${y1}Z`;
}

/** Tek sorunun yanıt dağılımı (#103): soruya tıklanınca açılır. Sayılar yandaki listede de yazar. */
export function SoruPastasi({ dagilim, onKapat, onOdak }: { dagilim: SoruDagilimi | null; onKapat: () => void; onOdak: () => void }) {
  return (
    <Dialog open={dagilim !== null} onOpenChange={(acik) => !acik && onKapat()}>
      <DialogContent
        className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-xl"
        onCloseAutoFocus={(e) => {
          // Pencere bir tetikleyiciyle açılmadığı için odağı tıklanan soruya biz geri veriyoruz.
          e.preventDefault();
          onOdak();
        }}
      >
        {dagilim && <Icerik dagilim={dagilim} />}
      </DialogContent>
    </Dialog>
  );
}

function Icerik({ dagilim: { baslik, secenekler, sayim, renkler, yanitsiz } }: { dagilim: SoruDagilimi }) {
  const n = sayim.reduce((a, b) => a + b, 0);
  let toplam = 0;
  const dilimler = secenekler.map((o, i) => {
    const bas = n ? toplam / n : 0;
    toplam += sayim[i];
    return { o, i, pay: n ? sayim[i] / n : 0, bas, son: n ? toplam / n : 0 };
  });
  return (
    <>
      <DialogHeader className="pr-6">
        <DialogTitle className="leading-snug">{baslik}</DialogTitle>
        <DialogDescription>{[n ? `${n} kişi yanıtladı` : "Kesinleşmiş yanıt yok", yanitsiz].filter(Boolean).join(" · ")}</DialogDescription>
      </DialogHeader>
      <div className="grid items-center gap-6 sm:grid-cols-[13rem_1fr]">
        <svg viewBox="-102 -102 204 204" className="mx-auto w-full max-w-52" aria-hidden="true">
          {n === 0 && <circle r={YARICAP} className="fill-muted" />}
          {dilimler
            .filter((d) => d.pay > 0)
            .map(({ o, i, pay, bas, son }) => {
              const [x, y] = pay === 1 ? [0, 0] : nokta((bas + son) / 2, YARICAP * 0.64);
              return (
                <g key={o.kod}>
                  <title>{`${o.etiket}: ${sayim[i]} kişi (${yuzde(pay)})`}</title>
                  {pay === 1 ? (
                    <circle r={YARICAP} fill={renkler[i]} />
                  ) : (
                    <path d={dilimYolu(bas, son)} fill={renkler[i]} className="stroke-background" strokeWidth={2} strokeLinejoin="round" />
                  )}
                  {pay >= 0.08 && (
                    <text x={x} y={y} textAnchor="middle" dominantBaseline="central" fontSize={14} fontWeight={600} fill={yaziRengi(renkler[i])}>
                      {yuzde(pay)}
                    </text>
                  )}
                </g>
              );
            })}
        </svg>
        <ul className="space-y-2 text-sm">
          {dilimler.map(({ o, i, pay }) => (
            <li key={o.kod} className="grid grid-cols-[auto_1fr_auto_2.75rem] items-baseline gap-2">
              <span className="size-2.5 rounded-[3px]" style={{ background: renkler[i] }} aria-hidden="true" />
              <span>{o.etiket}</span>
              <span className="tabular-nums">{sayim[i]} kişi</span>
              <span className="text-right tabular-nums text-muted-foreground">{n > 0 && yuzde(pay)}</span>
            </li>
          ))}
        </ul>
      </div>
    </>
  );
}
