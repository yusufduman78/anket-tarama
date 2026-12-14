import { Download, Loader2, Printer, TriangleAlert } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { baskilariGetir, baskiOlustur, baskiPdfUrl, type BaskiKaydi, type SablonBilgisi } from "../api";

interface Props {
  sablonlar: SablonBilgisi[];
  /** Form tasarlanıp kaydedilince "Bas" ile gelinirse o form seçili açılır. */
  seciliSablonId?: string;
  onSablonSec: (id: string) => void;
}

const EN_FAZLA_ADET = 2000;

function etiket(no: number): string {
  return `N-${String(no).padStart(6, "0")}`;
}

function tarih(utc: string): string {
  const d = new Date(utc);
  return Number.isNaN(d.getTime())
    ? utc
    : d.toLocaleString("tr-TR", { day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function BaskiEkrani({ sablonlar, seciliSablonId, onSablonSec }: Props) {
  const numarali = useMemo(() => sablonlar.filter((s) => s.nusha_kodlu), [sablonlar]);
  const [adetMetni, setAdetMetni] = useState<string>("100");
  const [sonrakiNo, setSonrakiNo] = useState<number | null>(null);
  const [baskilar, setBaskilar] = useState<BaskiKaydi[]>([]);
  const [hazirlaniyor, setHazirlaniyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const [son, setSon] = useState<BaskiKaydi | null>(null);

  const yukle = useCallback(async () => {
    try {
      const v = await baskilariGetir();
      setSonrakiNo(v.sonraki_no);
      setBaskilar(v.baskilar);
    } catch (err) {
      setHata(err instanceof Error ? err.message : "Baskı geçmişi alınamadı.");
    }
  }, []);

  useEffect(() => {
    yukle();
  }, [yukle]);

  const sablon = numarali.find((s) => s.id === (seciliSablonId ?? numarali[0]?.id)) ?? null;
  const adet = Number(adetMetni);
  const adetGecerli = Number.isInteger(adet) && adet >= 1 && adet <= EN_FAZLA_ADET;
  const sayfa = sablon?.toplam_sayfa ?? null;

  const bas = async () => {
    // Baskı hazırlanırken Enter ikinci bir numara aralığı ayırmasın.
    if (!sablon || !adetGecerli || hazirlaniyor) return;
    setHazirlaniyor(true);
    setHata(null);
    setSon(null);
    try {
      const r = await baskiOlustur(sablon.id, adet);
      setSon(r.baski);
      setSonrakiNo(r.sonraki_no);
      setBaskilar((onceki) => [r.baski, ...onceki]);
      toast.success(`${r.baski.ilk_etiket} – ${r.baski.son_etiket} hazır.`);
    } catch (err) {
      setHata(err instanceof Error ? err.message : "Baskı oluşturulamadı.");
    } finally {
      setHazirlaniyor(false);
    }
  };

  if (numarali.length === 0) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-600">
        Basılabilecek numaralı form yok. &quot;Yeni form tasarla&quot; ile bir form oluşturun.
      </div>
    );
  }

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,26rem)_minmax(0,1fr)]">
      <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex items-center gap-2">
          <Printer className="h-5 w-5 text-marka-700" aria-hidden="true" />
          <h3 className="text-base font-semibold text-slate-900">Form bas</h3>
        </div>

        <label className="block text-sm">
          <span className="font-medium text-slate-800">Form</span>
          <select
            value={sablon?.id ?? ""}
            onChange={(e) => {
              setSon(null); // önceki formun indirme bağlantısı kalmasın
              onSablonSec(e.target.value);
            }}
            className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900"
          >
            {!sablon && <option value="" disabled>Form seçin</option>}
            {numarali.map((s) => (
              <option key={s.id} value={s.id}>
                {s.ad}
              </option>
            ))}
          </select>
        </label>

        <label className="block text-sm">
          <span className="font-medium text-slate-800">Kaç kişi?</span>
          <input
            type="number"
            inputMode="numeric"
            min={1}
            max={EN_FAZLA_ADET}
            value={adetMetni}
            onChange={(e) => setAdetMetni(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && bas()}
            aria-invalid={!adetGecerli}
            aria-describedby="adet-ozet"
            className="mt-1 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900 aria-[invalid=true]:border-rose-400"
          />
        </label>

        <p id="adet-ozet" className="rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700">
          {!adetGecerli ? (
            <span className="text-rose-700">1 ile {EN_FAZLA_ADET} arasında bir sayı yazın.</span>
          ) : sonrakiNo === null ? (
            "Numaralar hesaplanıyor…"
          ) : (
            <>
              <span className="font-semibold text-slate-900">
                {etiket(sonrakiNo)} – {etiket(sonrakiNo + adet - 1)}
              </span>{" "}
              numaralı {adet} form{sayfa ? `, ${adet * sayfa} sayfa` : ""}.
            </>
          )}
        </p>

        <button
          type="button"
          onClick={bas}
          disabled={!sablon || !adetGecerli || hazirlaniyor}
          className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-marka-700 px-4 py-2 text-sm font-semibold text-white hover:bg-marka-800 disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          {hazirlaniyor ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Printer className="h-4 w-4" aria-hidden="true" />}
          {hazirlaniyor ? "PDF hazırlanıyor…" : "Baskı PDF'ini oluştur"}
        </button>

        {hata && (
          <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800">
            {hata}
          </p>
        )}

        {son && (
          <div role="status" className="rounded-lg border border-green-300 bg-green-50 px-3 py-2 text-sm text-green-900">
            <p className="font-semibold">
              {son.ilk_etiket} – {son.son_etiket} hazır ({son.sayfa_sayisi} sayfa).
            </p>
            <a className="mt-1 inline-flex items-center gap-1 font-semibold underline" href={baskiPdfUrl(son.id)} download={son.dosya}>
              <Download className="h-4 w-4" aria-hidden="true" /> PDF'i indir
            </a>
          </div>
        )}

        <p className="flex gap-2 text-xs text-slate-600">
          <TriangleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" aria-hidden="true" />
          Her kâğıdın numarası farklıdır. Formları bu PDF'ten basın, fotokopiyle çoğaltmayın: aynı numaralı iki kâğıt
          okumada ayrılamaz.
        </p>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <h3 id="baski-gecmisi" className="mb-3 text-base font-semibold text-slate-900">
          Önceki baskılar
        </h3>
        {baskilar.length === 0 ? (
          <p className="text-sm text-slate-600">Henüz baskı yok. İlk baskı {etiket(sonrakiNo ?? 1)} numarasından başlar.</p>
        ) : (
          <div tabIndex={0} role="region" aria-labelledby="baski-gecmisi" className="table-wrapper overflow-x-auto rounded-xl border border-slate-200">
            <table className="data-table w-full text-left text-sm text-slate-800">
              <thead>
                <tr>
                  <th scope="col" className="border-b border-slate-200 px-3 py-2 font-semibold text-slate-700">Numaralar</th>
                  <th scope="col" className="border-b border-slate-200 px-3 py-2 font-semibold text-slate-700">Form</th>
                  <th scope="col" className="border-b border-slate-200 px-3 py-2 text-right font-semibold text-slate-700">Adet</th>
                  <th scope="col" className="border-b border-slate-200 px-3 py-2 font-semibold text-slate-700">Tarih</th>
                  <th scope="col" className="border-b border-slate-200 px-3 py-2">
                    <span className="sr-only">İndir</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {baskilar.map((b) => (
                  <tr key={b.id} className="hover:bg-slate-50">
                    <th scope="row" className="whitespace-nowrap border-b border-slate-100 px-3 py-2 font-semibold text-slate-900">
                      {b.ilk_etiket} – {b.son_etiket}
                    </th>
                    <td className="whitespace-nowrap border-b border-slate-100 px-3 py-2">{b.sablon_surumu}</td>
                    <td className="border-b border-slate-100 px-3 py-2 text-right tabular-nums">{b.adet}</td>
                    <td className="whitespace-nowrap border-b border-slate-100 px-3 py-2 text-slate-600">{tarih(b.olusturma_utc)}</td>
                    <td className="whitespace-nowrap border-b border-slate-100 px-3 py-2 text-right">
                      <a
                        href={baskiPdfUrl(b.id)}
                        download={b.dosya}
                        className="inline-flex items-center gap-1 text-xs font-semibold text-marka-800 underline"
                      >
                        <Download className="h-3.5 w-3.5" aria-hidden="true" /> PDF
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
