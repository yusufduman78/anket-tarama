import { ChartPie } from "lucide-react";
import { type MouseEvent, useMemo, useRef, useState } from "react";
import type { TabloSutunu } from "../../api";
import { olcekRenkleri, sirasizRenkler, yaziRengi, yuzde } from "./renkler";
import { type SoruDagilimi, SoruPastasi } from "./SoruPastasi";

/**
 * Özet grafikleri (#103). Tablonun o an gösterdiği formlardan hesaplanır; filtre değişince grafik de değişir.
 * - Ölçek soruları: her şıkkın kendi sütunu var; çubuklar sütunun sol çizgisinden başlar (sütun genişliği = %100).
 * - Tek seçimli sorular (Cinsiyet gibi): şık başına yatay çubuk, tek renk.
 * - Bir soruya tıklanınca o sorunun pasta grafiği açılır.
 * Rakamlar tabloda da var; grafik yalnız dağılımı bir bakışta göstermek için.
 */

const TEK_RENK = "#1f5fae";

interface Props {
  sutunlar: TabloSutunu[];
  satirlar: Record<string, string>[];
  /** Form numarası → incelemede bekleyen alan kodları. */
  bekleyenler: Record<string, string[]>;
}

type Bekliyor = (satir: Record<string, string>, kod: string) => boolean;

type SoruAc = (e: MouseEvent<HTMLElement>, dagilim: SoruDagilimi) => void;

/** Soru adı: klavyeyle de açılabilsin diye düğme. Tıklama, satırın ya da grafiğin kendi işleyicisine çıkar. */
function SoruDugmesi({ metin, title }: { metin: string; title: string }) {
  return (
    <button
      type="button"
      data-soru-ac
      aria-haspopup="dialog"
      title={title}
      className="flex max-w-full cursor-pointer items-center gap-1.5 rounded-sm text-left font-medium hover:underline focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
    >
      <ChartPie className="size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />
      <span className="truncate">{metin}</span>
    </button>
  );
}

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
  const [acik, setAcik] = useState<SoruDagilimi | null>(null);
  const odak = useRef<HTMLElement | null>(null);
  const soruAc: SoruAc = (e, dagilim) => {
    odak.current = e.currentTarget.querySelector<HTMLElement>("[data-soru-ac]");
    setAcik(dagilim);
  };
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
            <TekSecimGrafigi key={s.kod} sutun={s} satirlar={satirlar} bekliyor={bekliyor} onAc={soruAc} />
          ))}
        </div>
      )}
      {olcekGruplari(olcekler).map((grup) => (
        <OlcekGrafigi key={grup[0].kod} sutunlar={grup} satirlar={satirlar} bekliyor={bekliyor} onAc={soruAc} />
      ))}
      <SoruPastasi dagilim={acik} onKapat={() => setAcik(null)} onOdak={() => odak.current?.focus()} />
    </section>
  );
}

function TekSecimGrafigi({
  sutun,
  satirlar,
  bekliyor,
  onAc,
}: {
  sutun: TabloSutunu;
  satirlar: Record<string, string>[];
  bekliyor: Bekliyor;
  onAc: SoruAc;
}) {
  const secenekler = sutun.secenekler ?? [];
  const sayim = secenekler.map((o) => satirlar.filter((r) => r[sutun.kod] === o.etiket || r[sutun.kod] === o.kod).length);
  const yanitli = sayim.reduce((a, b) => a + b, 0);
  const yanitsiz = yanitsizMetni(yanitsizlar(satirlar, sutun.kod, bekliyor));
  const enCok = Math.max(1, ...sayim);
  return (
    <figure
      className="-m-2 cursor-pointer space-y-2 rounded-lg p-2 hover:bg-muted/40"
      onClick={(e) => onAc(e, { baslik: sutun.metin || sutun.ad, secenekler, sayim, renkler: sirasizRenkler(secenekler.length), yanitsiz })}
    >
      <figcaption className="text-sm">
        <SoruDugmesi metin={sutun.ad} title={sutun.metin} />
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

/** Aynı şıkları kullanan ölçekler tek başlık altında toplanır; farklı şıklı ölçek kendi sütunlarını alır. */
function olcekGruplari(olcekler: TabloSutunu[]): TabloSutunu[][] {
  const gruplar = new Map<string, TabloSutunu[]>();
  for (const s of olcekler) {
    const anahtar = JSON.stringify((s.secenekler ?? []).map((o) => [o.kod, o.etiket]));
    gruplar.set(anahtar, [...(gruplar.get(anahtar) ?? []), s]);
  }
  return [...gruplar.values()];
}

function OlcekGrafigi({
  sutunlar,
  satirlar,
  bekliyor,
  onAc,
}: {
  sutunlar: TabloSutunu[];
  satirlar: Record<string, string>[];
  bekliyor: Bekliyor;
  onAc: SoruAc;
}) {
  const secenekler = sutunlar[0].secenekler ?? [];
  const renkler = olcekRenkleri(secenekler.length);
  const veriler = useMemo(
    () =>
      sutunlar.map((s) => {
        const sayim = (s.secenekler ?? []).map((o) => satirlar.filter((r) => r[s.kod] === o.kod || r[s.kod] === o.etiket).length);
        return { s, sayim, n: sayim.reduce((a, b) => a + b, 0), yanitsiz: yanitsizMetni(yanitsizlar(satirlar, s.kod, bekliyor)) };
      }),
    [sutunlar, satirlar, bekliyor],
  );

  return (
    <figure className="space-y-3">
      <figcaption className="flex flex-wrap items-baseline gap-x-2 text-sm font-medium">
        Ölçek soruları
        <span className="text-xs font-normal text-muted-foreground">Pasta grafiği için soruya tıklayın</span>
      </figcaption>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[40rem] table-fixed border-collapse text-xs">
          <colgroup>
            <col className="w-[26%]" />
            {secenekler.map((o) => (
              <col key={o.kod} />
            ))}
            <col className="w-14" />
          </colgroup>
          <thead>
            <tr className="align-bottom text-left text-muted-foreground">
              <th scope="col" className="pb-2 font-normal">
                <span className="sr-only">Soru</span>
              </th>
              {secenekler.map((o, i) => (
                <th key={o.kod} scope="col" className="border-l border-border px-2 pb-2 font-normal">
                  <span className="mr-1.5 inline-block size-2.5 rounded-[3px]" style={{ background: renkler[i] }} aria-hidden="true" />
                  {o.etiket}
                </th>
              ))}
              <th scope="col" className="border-l border-border pb-2 text-right font-normal">
                Yanıt
              </th>
            </tr>
          </thead>
          <tbody>
            {veriler.map(({ s, sayim, n, yanitsiz }) => (
              <tr
                key={s.kod}
                className="cursor-pointer hover:bg-muted/40"
                onClick={(e) => onAc(e, { baslik: s.metin || s.ad, secenekler, sayim, renkler, yanitsiz })}
              >
                <th scope="row" className="py-1 pr-3 text-left">
                  <SoruDugmesi metin={s.metin || s.ad} title={s.metin} />
                </th>
                {secenekler.map((o, i) => {
                  const pay = n ? sayim[i] / n : 0;
                  const icte = pay >= 0.5;
                  return (
                    <td key={o.kod} className="border-l border-border py-1 pr-2" title={`${o.etiket}: ${sayim[i]} kişi (${yuzde(pay)})`}>
                      {sayim[i] > 0 && (
                        <span className="flex h-5 items-center gap-1 tabular-nums">
                          <span
                            className="flex h-full shrink-0 items-center justify-end rounded-r-[4px] pr-1.5 text-[10px] font-medium"
                            style={{ width: `${pay * 100}%`, background: renkler[i], color: yaziRengi(renkler[i]) }}
                          >
                            {icte && yuzde(pay)}
                          </span>
                          {!icte && <span className="text-[10px] font-medium">{yuzde(pay)}</span>}
                        </span>
                      )}
                    </td>
                  );
                })}
                <td className="border-l border-border py-1 text-right tabular-nums text-muted-foreground" title={yanitsiz || undefined}>
                  {n} kişi
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </figure>
  );
}
