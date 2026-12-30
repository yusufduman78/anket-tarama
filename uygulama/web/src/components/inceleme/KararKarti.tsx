import { Check } from "lucide-react";
import { useEffect, useRef } from "react";
import type { Konum, SecenekTanimi } from "../../api";
import { cn } from "../../lib/utils";
import { Button } from "../ui/button";
import { Input } from "../ui/input";

export interface KartGorunumu {
  soruMetni: string;
  soruTuru: string;
  /** "3 / 10" gibi sıra; otomatik okunmuş alanda null. */
  sira: string | null;
  sayfaNo: number | null;
  gerekce: string | null;
  /** Okuyucunun bulduğu değer; onaylanacak olan bu. */
  okunan: string | null;
  ilkOkuma: string | null;
  supheliKelimeler: number[];
  bekliyor: boolean;
  secenekler: SecenekTanimi[];
  /** Kısa yazıda birbiriyle karışabilecek liste adları; yoksa boş. */
  yakinAdaylar: string[];
  /** Sayfada işaretli görünen şıklar. */
  isaretliler: string[];
  kirpim: { goruntuUrl: string; konum: Konum; genislik: number; yukseklik: number } | { url: string } | null;
}

interface Props {
  kart: KartGorunumu;
  cokluMod: boolean;
  metinDeger: string;
  onMetinDeger: (d: string) => void;
  cokluSecim: string[];
  onCokluSecimDegistir: (kod: string) => void;
  kaydediliyor: boolean;
  onKarar: (islem: string, sonDeger?: string | null) => void;
  onOnayla: () => void;
}

/** Seçili alanın yerinde açılan karar kartı (8 Aralık maketi). */
export function KararKarti({
  kart,
  cokluMod,
  metinDeger,
  onMetinDeger,
  cokluSecim,
  onCokluSecimDegistir,
  kaydediliyor,
  onKarar,
  onOnayla,
}: Props) {
  const kap = useRef<HTMLDivElement>(null);
  const metinKutusu = useRef<HTMLTextAreaElement>(null);
  // Kart her alanda yeniden açılır. Önceki kutu kaybolunca odak boşa düşer:
  // yazı alanında odak yazı kutusuna geçer (sıradaki alana yazmaya devam edilir, "B" harfi Boş sayılmaz),
  // şıklı alanda karta geçer (klavye ve ekran okuyucu yerini yitirmesin).
  // Başka bir kutu (form seçimi gibi) odaktaysa dokunulmaz.
  useEffect(() => {
    const etkin = document.activeElement as HTMLElement | null;
    const bosta = !etkin || etkin === document.body || kap.current?.contains(etkin) || Boolean(etkin.closest("[data-anahtar]"));
    if (!bosta) return;
    const kutu = kap.current?.querySelector<HTMLElement>("[data-karar-girdi]");
    (kutu ?? kap.current)?.focus({ preventScroll: true });
  }, []);
  const ilkOkuma = kart.ilkOkuma?.replace(/\r\n?/g, "\n");
  const secenekli = kart.secenekler.length > 0;
  const degisti = metinDeger.trim() !== (kart.okunan ?? "").trim();
  // Kesinleşmiş alanda yalnız değişiklik kaydedilir; şık tıklanınca zaten kaydolur.
  const sirali = (d: string) => d.split(";").filter(Boolean).sort().join(";");
  const onaylanabilir = !kart.bekliyor
    ? cokluMod
      ? cokluSecim.length > 0 && sirali(cokluSecim.join(";")) !== sirali(kart.okunan ?? "")
      : !secenekli && Boolean(metinDeger.trim()) && degisti
    : cokluMod
      ? cokluSecim.length > 0
      : secenekli
        ? Boolean(kart.okunan)
        : Boolean(metinDeger.trim());
  const anaEtiket = !kart.bekliyor || cokluMod || (!secenekli && degisti) ? "Kaydet" : "Onayla";

  return (
    <div
      ref={kap}
      tabIndex={-1}
      role="group"
      aria-label={kart.soruMetni || "Seçili alan"}
      className="space-y-3 rounded-xl border-2 border-primary bg-card p-4 shadow-sm outline-none"
    >
      <div className="flex items-center justify-between text-xs text-muted-foreground">
        <span>{kart.sira ?? "Otomatik okundu"}</span>
        {kart.sayfaNo !== null && <span>Sayfa {kart.sayfaNo}</span>}
      </div>
      <h3 className="text-lg leading-snug font-semibold text-foreground">{kart.soruMetni || "Adsız soru"}</h3>
      {kart.gerekce && (
        <p className="inline-block rounded-md bg-vurgu-zemin px-2 py-1 text-sm font-medium text-vurgu-yazi">{kart.gerekce}</p>
      )}

      {kart.kirpim && <Kirpim kirpim={kart.kirpim} />}

      {secenekli ? (
        <div className="grid gap-1.5" style={{ gridTemplateColumns: `repeat(${Math.min(kart.secenekler.length, 5)}, minmax(0, 1fr))` }}>
          {kart.secenekler.map((s, i) => {
            const secili = cokluMod ? cokluSecim.includes(s.kod) : kart.isaretliler.includes(s.kod);
            return (
              <button
                key={s.kod}
                type="button"
                aria-pressed={secili}
                aria-label={`${i < 9 ? `${i + 1}: ` : ""}${s.etiket}${secili ? (cokluMod ? ", seçili" : ", kâğıtta işaretli") : ""}`}
                disabled={kaydediliyor}
                onClick={() => (cokluMod ? onCokluSecimDegistir(s.kod) : onKarar("duzelt", s.kod))}
                className={cn(
                  "flex min-h-16 flex-col items-center justify-center rounded-lg border px-1 py-1.5 text-center transition-colors outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 disabled:opacity-50",
                  secili ? "border-vurgu bg-vurgu-zemin" : "border-border hover:border-primary/50 hover:bg-muted",
                )}
              >
                <span className="text-base font-semibold tabular-nums">{i < 9 ? i + 1 : s.kod}</span>
                {s.etiket !== s.kod && <span className="text-[11px] leading-tight text-muted-foreground">{s.etiket}</span>}
              </button>
            );
          })}
        </div>
      ) : kart.soruTuru === "acik_uclu" ? (
        <div className="space-y-2">
          {ilkOkuma && kart.supheliKelimeler.length > 0 && (
            <IlkOkuma
              metin={ilkOkuma}
              supheli={kart.supheliKelimeler}
              onSec={
                metinDeger.replace(/\r\n?/g, "\n") === ilkOkuma && !kaydediliyor
                  ? (bas, son) => {
                      metinKutusu.current?.focus();
                      metinKutusu.current?.setSelectionRange(bas, son);
                    }
                  : undefined
              }
            />
          )}
          <textarea
            ref={metinKutusu}
            aria-label="Doğru metin"
            data-karar-girdi
            rows={4}
            value={metinDeger}
            onChange={(e) => onMetinDeger(e.target.value)}
            placeholder="Kâğıtta yazanı girin"
            className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm shadow-xs outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50"
          />
        </div>
      ) : (
        <>
          {kart.yakinAdaylar.length > 1 && (
            <div role="group" aria-label="Benzer adlar" className="space-y-1.5">
              <p className="text-sm text-muted-foreground">Listede benzer adlar var. Kâğıtta yazanı seçin:</p>
              <div className="flex flex-col gap-1.5">
                {kart.yakinAdaylar.map((ad) => {
                  const secili = metinDeger.trim() === ad;
                  return (
                    <button
                      key={ad}
                      type="button"
                      aria-pressed={secili}
                      disabled={kaydediliyor}
                      // Yalnız kutuyu doldurur; odak kutuya döner ve kayıt Enter ile yapılır.
                      onClick={() => {
                        onMetinDeger(ad);
                        kap.current?.querySelector<HTMLElement>("[data-karar-girdi]")?.focus();
                      }}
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
          )}
          <Input
            aria-label="Doğru değer"
            data-karar-girdi
            value={metinDeger}
            onChange={(e) => onMetinDeger(e.target.value)}
            placeholder="Kâğıtta yazanı girin"
          />
        </>
      )}

      <div className="flex flex-wrap items-center gap-2">
        {(onaylanabilir || (!secenekli && kart.bekliyor) || (cokluMod && !kart.bekliyor)) && (
          <Button disabled={kaydediliyor || !onaylanabilir} onClick={onOnayla}>
            <Check aria-hidden="true" />
            {anaEtiket}
            <kbd className="ml-1 text-[11px] opacity-70">Enter</kbd>
          </Button>
        )}
        <Button variant="outline" size="sm" disabled={kaydediliyor} onClick={() => onKarar("bos")}>
          Boş {secenekli && <kbd className="rounded border px-1 text-[10px] text-muted-foreground">B</kbd>}
        </Button>
        <Button variant="outline" size="sm" disabled={kaydediliyor} onClick={() => onKarar("okunaksiz")}>
          Okunaksız {secenekli && <kbd className="rounded border px-1 text-[10px] text-muted-foreground">O</kbd>}
        </Button>
        <Button variant="outline" size="sm" disabled={kaydediliyor} onClick={() => onKarar("goruntu_eksik")} title="Alan taramada görünmüyor">
          Eksik {secenekli && <kbd className="rounded border px-1 text-[10px] text-muted-foreground">G</kbd>}
        </Button>
        <span className="ml-auto text-[11px] text-muted-foreground">↑ ↓ alan değiştir</span>
      </div>
    </div>
  );
}

function IlkOkuma({
  metin,
  supheli,
  onSec,
}: {
  metin: string;
  supheli: number[];
  onSec?: (bas: number, son: number) => void;
}) {
  // Python'daki belirteç eşlemesiyle aynı boşluk karakterleri. JS aralıkları textarea'ya göredir.
  const kelimeler = [...metin.matchAll(/[^\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+/gu)];
  const araliklar = [...new Set(supheli)]
    .filter((i) => Number.isInteger(i) && i >= 0 && i < kelimeler.length)
    .sort((a, b) => a - b)
    .map((i) => kelimeler[i]);
  if (!araliklar.length) return null;

  const vurgu = "rounded-sm bg-vurgu-zemin text-vurgu-yazi underline decoration-dotted underline-offset-4";
  let oncekiSon = 0;
  return (
    <div aria-label="İlk okuma" className="space-y-1.5 rounded-lg border border-border bg-muted/40 px-3 py-2.5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 text-xs">
        <span className="font-semibold text-foreground">İlk okuma</span>
        <span className="font-medium text-vurgu-yazi">{araliklar.length} şüpheli kelime</span>
      </div>
      <p className="break-words whitespace-pre-wrap text-sm leading-relaxed text-foreground">
        {araliklar.map(({ 0: kelime, index: bas }) => {
          const ara = metin.slice(oncekiSon, bas);
          const son = bas + kelime.length;
          oncekiSon = son;
          return (
            <span key={bas}>
              {ara}
              {onSec ? (
                <button
                  type="button"
                  aria-label={`${kelime}, şüpheli kelimeyi düzenle`}
                  onClick={() => onSec(bas, son)}
                  className={cn(vurgu, "cursor-pointer hover:ring-1 hover:ring-vurgu focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring")}
                >
                  {kelime}
                </button>
              ) : (
                <mark className={vurgu}>{kelime}</mark>
              )}
            </span>
          );
        })}
        {metin.slice(oncekiSon)}
      </p>
    </div>
  );
}

/** Alanın kâğıttaki hali: sayfa görüntüsünden kesilir; eski oturumlarda kayıtlı kırpım. */
function Kirpim({ kirpim }: { kirpim: NonNullable<KartGorunumu["kirpim"]> }) {
  if ("url" in kirpim) {
    return (
      <div className="overflow-hidden rounded-lg border border-border bg-white">
        <img src={kirpim.url} alt="Alanın kâğıttaki hali" className="block max-h-56 w-full object-contain" />
      </div>
    );
  }
  const { konum, genislik: W, yukseklik: H } = kirpim;
  // Kenarlardan biraz pay bırakılır; sayfa dışına taşmaz.
  const payX = 0.01;
  const payY = 0.006;
  const x = Math.max(0, konum.x - payX);
  const y = Math.max(0, konum.y - payY);
  const w = Math.min(1 - x, konum.w + 2 * payX);
  const h = Math.min(1 - y, konum.h + 2 * payY);
  return (
    <div className="overflow-hidden rounded-lg border border-border bg-white">
      <div className="relative w-full overflow-hidden" style={{ aspectRatio: `${w * W} / ${h * H}` }}>
        <img
          src={kirpim.goruntuUrl}
          alt="Alanın kâğıttaki hali"
          draggable={false}
          className="absolute max-w-none"
          style={{ width: `${100 / w}%`, left: `${(-x / w) * 100}%`, top: `${(-y / h) * 100}%` }}
        />
      </div>
    </div>
  );
}
