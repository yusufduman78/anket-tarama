import { CircleAlert, FileUp, Loader2, Trash2, Upload, X } from "lucide-react";
import { type DragEvent, type FormEvent, useEffect, useRef, useState } from "react";
import {
  type ElYazisiDurum,
  type OturumMeta,
  elYazisiDurumuGetir,
  okumaBitmedi,
  oturumEtiketi,
  taramaOku,
} from "../api";
import { Logo } from "./Logo";
import { OkumaIlerlemesi } from "./OkumaIlerlemesi";

interface Props {
  oturumlar: OturumMeta[];
  aktifOturumId: string | null;
  onOturumSec: (oturumId: string) => void;
  onYeniOturum: (oturum: OturumMeta) => void;
  onOturumSil: (oturumId: string) => Promise<void> | void;
}

const KABUL_EDILEN = ".pdf,application/pdf,.png,.jpg,.jpeg";
const tarihBicimi = new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });

function boyutYaz(bayt: number): string {
  return bayt >= 1e6 ? `${(bayt / 1e6).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(bayt / 1e3))} KB`;
}

function taramaAltYazisi(o: OturumMeta): string {
  const zaman = new Date(o.olusturma_zamani_utc);
  const tarih = Number.isNaN(zaman.getTime()) ? "" : tarihBicimi.format(zaman);
  const n = o.form_sayisi ?? 1;
  return [tarih, n > 0 ? `${n} form` : null].filter(Boolean).join(" · ");
}

/** Nüsha kodlu taramada formlar okuma bitince belli olur; o zamana kadar genel ad. */
function taramaAdi(o: OturumMeta): string {
  return o.okuma_durumu === "okunuyor" && !o.form_sayisi ? "Yeni tarama" : oturumEtiketi(o);
}

/**
 * Tara ekranı (#103): kullanıcı yalnız taramayı bırakır ve "Oku"ya basar.
 * Şablon taramadaki koddan, eksik kâğıtlar baskı kaydından, el yazısı tercihleri Ayarlar'dan gelir.
 */
export function YuklemeEkrani({ oturumlar, aktifOturumId, onOturumSec, onYeniOturum, onOturumSil }: Props) {
  const [dosyalar, setDosyalar] = useState<File[]>([]);
  const [surukleniyor, setSurukleniyor] = useState(false);
  const [elDurum, setElDurum] = useState<ElYazisiDurum | null>(null);
  const [yukleniyor, setYukleniyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const [bilgi, setBilgi] = useState<string | null>(null);
  const [sonOkumaId, setSonOkumaId] = useState<string | null>(null);
  const dosyaGirdisi = useRef<HTMLInputElement>(null);

  const sonOkuma = oturumlar.find((o) => o.oturum_id === sonOkumaId) ?? null;
  const okumaSuruyor = sonOkuma?.okuma_durumu === "okunuyor";

  useEffect(() => {
    let aktif = true;
    let zamanlayici: number | undefined;
    let deneme = 0;
    const sor = () =>
      elYazisiDurumuGetir()
        .then((d) => {
          if (!aktif) return;
          setElDurum(d);
          // Sunucu kapalı Ollama'yı kendisi başlatır; hazır olunca uyarı kendiliğinden kalkar.
          if (!d.ollama_erisilebilir && d.ollama_baslatiliyor && deneme++ < 15) {
            zamanlayici = window.setTimeout(sor, 2000);
          }
        })
        .catch(() => {
          // Durum ucu yanıt vermezse uyarı gösterilmez; sunucu okurken yine Ollama'yı dener.
        });
    sor();
    return () => {
      aktif = false;
      window.clearTimeout(zamanlayici);
    };
  }, []);

  const kuruluMu = (ad: string) => {
    const kurulu = elDurum?.kurulu_modeller ?? [];
    return kurulu.includes(ad) || (!ad.includes(":") && kurulu.includes(`${ad}:latest`));
  };
  const ayar = elDurum?.ayarlar;
  const motor = ayar?.el_yazisi_motoru ?? "hibrit";
  const gerekenModeller = !elDurum
    ? []
    : motor === "hibrit"
      ? [ayar?.kisa_model ?? elDurum.varsayilan_kisa_model, ayar?.acik_model ?? elDurum.varsayilan_acik_model]
      : motor === "ollama"
        ? [ayar?.kisa_model ?? elDurum.varsayilan_kisa_model]
        : [];
  // El yazısı Ayarlar'da kapatıldıysa uyarı yok; bu kullanıcının seçimi.
  const motorUyarisi = !elDurum || motor === "kirpma" || (!elDurum.ollama_erisilebilir && elDurum.ollama_baslatiliyor)
    ? null
    : !elDurum.ollama_erisilebilir
      ? "El yazısı okuyucu kapalı. El yazılı alanları incelemede siz gireceksiniz."
      : !gerekenModeller.every(kuruluMu)
        ? "El yazısı modelleri eksik. Ayarlar'da kurulum komutunu görebilirsiniz."
        : null;

  function dosyaEkle(yeni: FileList | File[] | null) {
    if (!yeni) return;
    const liste = Array.from(yeni).filter((f) => /\.(pdf|png|jpe?g)$/i.test(f.name));
    if (liste.length === 0) {
      setHata("Yalnız PDF ya da resim (PNG, JPG) bırakabilirsiniz.");
      return;
    }
    setHata(null);
    setBilgi(null);
    setDosyalar((once) => {
      const adlar = new Set(once.map((f) => `${f.name}:${f.size}`));
      return [...once, ...liste.filter((f) => !adlar.has(`${f.name}:${f.size}`))];
    });
  }

  function birak(e: DragEvent) {
    e.preventDefault();
    setSurukleniyor(false);
    dosyaEkle(e.dataTransfer.files);
  }

  async function oku(e: FormEvent) {
    e.preventDefault();
    if (dosyalar.length === 0) {
      setHata("Önce taranmış formları bırakın.");
      return;
    }
    setHata(null);
    setBilgi(null);
    setYukleniyor(true);
    try {
      const veri = new FormData();
      for (const dosya of dosyalar) veri.append("pdf", dosya);
      // Motor ve modeller Ayarlar'dan gelir; sunucu Ollama'ya ulaşamazsa motorsuz okur (karar 0004).
      veri.append("ayarlari_kullan", "true");
      const sonuc = await taramaOku(veri);
      const oturum: OturumMeta = { ...sonuc.oturum, ozet: sonuc.ozet ?? undefined };
      if (sonuc.ozet) {
        setBilgi(
          sonuc.ozet.bekleyen > 0
            ? `${oturum.form_sayisi ?? 1} form okundu. ${sonuc.ozet.bekleyen} alan incelemenizi bekliyor.`
            : `${oturum.form_sayisi ?? 1} form okundu. İncelenecek alan yok.`,
        );
      }
      setSonOkumaId(oturum.oturum_id);
      setDosyalar([]);
      onYeniOturum(oturum);
    } catch (err) {
      setHata(err instanceof Error ? err.message : "Tarama okunamadı.");
    } finally {
      setYukleniyor(false);
    }
  }

  const toplamBoyut = dosyalar.reduce((t, f) => t + f.size, 0);

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      <section className="rounded-2xl border border-border bg-card p-6 shadow-xs lg:col-span-7">
        <h2 className="mb-4 text-lg font-semibold text-foreground">Tara</h2>

        <form onSubmit={oku} className="space-y-4">
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setSurukleniyor(true);
            }}
            onDragLeave={() => setSurukleniyor(false)}
            onDrop={birak}
            className={`flex flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed px-6 py-10 text-center transition ${
              surukleniyor ? "border-vurgu bg-vurgu-zemin" : "border-input bg-accent/40"
            }`}
          >
            <Logo taraniyor={yukleniyor || okumaSuruyor} className="size-14" />
            <p className="text-base font-medium text-foreground">Taranmış formları buraya bırakın</p>
            <button
              type="button"
              onClick={() => dosyaGirdisi.current?.click()}
              className="inline-flex items-center gap-2 rounded-lg border border-input bg-card px-3.5 py-2 text-sm font-medium text-primary transition hover:bg-accent"
            >
              <Upload className="h-4 w-4" aria-hidden="true" />
              Dosya seç
            </button>
            <input
              ref={dosyaGirdisi}
              id="tarama-pdf"
              type="file"
              multiple
              accept={KABUL_EDILEN}
              aria-label="Taranmış form dosyaları"
              onChange={(e) => {
                dosyaEkle(e.target.files);
                e.target.value = "";
              }}
              className="sr-only"
            />
          </div>

          {dosyalar.length > 0 && (
            <div className="rounded-lg border border-border bg-card">
              <div className="flex items-center justify-between px-3.5 py-2 text-sm">
                <span className="font-medium text-foreground">
                  {dosyalar.length} dosya · {boyutYaz(toplamBoyut)}
                </span>
                <button
                  type="button"
                  onClick={() => setDosyalar([])}
                  className="text-xs font-medium text-muted-foreground hover:text-foreground"
                >
                  Temizle
                </button>
              </div>
              <ul className="max-h-40 divide-y divide-border overflow-y-auto border-t border-border text-sm">
                {dosyalar.map((f) => (
                  <li key={`${f.name}:${f.size}`} className="flex items-center justify-between gap-2 px-3.5 py-1.5">
                    <span className="truncate text-foreground">{f.name}</span>
                    <button
                      type="button"
                      aria-label={`${f.name} dosyasını çıkar`}
                      onClick={() => setDosyalar((l) => l.filter((x) => x !== f))}
                      className="shrink-0 rounded p-1 text-muted-foreground hover:bg-accent hover:text-foreground"
                    >
                      <X className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {motorUyarisi && (
            <p role="status" className="flex items-start gap-2 text-sm text-uyari">
              <CircleAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              {motorUyarisi}
            </p>
          )}
          {hata && (
            <div role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 px-3.5 py-2.5 text-sm text-destructive">
              {hata}
            </div>
          )}
          {bilgi && (
            <div role="status" className="rounded-lg border border-basari/30 bg-basari/10 px-3.5 py-2.5 text-sm text-basari">
              {bilgi}
            </div>
          )}
          {sonOkuma && okumaSuruyor && (
            <div role="status" className="rounded-lg border border-border bg-muted/40 px-3.5 py-3">
              <p className="mb-2 text-sm font-medium text-foreground">Okunuyor</p>
              <OkumaIlerlemesi ilerleme={sonOkuma.ilerleme} />
            </div>
          )}

          <button
            type="submit"
            disabled={yukleniyor}
            className="inline-flex items-center gap-2 rounded-lg bg-primary px-5 py-2.5 text-sm font-semibold text-primary-foreground shadow-xs transition hover:bg-primary/90 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {yukleniyor ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <FileUp className="h-4 w-4" aria-hidden="true" />
            )}
            {yukleniyor ? "Yükleniyor" : "Oku"}
          </button>
        </form>
      </section>

      <aside className="rounded-2xl border border-border bg-card p-6 shadow-xs lg:col-span-5">
        <h2 className="mb-4 text-lg font-semibold text-foreground">Son taramalar</h2>

        {oturumlar.length === 0 ? (
          <p className="rounded-xl border border-dashed border-border bg-accent/40 p-6 text-center text-sm text-muted-foreground">
            Henüz tarama yok.
          </p>
        ) : (
          <ul className="space-y-2.5">
            {oturumlar.map((o) => {
              const secili = o.oturum_id === aktifOturumId;
              return (
                <li
                  key={o.oturum_id}
                  className={`flex items-start gap-2 rounded-xl border p-3.5 transition ${
                    secili ? "border-primary bg-accent ring-2 ring-primary/15" : "border-border bg-card hover:bg-accent/50"
                  }`}
                >
                  <button type="button" onClick={() => onOturumSec(o.oturum_id)} className="min-w-0 flex-1 text-left">
                    <span className="font-semibold text-foreground">{taramaAdi(o)}</span>
                    <div className="mt-0.5 truncate text-xs text-muted-foreground">{taramaAltYazisi(o)}</div>
                    {o.okuma_durumu === "okunuyor" && (
                      <div className="mt-2">
                        <OkumaIlerlemesi ilerleme={o.ilerleme} kucuk />
                      </div>
                    )}
                    {okumaBitmedi(o) && o.okuma_durumu !== "okunuyor" && (
                      <div className="mt-2 flex items-start gap-1.5 text-xs text-destructive">
                        <CircleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        <span>{o.okuma_hatasi ?? "Okuma tamamlanamadı."}</span>
                      </div>
                    )}
                    {o.ozet && (
                      <div className="mt-2 flex flex-wrap gap-2 text-xs">
                        <span className="rounded bg-basari/10 px-2 py-0.5 font-medium text-basari">
                          Hazır: {o.ozet.otomatik_kabul + o.ozet.incelemede_onaylandi + o.ozet.incelemede_duzeltildi}
                        </span>
                        {o.ozet.bekleyen > 0 && (
                          <span className="rounded bg-vurgu-zemin px-2 py-0.5 font-medium text-vurgu-yazi">
                            İncelenecek: {o.ozet.bekleyen}
                          </span>
                        )}
                      </div>
                    )}
                  </button>
                  <button
                    type="button"
                    aria-label={`Taramayı sil: ${taramaAdi(o)}`}
                    title="Taramayı sil"
                    onClick={() => onOturumSil(o.oturum_id)}
                    className="shrink-0 rounded-lg p-1.5 text-muted-foreground transition hover:bg-destructive/10 hover:text-destructive"
                  >
                    <Trash2 className="h-4 w-4" aria-hidden="true" />
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </aside>
    </div>
  );
}
