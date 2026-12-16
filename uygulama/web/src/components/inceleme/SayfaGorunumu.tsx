import { Eye, EyeOff, Minus, Plus } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { Konum, OnizlemeSayfasi } from "../../api";
import { gerekceMetni } from "../../gerekceler";
import { cn } from "../../lib/utils";
import { Button } from "../ui/button";

export interface SayfaIsareti {
  anahtar: string;
  /** `sayfalar` içindeki sıra. */
  sayfaIdx: number;
  konum: Konum;
  bekliyor: boolean;
  etiket: string;
}

/** Kabul edilmiş bir alanda seçili kutu: operatör kâğıtla karşılaştırsın diye sayfada çerçevelenir. */
export interface OkunanIsaret {
  anahtar: string;
  sayfaIdx: number;
  konum: Konum;
  /** Değeri operatör verdiyse true; sistemin kendi okuması false. */
  insan: boolean;
  /** Hiçbir kutu seçilmeden kabul edildiyse durumu (ör. "Boş", "Okunaksız"): bütün satır gri bantlanır. */
  bosEtiketi?: string;
}

const OKUNAN_ANAHTARI = "incele.okunanlariGoster";

function okunanTercihi(): boolean {
  try {
    return window.localStorage.getItem(OKUNAN_ANAHTARI) !== "0";
  } catch {
    return true;
  }
}

interface Props {
  sayfalar: OnizlemeSayfasi[];
  /** Gösterilen formun kimliği. Yalnız bu değişince görünüm başa döner; kayıttan sonra yenilenen sayfalar konumu bozmaz. */
  formAnahtari: string;
  /** Bütün sayfalardaki alanlar; bekleyenler fosforlu kalemle boyanır. */
  isaretler: SayfaIsareti[];
  /** Kabul edilmiş işaretli alanlarda seçilen kutular. */
  okunanlar?: OkunanIsaret[];
  seciliAnahtar: string | null;
  onSec: (anahtar: string) => void;
  ust?: string;
}

const OLCEKLER = [1, 1.25, 1.5, 2, 2.5];

/**
 * Taranmış formun sayfaları alt alta, kâğıttaki gibi (#103 kural 6). Bakılacak alanlar sayfa üzerinde
 * vurgulu; seçili alan görünür alana kaydırılır.
 */
export function SayfaGorunumu({ sayfalar, formAnahtari, isaretler, okunanlar = [], seciliAnahtar, onSec, ust }: Props) {
  const [olcekIdx, setOlcekIdx] = useState(0);
  const [okunanGoster, setOkunanGoster] = useState(okunanTercihi);
  const okunanDegistir = () =>
    setOkunanGoster((g) => {
      try {
        window.localStorage.setItem(OKUNAN_ANAHTARI, g ? "0" : "1");
      } catch {
        /* özel gezinme: tercih yalnız bu oturumda kalır */
      }
      return !g;
    });
  const kap = useRef<HTMLDivElement>(null);
  const olcek = OLCEKLER[olcekIdx];

  // Başka forma geçince en üstten başlanır.
  useEffect(() => {
    kap.current?.scrollTo({ top: 0 });
  }, [formAnahtari]);

  // Seçili alan ortalanır; ölçek değişince de.
  useEffect(() => {
    if (!seciliAnahtar) return;
    const hedef = kap.current?.querySelector<SVGGraphicsElement>(`[data-anahtar="${CSS.escape(seciliAnahtar)}"]`);
    hedef?.scrollIntoView({ block: "center", inline: "nearest", behavior: "smooth" });
  }, [seciliAnahtar, olcekIdx, formAnahtari]);

  const sayfayaGit = (i: number) =>
    kap.current?.querySelector(`[data-sayfa="${i}"]`)?.scrollIntoView({ block: "start", behavior: "smooth" });

  return (
    <div className="flex h-full min-h-0 flex-col bg-muted">
      <div className="flex flex-wrap items-center gap-2 border-b border-border bg-card px-4 py-2 text-sm">
        {sayfalar.length > 1 ? (
          <div className="flex items-center gap-1" role="group" aria-label="Sayfaya git">
            {sayfalar.map((s, i) => (
              <button
                key={s.sira}
                type="button"
                onClick={() => sayfayaGit(i)}
                className={cn(
                  "rounded-md px-2.5 py-1 text-xs font-medium text-muted-foreground hover:bg-muted hover:text-foreground",
                  !s.hizalandi && "text-destructive",
                )}
              >
                {s.hizalandi ? `Sayfa ${s.sayfa_no}` : `${s.sira}. tarama`}
              </button>
            ))}
          </div>
        ) : (
          <span className="font-medium">Sayfa {sayfalar[0]?.sayfa_no ?? sayfalar[0]?.sira}</span>
        )}
        {ust && <span className="truncate text-xs text-muted-foreground">{ust}</span>}
        <div className="ml-auto flex items-center gap-1">
          {okunanlar.length > 0 && (
            <>
              {okunanGoster && (
                <span className="mr-1 hidden items-center gap-3 text-xs text-muted-foreground md:flex" aria-hidden="true">
                  <span className="flex items-center gap-1.5">
                    <span className="inline-block size-3 rounded-[3px] border-2 border-basari" />
                    Sistem okudu
                  </span>
                  <span className="flex items-center gap-1.5">
                    <span className="inline-block size-3 rounded-[3px] border-2 border-dashed border-primary" />
                    Operatör seçti
                  </span>
                  <span className="flex items-center gap-1.5">
                    <span className="inline-block h-3 w-5 rounded-[3px] border-2 border-muted-foreground/70 bg-muted-foreground/10" />
                    Boş okundu
                  </span>
                </span>
              )}
              <Button
                variant="ghost"
                size="sm"
                className="h-7"
                aria-pressed={okunanGoster}
                onClick={okunanDegistir}
                title="Kabul edilen işaretleri kâğıt üzerinde çerçevele"
              >
                {okunanGoster ? <Eye aria-hidden="true" /> : <EyeOff aria-hidden="true" />}
                Okunanlar
              </Button>
              <span className="mx-1 h-4 w-px bg-border" aria-hidden="true" />
            </>
          )}
          <Button variant="ghost" size="icon" className="size-7" disabled={olcekIdx === 0} onClick={() => setOlcekIdx((i) => i - 1)} aria-label="Uzaklaştır">
            <Minus aria-hidden="true" />
          </Button>
          <span className="w-10 text-center text-xs tabular-nums text-muted-foreground">%{Math.round(olcek * 100)}</span>
          <Button variant="ghost" size="icon" className="size-7" disabled={olcekIdx === OLCEKLER.length - 1} onClick={() => setOlcekIdx((i) => i + 1)} aria-label="Yakınlaştır">
            <Plus aria-hidden="true" />
          </Button>
        </div>
      </div>
      <div ref={kap} className="min-h-0 flex-1 space-y-6 overflow-auto p-4">
        {sayfalar.map((sayfa, i) => (
          <Sayfa
            key={sayfa.sira}
            sayfa={sayfa}
            idx={i}
            cokSayfa={sayfalar.length > 1}
            olcek={olcek}
            isaretler={isaretler.filter((a) => a.sayfaIdx === i)}
            okunanlar={okunanGoster ? okunanlar.filter((o) => o.sayfaIdx === i) : []}
            seciliAnahtar={seciliAnahtar}
            onSec={onSec}
          />
        ))}
      </div>
    </div>
  );
}

function Sayfa({
  sayfa,
  idx,
  cokSayfa,
  olcek,
  isaretler,
  okunanlar,
  seciliAnahtar,
  onSec,
}: {
  sayfa: OnizlemeSayfasi;
  idx: number;
  cokSayfa: boolean;
  olcek: number;
  isaretler: SayfaIsareti[];
  okunanlar: OkunanIsaret[];
  seciliAnahtar: string | null;
  onSec: (anahtar: string) => void;
}) {
  const { genislik: w, yukseklik: h } = sayfa;
  const ad = sayfa.hizalandi ? `Sayfa ${sayfa.sayfa_no}` : `${sayfa.sira}. tarama`;
  return (
    <section
      data-sayfa={idx}
      aria-label={ad}
      className="mx-auto scroll-mt-2"
      style={{ width: `${olcek * 100}%`, maxWidth: olcek === 1 ? 900 : undefined }}
    >
      {(cokSayfa || sayfa.ters_cevrildi) && (
        <p className="mb-1.5 text-xs font-medium text-muted-foreground">
          {ad}
          {sayfa.ters_cevrildi && " · ters taranmış, çevrildi"}
        </p>
      )}
      {!sayfa.hizalandi && (
        <p role="alert" className="mb-2 rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
          Bu sayfa okunamadı. {gerekceMetni(sayfa.gerekce) ?? ""}
        </p>
      )}
      <div className="relative bg-white shadow-md">
        <img src={sayfa.goruntu_url} width={w} height={h} alt={`Taranmış ${ad.toLocaleLowerCase("tr")}`} loading="lazy" className="block h-auto w-full" draggable={false} />
        <svg viewBox={`0 0 ${w} ${h}`} className="absolute inset-0 h-full w-full" role="group" aria-label={`${ad} üzerindeki alanlar`}>
          {okunanlar.length > 0 && (
            <g aria-hidden="true" className="pointer-events-none">
              {okunanlar.map((o, j) => {
                const pad = 5;
                if (o.bosEtiketi) {
                  // Satırın tamamı gri bantlanır. Yazı eklenmez: tablo çoğu şablonda sayfa kenarına kadar uzanıyor.
                  return (
                    <rect
                      key={`${o.anahtar}:${j}`}
                      data-okunan={o.insan ? "insan-bos" : "sistem-bos"}
                      x={o.konum.x * w}
                      y={o.konum.y * h}
                      width={o.konum.w * w}
                      height={o.konum.h * h}
                      rx={6}
                      className={cn(o.insan ? "fill-primary/10 stroke-primary" : "fill-muted-foreground/15 stroke-muted-foreground")}
                      strokeWidth={3}
                      strokeDasharray={o.insan ? "10 7" : undefined}
                      strokeOpacity={0.8}
                    />
                  );
                }
                return (
                  <rect
                    key={`${o.anahtar}:${j}`}
                    data-okunan={o.insan ? "insan" : "sistem"}
                    x={o.konum.x * w - pad}
                    y={o.konum.y * h - pad}
                    width={o.konum.w * w + 2 * pad}
                    height={o.konum.h * h + 2 * pad}
                    rx={5}
                    className={cn("fill-transparent", o.insan ? "stroke-primary" : "stroke-basari")}
                    strokeWidth={4}
                    strokeDasharray={o.insan ? "10 7" : undefined}
                    strokeOpacity={0.85}
                  />
                );
              })}
            </g>
          )}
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
    </section>
  );
}
