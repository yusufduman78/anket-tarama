import { useMemo, useState } from "react";
import type { TabloSutunu } from "../../api";

/**
 * Özet grafikleri (#103). Tablonun o an gösterdiği formlardan hesaplanır; filtre değişince grafik de değişir.
 * - Ölçek soruları: nötr şıkka ortalanmış yığılmış çubuk (bir uç mavi, öbür uç kırmızı, orta gri).
 * - Tek seçimli sorular (Cinsiyet gibi): şık başına yatay çubuk, tek renk.
 * Rakamlar tabloda da var; grafik yalnız dağılımı bir bakışta göstermek için.
 */

// Ölçek renkleri: iki uç (mavi ↔ kırmızı) ve gri orta. Doğrulayıcıyla denetlendi (CVD ΔE ≥ 12).
const UC_A = ["#1f5fae", "#7aaee8"];
const UC_B = ["#f08f8f", "#c0302f"];
const NOTR = "#d4d4d4";
const TEK_RENK = "#1f5fae";

function olcekRenkleri(n: number): string[] {
  const yari = Math.floor(n / 2);
  const sol = Array.from({ length: yari }, (_, i) => (yari === 1 ? UC_A[0] : UC_A[Math.round((i * (UC_A.length - 1)) / (yari - 1))]));
  const sag = Array.from({ length: yari }, (_, i) => (yari === 1 ? UC_B[1] : UC_B[Math.round((i * (UC_B.length - 1)) / (yari - 1))]));
  return n % 2 ? [...sol, NOTR, ...sag] : [...sol, ...sag];
}

/** Açık zemin üstünde koyu, koyu zemin üstünde beyaz yazı. */
function yaziRengi(hex: string): string {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.5 ? "#1a1a1a" : "#ffffff";
}

const yuzde = (x: number) => `%${Math.round(x * 100)}`;

interface Props {
  sutunlar: TabloSutunu[];
  satirlar: Record<string, string>[];
  /** Form numarası → incelemede bekleyen alan kodları. */
  bekleyenler: Record<string, string[]>;
}

type Bekliyor = (satir: Record<string, string>, kod: string) => boolean;

/** Yanıtsız hücreleri ayırır: incelemede bekleyen ve gerçekten boş bırakılan. */
function yanitsizlar(satirlar: Record<string, string>[], kod: string, bekliyor: Bekliyor) {
  let incelemede = 0;
  let bos = 0;
  for (const r of satirlar) {
    if (r[kod]) continue;
    if (bekliyor(r, kod)) incelemede += 1;
    else bos += 1;
  }
  return { incelemede, bos };
}

function yanitsizMetni({ incelemede, bos }: { incelemede: number; bos: number }): string {
  return [incelemede ? `${incelemede} form incelemede` : "", bos ? `${bos} form boş` : ""].filter(Boolean).join(" · ");
}

export function SonucOzeti({ sutunlar, satirlar, bekleyenler }: Props) {
  const bekliyor = useMemo<Bekliyor>(() => {
    const kume = new Set(Object.entries(bekleyenler).flatMap(([f, kodlar]) => kodlar.map((k) => `${f}|${k}`)));
    return (r, kod) => kume.has(`${r.form_id}|${kod}`);
  }, [bekleyenler]);
  const olcekler = sutunlar.filter((s) => s.tur === "olcek" && (s.secenekler?.length ?? 0) >= 2);
  const tekSecimler = sutunlar.filter((s) => (s.tur === "tek_secim" || s.tur === "evet_hayir") && (s.secenekler?.length ?? 0) >= 2);
  if (!satirlar.length || (!olcekler.length && !tekSecimler.length)) return null;
  const incelemedeVar = [...olcekler, ...tekSecimler].some((s) => satirlar.some((r) => !r[s.kod] && bekliyor(r, s.kod)));

  return (
    <section className="space-y-5 rounded-2xl border border-border bg-card p-5 shadow-xs" aria-labelledby="ozet-baslik">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 id="ozet-baslik" className="text-base font-semibold">
          Özet
        </h3>
        <p className="text-xs text-muted-foreground">
          Tabloda gösterilen {satirlar.length} forma göre
          {incelemedeVar && " · yüzdeler yalnız kesinleşen yanıtlardan; incelemedekiler henüz sayılmadı"}
        </p>
      </div>
      {tekSecimler.length > 0 && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {tekSecimler.map((s) => (
            <TekSecimGrafigi key={s.kod} sutun={s} satirlar={satirlar} bekliyor={bekliyor} />
          ))}
        </div>
      )}
      {olcekler.length > 0 && <OlcekGrafigi sutunlar={olcekler} satirlar={satirlar} bekliyor={bekliyor} />}
    </section>
  );
}

function TekSecimGrafigi({ sutun, satirlar, bekliyor }: { sutun: TabloSutunu; satirlar: Record<string, string>[]; bekliyor: Bekliyor }) {
  const secenekler = sutun.secenekler ?? [];
  const sayim = secenekler.map((o) => satirlar.filter((r) => r[sutun.kod] === o.etiket || r[sutun.kod] === o.kod).length);
  const yanitli = sayim.reduce((a, b) => a + b, 0);
  const yanitsiz = yanitsizMetni(yanitsizlar(satirlar, sutun.kod, bekliyor));
  const enCok = Math.max(1, ...sayim);
  return (
    <figure className="space-y-2">
      <figcaption className="text-sm font-medium" title={sutun.metin}>
        {sutun.ad}
      </figcaption>
      {/* Izgara listede kurulur; satırlar onu paylaşır, böylece bütün çubuklar aynı yerden başlar ve aynı ölçektedir. */}
      <ul className="grid grid-cols-[auto_1fr_auto] gap-x-2 gap-y-1.5">
        {secenekler.map((o, i) => (
          <li key={o.kod} className="col-span-3 grid grid-cols-subgrid items-center text-xs">
            <span className="truncate text-muted-foreground">{o.etiket}</span>
            <span className="h-3 rounded-r-[4px] bg-muted/60" title={`${o.etiket}: ${sayim[i]} form`}>
              <span
                className="block h-full rounded-r-[4px]"
                style={{ width: `${(sayim[i] / enCok) * 100}%`, background: TEK_RENK, minWidth: sayim[i] ? 2 : 0 }}
              />
            </span>
            <span className="tabular-nums">
              {sayim[i]}
              {yanitli > 0 && <span className="ml-1 text-muted-foreground">{yuzde(sayim[i] / yanitli)}</span>}
            </span>
          </li>
        ))}
      </ul>
      {yanitsiz && <p className="text-xs text-muted-foreground">{yanitsiz}</p>}
    </figure>
  );
}

interface Ipucu {
  soru: string;
  etiket: string;
  sayi: number;
  pay: number;
  x: number;
  y: number;
}

function OlcekGrafigi({ sutunlar, satirlar, bekliyor }: { sutunlar: TabloSutunu[]; satirlar: Record<string, string>[]; bekliyor: Bekliyor }) {
  const [ipucu, setIpucu] = useState<Ipucu | null>(null);

  // Şık kümesi en çok kullanılan ölçek; gösterge buna göre (formdaki bütün ölçekler genelde aynı şıkları kullanır).
  const ornek = sutunlar[0].secenekler ?? [];
  const renkler = olcekRenkleri(ornek.length);

  const veriler = useMemo(
    () =>
      sutunlar.map((s) => {
        const secenekler = s.secenekler ?? [];
        const sayim = secenekler.map((o) => satirlar.filter((r) => r[s.kod] === o.kod || r[s.kod] === o.etiket).length);
        const n = sayim.reduce((a, b) => a + b, 0);
        const paylar = sayim.map((x) => (n ? x / n : 0));
        const k = secenekler.length;
        const yari = Math.floor(k / 2);
        const notr = k % 2 ? paylar[yari] : 0;
        const sol = paylar.slice(0, yari).reduce((a, b) => a + b, 0) + notr / 2;
        const sag = paylar.slice(k - yari).reduce((a, b) => a + b, 0) + notr / 2;
        const yanitsiz = yanitsizMetni(yanitsizlar(satirlar, s.kod, bekliyor));
        return { s, sayim, n, paylar, sol, sag, yanitsiz, renkler: olcekRenkleri(k) };
      }),
    [sutunlar, satirlar, bekliyor],
  );

  // Ortak eksen: en uzun sol ve sağ kol sığsın; orta çizgi nötrün ortası.
  const solAlan = Math.max(0.5, ...veriler.map((v) => v.sol));
  const sagAlan = Math.max(0.5, ...veriler.map((v) => v.sag));
  const genislik = solAlan + sagAlan;

  return (
    <figure className="relative space-y-3" onMouseLeave={() => setIpucu(null)}>
      <figcaption className="text-sm font-medium">Ölçek soruları</figcaption>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground" aria-label="Şıklar">
        {ornek.map((o, i) => (
          <li key={o.kod} className="flex items-center gap-1.5">
            <span className="size-2.5 rounded-[3px]" style={{ background: renkler[i] }} aria-hidden="true" />
            {o.etiket}
          </li>
        ))}
      </ul>
      <ul className="space-y-1.5">
        {veriler.map(({ s, sayim, n, paylar, sol, yanitsiz, renkler: r }) => {
          let x = (solAlan - sol) / genislik;
          return (
            <li key={s.kod} className="grid grid-cols-[4.5rem_1fr_3.5rem] items-center gap-2 text-xs sm:grid-cols-[minmax(6rem,14rem)_1fr_3.5rem]">
              <span className="truncate font-medium" title={s.metin}>
                <span className="sm:hidden">{s.ad}</span>
                <span className="hidden sm:inline">{s.metin || s.ad}</span>
              </span>
              <span className="relative h-5" role="img" aria-label={`${s.metin || s.ad}: ${(s.secenekler ?? []).map((o, i) => `${o.etiket} ${sayim[i]}`).join(", ")}`}>
                <span className="absolute inset-y-[-2px] w-px bg-border" style={{ left: `${(solAlan / genislik) * 100}%` }} aria-hidden="true" />
                {n > 0 &&
                  paylar.map((p, i) => {
                    const sol = x;
                    x += p / genislik;
                    if (!p) return null;
                    const o = (s.secenekler ?? [])[i];
                    return (
                      <span
                        key={o.kod}
                        className="absolute inset-y-0 flex items-center justify-center overflow-hidden rounded-[4px] border-x border-card text-[10px] font-medium tabular-nums"
                        style={{ left: `${sol * 100}%`, width: `${(p / genislik) * 100}%`, background: r[i], color: yaziRengi(r[i]) }}
                        onMouseEnter={(e) => {
                          const kutu = (e.currentTarget.closest("figure") as HTMLElement).getBoundingClientRect();
                          const b = e.currentTarget.getBoundingClientRect();
                          setIpucu({ soru: s.ad, etiket: o.etiket, sayi: sayim[i], pay: p, x: b.left + b.width / 2 - kutu.left, y: b.top - kutu.top });
                        }}
                      >
                        {p / genislik >= 0.07 ? yuzde(p) : ""}
                      </span>
                    );
                  })}
                {n === 0 && <span className="absolute inset-y-0 flex items-center text-muted-foreground">yanıt yok</span>}
              </span>
              <span className="text-right tabular-nums text-muted-foreground" title={yanitsiz || undefined}>
                {n} kişi
              </span>
            </li>
          );
        })}
      </ul>
      {ipucu && (
        <div
          role="tooltip"
          className="pointer-events-none absolute z-10 -translate-x-1/2 -translate-y-full rounded-md border border-border bg-popover px-2 py-1 text-xs shadow-md"
          style={{ left: ipucu.x, top: ipucu.y - 4 }}
        >
          <span className="font-medium">{ipucu.soru}</span> · {ipucu.etiket}: {ipucu.sayi} kişi ({yuzde(ipucu.pay)})
        </div>
      )}
    </figure>
  );
}
