import { CircleAlert, CircleCheck, Download, FileSpreadsheet, Loader2 } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { araliklariKisalt, excelUrl, type FormOzeti, indirmeUrl, sonuclariGetir, type SonuclarYaniti } from "../api";
import { gerekceMetni } from "../gerekceler";
import { cn } from "../lib/utils";
import { Button } from "./ui/button";

interface Props {
  oturumId: string | null;
  onIncelemeyeGit: () => void;
}

/** "Diğer biçimler": analiz yazılımları ve arşiv için ham dosyalar. */
const DIGER_DOSYALAR: Record<string, string> = {
  "katman_b.csv": "Tablo (CSV, kodlu)",
  "katman_a.csv": "Alan alan döküm (CSV)",
  "katman_a.jsonl": "Alan alan döküm (JSONL)",
  "inceleme_kuyrugu.csv": "İnceleme listesi (CSV)",
};

const tarihBicimi = new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });

function FormDurumu({ f }: { f: FormOzeti | undefined }) {
  if (!f) return null;
  if (f.okuma_durumu === "hata" || f.birlesik_form_sayisi === 0) {
    const neden = f.okuma_durumu === "hata" ? f.okuma_hatasi : gerekceMetni(f.inceleme_gerekcesi);
    return (
      <span className="text-destructive" title={neden ?? undefined}>
        Okunamadı
      </span>
    );
  }
  if (f.bekleyen > 0) return <span className="font-medium text-uyari">{f.bekleyen} alan incelemede</span>;
  return <span className="text-basari">Tamam</span>;
}

/**
 * Sonuçlar (#103): okumanın son ürünü. Üstte durum ve tek ana düğme (Excel); altta yanıt tablosu.
 * Ham dosyalar "Diğer biçimler"de.
 */
export function SonuclarEkrani({ oturumId, onIncelemeyeGit }: Props) {
  const [veri, setVeri] = useState<SonuclarYaniti | null>(null);
  const [hata, setHata] = useState<string | null>(null);

  // Taramalar arasında hızlı geçişte eski yanıt yenisinin üstüne yazmasın.
  const sonIstek = useRef(oturumId);
  sonIstek.current = oturumId;

  const yukle = useCallback(async () => {
    if (!oturumId) return;
    setHata(null);
    try {
      const v = await sonuclariGetir(oturumId);
      if (sonIstek.current === oturumId) setVeri(v);
    } catch (err) {
      setHata(err instanceof Error ? err.message : "Sonuçlar alınamadı.");
    }
  }, [oturumId]);

  useEffect(() => {
    setVeri(null);
    yukle();
  }, [yukle]);

  if (!oturumId) {
    return (
      <div className="rounded-2xl border border-border bg-card p-8 text-center text-sm text-muted-foreground">
        Henüz tarama yok. Formları Tara ekranında okutun.
      </div>
    );
  }

  if (hata) {
    return (
      <p role="alert" className="flex items-center gap-2 rounded-xl border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">
        <CircleAlert className="size-4 shrink-0" aria-hidden="true" />
        {hata}
      </p>
    );
  }

  if (!veri) {
    return (
      <p className="flex items-center gap-2 text-sm text-muted-foreground">
        <Loader2 className="size-4 animate-spin" aria-hidden="true" /> Yükleniyor…
      </p>
    );
  }

  const formlar = veri.form_ozetleri ?? [];
  const formBul = new Map(formlar.map((f) => [f.form_id, f]));
  const sutunlar = (veri.tablo_sutunlari ?? veri.katman_b_sutunlari.map((k) => ({ kod: k, ad: k, metin: k }))).filter(
    (s) => s.kod !== "form_id",
  );
  const satirlar = veri.tablo_satirlari ?? veri.katman_b_satirlari;
  const tablodakiler = new Set(satirlar.map((s) => s.form_id));
  // Okunamayan formlar dışa aktarımda yok; tabloda durumlarıyla yine görünsünler.
  const okunamayanlar = formlar.filter((f) => !tablodakiler.has(f.form_id));
  const excelDisindaKalan = okunamayanlar.length;
  const bekleyen = veri.ozet.bekleyen;
  const zaman = new Date(veri.oturum.olusturma_zamani_utc);
  const formSayisi = formlar.length || satirlar.length;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold tracking-tight">Sonuçlar</h2>
          <p className="text-sm text-muted-foreground">
            {formSayisi} form{Number.isNaN(zaman.getTime()) ? "" : ` · ${tarihBicimi.format(zaman)}`}
          </p>
        </div>
        <Button asChild size="lg">
          <a href={excelUrl(oturumId)} download>
            <FileSpreadsheet aria-hidden="true" />
            Excel olarak indir
          </a>
        </Button>
      </div>

      {excelDisindaKalan > 0 && (
        <p role="status" className="flex items-center gap-2 rounded-xl border border-uyari/30 bg-uyari/10 px-4 py-3 text-sm text-uyari">
          <CircleAlert className="size-4 shrink-0" aria-hidden="true" />
          <span>
            <strong>{excelDisindaKalan} form</strong> okunamadı ve Excel dosyasına eklenmedi.
          </span>
        </p>
      )}

      {bekleyen > 0 ? (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-uyari/30 bg-uyari/10 px-4 py-3 text-sm"
        >
          <span className="flex items-center gap-2 text-uyari">
            <CircleAlert className="size-4 shrink-0" aria-hidden="true" />
            <span>
              <strong>{bekleyen} alan</strong> hâlâ incelemede. Excel&apos;de bu alanlar boş kalır.
            </span>
          </span>
          <Button size="sm" variant="outline" onClick={onIncelemeyeGit}>
            İncelemeye git
          </Button>
        </div>
      ) : excelDisindaKalan === 0 && (
        <p role="status" className="flex items-center gap-2 rounded-xl border border-basari/30 bg-basari/10 px-4 py-3 text-sm text-basari">
          <CircleCheck className="size-4 shrink-0" aria-hidden="true" />
          Bütün alanlar kesinleşti.
        </p>
      )}

      {veri.oturum.nusha_ozeti && <NushaPaneli ozet={veri.oturum.nusha_ozeti} />}

      <section className="rounded-2xl border border-border bg-card p-5 shadow-xs" aria-labelledby="yanit-baslik">
        <h3 id="yanit-baslik" className="mb-3 text-base font-semibold">
          Yanıtlar
        </h3>
        <div tabIndex={0} role="region" aria-labelledby="yanit-baslik" className="table-wrapper rounded-xl border border-border">
          <table className="data-table w-full text-left text-xs">
            <thead>
              <tr>
                <th scope="col" className="sticky left-0 z-10 whitespace-nowrap border-b border-border bg-card px-3 py-2 font-semibold">
                  Form
                </th>
                <th scope="col" className="whitespace-nowrap border-b border-border px-3 py-2 font-semibold">
                  Durum
                </th>
                {sutunlar.map((s) => (
                  <th key={s.kod} scope="col" title={s.metin} className="whitespace-nowrap border-b border-border px-3 py-2 font-semibold">
                    {s.ad}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {satirlar.map((satir, i) => (
                <tr key={satir.form_id || i} className="hover:bg-accent/50">
                  <th scope="row" className="sticky left-0 whitespace-nowrap border-b border-border bg-card px-3 py-2 font-semibold">
                    {satir.form_id}
                  </th>
                  <td className="whitespace-nowrap border-b border-border px-3 py-2">
                    <FormDurumu f={formBul.get(satir.form_id)} />
                  </td>
                  {sutunlar.map((s) => (
                    <td key={s.kod} className={cn("whitespace-nowrap border-b border-border px-3 py-2", !satir[s.kod] && "bg-muted/40")}>
                      {satir[s.kod] ?? ""}
                    </td>
                  ))}
                </tr>
              ))}
              {okunamayanlar.map((f) => (
                <tr key={f.form_id}>
                  <th scope="row" className="sticky left-0 whitespace-nowrap border-b border-border bg-card px-3 py-2 font-semibold">
                    {f.form_id}
                  </th>
                  <td className="whitespace-nowrap border-b border-border px-3 py-2">
                    <FormDurumu f={f} />
                  </td>
                  <td colSpan={sutunlar.length} className="border-b border-border px-3 py-2 text-muted-foreground">
                    {f.girdi_dosyasi}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {veri.dosyalar.length > 0 && (
        <details className="rounded-xl border border-border bg-card">
          <summary className="cursor-pointer px-4 py-2.5 text-sm font-medium text-muted-foreground hover:text-foreground">
            Diğer biçimler
          </summary>
          <div className="flex flex-wrap gap-2 border-t border-border p-4">
            {veri.dosyalar.map((dosya) => (
              <Button key={dosya} asChild variant="outline" size="sm">
                <a href={indirmeUrl(oturumId, dosya)} download={dosya}>
                  <Download aria-hidden="true" />
                  {DIGER_DOSYALAR[dosya] ?? dosya}
                </a>
              </Button>
            ))}
          </div>
        </details>
      )}
    </div>
  );
}

/** Nüsha kodlu taramada eksik, aralık dışı ve tekrarlanan nüshalar ile hiçbir forma katılmayan sayfalar (#106). */
function NushaPaneli({ ozet }: { ozet: NonNullable<SonuclarYaniti["oturum"]["nusha_ozeti"]> }) {
  const sorunVar =
    ozet.eksik_nushalar.length + ozet.aralik_disi.length + ozet.tekrarlanan_nushalar.length + ozet.eslesmeyen_sayfalar.length > 0;
  return (
    <section
      className={`rounded-2xl border p-5 shadow-xs ${sorunVar ? "border-amber-300 bg-amber-50/60" : "border-emerald-200 bg-emerald-50/50"}`}
      aria-labelledby="nusha-baslik"
    >
      <h3 id="nusha-baslik" className="mb-2 text-base font-semibold text-slate-900">
        Kâğıt denetimi{ozet.beklenen_aralik ? ` · basılan ${ozet.beklenen_aralik}` : ""}
      </h3>
      {!sorunVar && (
        <p className="text-sm text-emerald-800">
          {ozet.beklenen_aralik
            ? "Basılan bütün kâğıtlar tarandı."
            : "Tekrar eden ya da tanınmayan sayfa yok."}
        </p>
      )}
      <dl className="grid gap-x-4 gap-y-2 text-sm sm:grid-cols-[auto_1fr]">
        {ozet.eksik_nushalar.length > 0 && (
          <>
            <dt className="font-medium text-amber-900">Gelmeyen kâğıtlar ({ozet.eksik_nushalar.length})</dt>
            <dd className="text-slate-800">{araliklariKisalt(ozet.eksik_nushalar)}</dd>
          </>
        )}
        {ozet.aralik_disi.length > 0 && (
          <>
            <dt className="font-medium text-amber-900">Aralık dışı nüshalar</dt>
            <dd className="text-slate-800">{araliklariKisalt(ozet.aralik_disi)}</dd>
          </>
        )}
        {ozet.tekrarlanan_nushalar.length > 0 && (
          <>
            <dt className="font-medium text-amber-900">Aynı sayfası iki kez taranan nüshalar</dt>
            <dd className="text-slate-800">
              {araliklariKisalt(ozet.tekrarlanan_nushalar)} · fotokopi veya iki kez taranmış sayfa olabilir; incelemede
            </dd>
          </>
        )}
        {ozet.eslesmeyen_sayfalar.length > 0 && (
          <>
            <dt className="font-medium text-amber-900">Hiçbir forma katılmayan sayfalar</dt>
            <dd className="text-slate-800">
              <ul className="space-y-0.5">
                {ozet.eslesmeyen_sayfalar.map((e) => (
                  <li key={e.kaynak_sayfa}>
                    {e.dosya}, {e.dosya_sayfasi}. sayfa: {gerekceMetni(e.gerekce) ?? e.gerekce ?? "nüsha kodu okunamadı"}
                  </li>
                ))}
              </ul>
            </dd>
          </>
        )}
      </dl>
    </section>
  );
}
