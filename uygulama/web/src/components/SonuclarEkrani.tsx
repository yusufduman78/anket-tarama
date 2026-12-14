import { ArrowDown, ArrowUp, ArrowUpDown, CircleAlert, CircleCheck, Download, FileSpreadsheet, Loader2, Search } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { araliklariKisalt, excelUrl, type FormOzeti, indirmeUrl, sonuclariGetir, type SonuclarYaniti } from "../api";
import { gerekceMetni } from "../gerekceler";
import { cn } from "../lib/utils";
import { SonucOzeti } from "./sonuclar/SonucOzeti";
import { Button } from "./ui/button";
import { Input } from "./ui/input";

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

type Durum = "tamam" | "incelemede" | "okunamadi";
type DurumFiltresi = "tum" | Durum;
const DURUM_SIRASI: Record<Durum, number> = { okunamadi: 0, incelemede: 1, tamam: 2 };
const DURUM_ADI: Record<DurumFiltresi, string> = { tum: "Tümü", tamam: "Tamam", incelemede: "İncelemede", okunamadi: "Okunamadı" };

function durumOf(f: FormOzeti | undefined): Durum {
  if (f && (f.okuma_durumu === "hata" || f.birlesik_form_sayisi === 0)) return "okunamadi";
  if (f && f.bekleyen > 0) return "incelemede";
  return "tamam";
}

const karsilastir = new Intl.Collator("tr", { numeric: true, sensitivity: "base" }).compare;

interface Siralama {
  kod: string; // "form_id", "durum" ya da soru kodu
  yon: 1 | -1;
}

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
  const [siralama, setSiralama] = useState<Siralama | null>(null);
  const [arama, setArama] = useState("");
  const [durumFiltresi, setDurumFiltresi] = useState<DurumFiltresi>("tum");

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
    setSiralama(null);
    setArama("");
    setDurumFiltresi("tum");
    yukle();
  }, [yukle]);

  // Tablo satırları: okunan formlar ve (dışa aktarımda olmayan) okunamayanlar, durumlarıyla.
  const tum = useMemo(() => {
    if (!veri) return [];
    const formBul = new Map((veri.form_ozetleri ?? []).map((f) => [f.form_id, f]));
    const satirlar = veri.tablo_satirlari ?? veri.katman_b_satirlari;
    const tablodakiler = new Set(satirlar.map((s) => s.form_id));
    return [
      ...satirlar.map((deger) => ({ form_id: deger.form_id, deger, form: formBul.get(deger.form_id), okundu: true })),
      ...(veri.form_ozetleri ?? [])
        .filter((f) => !tablodakiler.has(f.form_id))
        .map((f) => ({ form_id: f.form_id, deger: {} as Record<string, string>, form: f, okundu: false })),
    ].map((x) => ({ ...x, durum: durumOf(x.form) }));
  }, [veri]);

  const gosterilen = useMemo(() => {
    const aranan = arama.trim().toLocaleLowerCase("tr");
    const liste = tum.filter(
      (x) =>
        (durumFiltresi === "tum" || x.durum === durumFiltresi) &&
        (!aranan ||
          x.form_id.toLocaleLowerCase("tr").includes(aranan) ||
          Object.values(x.deger).some((d) => d && d.toLocaleLowerCase("tr").includes(aranan))),
    );
    if (!siralama) return liste;
    const { kod, yon } = siralama;
    return [...liste].sort((a, b) => {
      if (kod === "durum") return (DURUM_SIRASI[a.durum] - DURUM_SIRASI[b.durum]) * yon || karsilastir(a.form_id, b.form_id);
      const da = kod === "form_id" ? a.form_id : a.deger[kod] ?? "";
      const db = kod === "form_id" ? b.form_id : b.deger[kod] ?? "";
      // Boş hücreler yöne bakmadan sonda.
      if (!da || !db) return !da === !db ? 0 : da ? -1 : 1;
      return karsilastir(da, db) * yon;
    });
  }, [tum, arama, durumFiltresi, siralama]);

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
  const sutunlar = (veri.tablo_sutunlari ?? veri.katman_b_sutunlari.map((k) => ({ kod: k, ad: k, metin: k }))).filter(
    (s) => s.kod !== "form_id",
  );
  const satirlar = veri.tablo_satirlari ?? veri.katman_b_satirlari;
  // Okunamayan formlar dışa aktarımda yok; tabloda durumlarıyla yine görünürler.
  const excelDisindaKalan = tum.filter((x) => !x.okundu).length;
  const durumSayisi = (d: Durum) => tum.filter((x) => x.durum === d).length;
  const filtreli = durumFiltresi !== "tum" || arama.trim() !== "";
  const sirala = (kod: string) =>
    setSiralama((o) => (o?.kod !== kod ? { kod, yon: 1 } : o.yon === 1 ? { kod, yon: -1 } : null));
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

      <SonucOzeti
        sutunlar={sutunlar}
        satirlar={gosterilen.filter((x) => x.okundu).map((x) => x.deger)}
        bekleyenler={veri.bekleyen_alanlar ?? {}}
      />

      <section className="rounded-2xl border border-border bg-card p-5 shadow-xs" aria-labelledby="yanit-baslik">
        <div className="mb-3 flex flex-wrap items-center gap-3">
          <h3 id="yanit-baslik" className="text-base font-semibold">
            Yanıtlar
          </h3>
          <div className="relative ml-auto w-full sm:w-64">
            <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
            <Input
              type="search"
              value={arama}
              onChange={(e) => setArama(e.target.value)}
              placeholder="Tabloda ara"
              aria-label="Tabloda ara"
              className="pl-8"
            />
          </div>
        </div>
        <div className="mb-3 flex flex-wrap items-center gap-2 text-sm" role="group" aria-label="Duruma göre göster">
          {(["tum", "tamam", "incelemede", "okunamadi"] as const).map((d) => {
            const sayi = d === "tum" ? tum.length : durumSayisi(d);
            if (d !== "tum" && sayi === 0) return null;
            return (
              <Button
                key={d}
                size="sm"
                variant={durumFiltresi === d ? "default" : "outline"}
                aria-pressed={durumFiltresi === d}
                onClick={() => setDurumFiltresi(d)}
              >
                {DURUM_ADI[d]} <span className="tabular-nums opacity-70">{sayi}</span>
              </Button>
            );
          })}
          <span role="status" className="ml-auto text-xs text-muted-foreground">
            {filtreli ? `${gosterilen.length} / ${tum.length} form gösteriliyor` : ""}
          </span>
          {filtreli && (
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                setArama("");
                setDurumFiltresi("tum");
              }}
            >
              Filtreyi temizle
            </Button>
          )}
        </div>
        <div tabIndex={0} role="region" aria-labelledby="yanit-baslik" className="table-wrapper rounded-xl border border-border">
          <table className="data-table w-full text-left text-xs">
            <thead>
              <tr>
                <SiraliBaslik kod="form_id" ad="Form" siralama={siralama} onSirala={sirala} className="sticky left-0 z-10 bg-card" />
                <SiraliBaslik kod="durum" ad="Durum" siralama={siralama} onSirala={sirala} />
                {sutunlar.map((s) => (
                  <SiraliBaslik key={s.kod} kod={s.kod} ad={s.ad} metin={s.metin} siralama={siralama} onSirala={sirala} />
                ))}
              </tr>
            </thead>
            <tbody>
              {gosterilen.map((x, i) =>
                x.okundu ? (
                  <tr key={x.form_id || i} className="hover:bg-accent/50">
                    <th scope="row" className="sticky left-0 whitespace-nowrap border-b border-border bg-card px-3 py-2 font-semibold">
                      {x.form_id}
                    </th>
                    <td className="whitespace-nowrap border-b border-border px-3 py-2">
                      <FormDurumu f={x.form} />
                    </td>
                    {sutunlar.map((s) => (
                      <td key={s.kod} className={cn("whitespace-nowrap border-b border-border px-3 py-2", !x.deger[s.kod] && "bg-muted/40")}>
                        {x.deger[s.kod] ?? ""}
                      </td>
                    ))}
                  </tr>
                ) : (
                  <tr key={x.form_id}>
                    <th scope="row" className="sticky left-0 whitespace-nowrap border-b border-border bg-card px-3 py-2 font-semibold">
                      {x.form_id}
                    </th>
                    <td className="whitespace-nowrap border-b border-border px-3 py-2">
                      <FormDurumu f={x.form} />
                    </td>
                    <td colSpan={sutunlar.length} className="border-b border-border px-3 py-2 text-muted-foreground">
                      {x.form?.girdi_dosyasi}
                    </td>
                  </tr>
                ),
              )}
              {gosterilen.length === 0 && (
                <tr>
                  <td colSpan={sutunlar.length + 2} className="px-3 py-6 text-center text-sm text-muted-foreground">
                    Bu filtreye uyan form yok.
                  </td>
                </tr>
              )}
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

function SiraliBaslik({
  kod,
  ad,
  metin,
  siralama,
  onSirala,
  className,
}: {
  kod: string;
  ad: string;
  metin?: string;
  siralama: Siralama | null;
  onSirala: (kod: string) => void;
  className?: string;
}) {
  const aktif = siralama?.kod === kod ? siralama.yon : 0;
  const Ok = aktif === 1 ? ArrowUp : aktif === -1 ? ArrowDown : ArrowUpDown;
  return (
    <th
      scope="col"
      aria-sort={aktif === 1 ? "ascending" : aktif === -1 ? "descending" : "none"}
      className={cn("whitespace-nowrap border-b border-border p-0 font-semibold", className)}
    >
      <button
        type="button"
        title={metin && metin !== ad ? metin : undefined}
        onClick={() => onSirala(kod)}
        className="flex w-full items-center gap-1 px-3 py-2 text-left hover:bg-accent/50 focus-visible:outline-2 focus-visible:outline-ring"
      >
        {ad}
        <Ok className={cn("size-3 shrink-0", aktif ? "text-foreground" : "text-muted-foreground/50")} aria-hidden="true" />
      </button>
    </th>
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
