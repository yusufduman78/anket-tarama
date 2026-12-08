import { FileSearch, Maximize, ZoomIn, ZoomOut } from "lucide-react";
import { TransformComponent, TransformWrapper } from "react-zoom-pan-pinch";
import type { KuyrukKarti, OnizlemeAlani, OnizlemeKutusu, OnizlemeSayfasi } from "../../api";
import { cn } from "../../lib/utils";
import { Button } from "../ui/button";

interface Props {
  kart: KuyrukKarti;
  /** Okuma Önizleme verisinden alanın bulunduğu sayfa; eski oturumlarda olmayabilir. */
  sayfa: OnizlemeSayfasi | null;
  alan: OnizlemeAlani | null;
  onSayfalaraBak: () => void;
}

/** Kırpım, seçenek kutularının yakın planı ve alanın form sayfasındaki yeri. */
export function KirpimGorunumu({ kart, sayfa, alan, onSayfalaraBak }: Props) {
  const kutular = alan?.kutular ?? [];
  return (
    <div className="space-y-4">
      <div className="overflow-hidden rounded-xl border border-border bg-card shadow-xs">
        {kart.kirpim_url ? (
          <TransformWrapper
            key={kart.kirpim_url}
            minScale={1}
            maxScale={8}
            doubleClick={{ mode: "toggle", step: 1.5 }}
            wheel={{ activationKeys: ["Control"] }}
          >
            {({ zoomIn, zoomOut, resetTransform }) => (
              <>
                <div className="flex items-center gap-1 border-b border-border px-3 py-1.5">
                  <Button variant="ghost" size="icon" className="size-7" onClick={() => zoomIn()} aria-label="Yakınlaştır">
                    <ZoomIn aria-hidden="true" />
                  </Button>
                  <Button variant="ghost" size="icon" className="size-7" onClick={() => zoomOut()} aria-label="Uzaklaştır">
                    <ZoomOut aria-hidden="true" />
                  </Button>
                  <Button variant="ghost" size="icon" className="size-7" onClick={() => resetTransform()} aria-label="Sığdır">
                    <Maximize aria-hidden="true" />
                  </Button>
                  <span className="ml-2 text-xs text-muted-foreground">Çift tık veya Ctrl + tekerlek yakınlaştırır.</span>
                </div>
                <TransformComponent wrapperStyle={{ width: "100%" }} contentStyle={{ width: "100%" }}>
                  <div className="flex min-h-32 w-full items-center justify-center bg-muted p-2">
                    <img
                      src={kart.kirpim_url ?? undefined}
                      alt={`${kart.alan_kodu} kırpım görüntüsü`}
                      className="block h-auto max-h-[26rem] w-full object-contain"
                      draggable={false}
                    />
                  </div>
                </TransformComponent>
              </>
            )}
          </TransformWrapper>
        ) : (
          <div className="p-8 text-center text-sm text-muted-foreground">
            Bu alan için kırpım görüntüsü yok.
          </div>
        )}
      </div>

      {sayfa && kutular.length > 0 && (
        <div className="rounded-xl border border-border bg-card p-3 shadow-xs">
          <p className="mb-2 text-xs font-medium text-muted-foreground">
            Kutular yakın plan · doluluk okuyucunun ölçtüğü mürekkep oranıdır
          </p>
          <div className="flex flex-wrap gap-2">
            {kutular.map((k, i) => (
              <KutuKaresi key={k.secenek} kutu={k} sayfa={sayfa} kisayol={i < 9 ? i + 1 : null} />
            ))}
          </div>
        </div>
      )}

      {sayfa && alan?.konum && (
        <div className="flex items-start gap-3 rounded-xl border border-border bg-card p-3 shadow-xs">
          <SayfaKucukResmi sayfa={sayfa} alan={alan} />
          <div className="min-w-0 space-y-2 text-xs text-muted-foreground">
            <p>
              <span className="font-medium text-foreground">Sayfa {sayfa.sayfa_no ?? "?"}</span> · alanın formdaki yeri
              {sayfa.ters_cevrildi && " · ters taranmıştı, çevrildi"}
            </p>
            <Button variant="outline" size="sm" onClick={onSayfalaraBak}>
              <FileSearch aria-hidden="true" />
              Sayfanın tamamını aç
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

const KARE = 76; // px; beş şık orta sütunda tek satıra sığar

const KUTU_DURUMLARI: Record<NonNullable<OnizlemeKutusu["durum"]>, { ad: string; sinif: string }> = {
  isaretli: { ad: "işaretli", sinif: "border-primary text-primary" },
  belirsiz: { ad: "belirsiz", sinif: "border-uyari text-uyari" },
  iz: { ad: "iz var", sinif: "border-uyari text-uyari" },
  bos: { ad: "boş", sinif: "border-border text-muted-foreground" },
};

/** Sayfa görüntüsünden tek bir seçenek kutusunu çevresiyle birlikte büyütür. */
function KutuKaresi({ kutu, sayfa, kisayol }: { kutu: OnizlemeKutusu; sayfa: OnizlemeSayfasi; kisayol: number | null }) {
  const { genislik: w, yukseklik: h } = sayfa;
  const bw = kutu.konum.w * w;
  const bh = kutu.konum.h * h;
  const kenar = Math.max(bw, bh) * 2.2; // kutu + çevresindeki taşma ve izler
  const cx = (kutu.konum.x + kutu.konum.w / 2) * w;
  const cy = (kutu.konum.y + kutu.konum.h / 2) * h;
  const olcek = KARE / kenar;
  const d = kutu.durum ? KUTU_DURUMLARI[kutu.durum] : null;
  return (
    <figure className="w-[76px] text-center">
      <div
        className={cn("relative overflow-hidden rounded-md border-2 bg-white", d?.sinif ?? "border-border")}
        style={{ width: KARE, height: KARE }}
      >
        <img
          src={sayfa.goruntu_url}
          alt=""
          draggable={false}
          className="absolute max-w-none"
          style={{
            width: w * olcek,
            height: h * olcek,
            left: -(cx - kenar / 2) * olcek,
            top: -(cy - kenar / 2) * olcek,
          }}
        />
      </div>
      <figcaption className="mt-1 text-[11px] leading-tight">
        <span className="font-semibold text-foreground">
          {kisayol !== null && <kbd className="mr-1 font-mono text-muted-foreground">{kisayol}</kbd>}
          {kutu.etiket || kutu.secenek}
        </span>
        <span className={cn("block", d?.sinif.split(" ").find((s) => s.startsWith("text-")) ?? "text-muted-foreground")}>
          {d?.ad ?? "—"}
          {kutu.doluluk !== null &&
            ` · %${(kutu.doluluk * 100).toLocaleString("tr-TR", { maximumFractionDigits: 1 })}`}
        </span>
      </figcaption>
    </figure>
  );
}

/** Sayfanın küçük resmi; seçili alan çerçeveyle gösterilir. */
function SayfaKucukResmi({ sayfa, alan }: { sayfa: OnizlemeSayfasi; alan: OnizlemeAlani }) {
  const { genislik: w, yukseklik: h } = sayfa;
  const k = alan.konum!;
  return (
    <div className="relative w-28 shrink-0 overflow-hidden rounded border border-border bg-white">
      <img src={sayfa.goruntu_url} alt={`Sayfa ${sayfa.sayfa_no}`} className="block h-auto w-full" draggable={false} />
      <svg viewBox={`0 0 ${w} ${h}`} className="absolute inset-0 h-full w-full" aria-hidden="true">
        <rect x={0} y={0} width={w} height={h} fill="black" fillOpacity={0.12} />
        <rect
          x={k.x * w}
          y={k.y * h}
          width={k.w * w}
          height={k.h * h}
          fill="var(--uyari)"
          fillOpacity={0.25}
          stroke="var(--uyari)"
          strokeWidth={Math.max(8, w / 120)}
        />
      </svg>
    </div>
  );
}
