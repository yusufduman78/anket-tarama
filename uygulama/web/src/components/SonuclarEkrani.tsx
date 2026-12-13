import { Download, FileSpreadsheet, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { araliklariKisalt, indirmeUrl, sonuclariGetir, type SonuclarYaniti } from "../api";
import { gerekceMetni } from "../gerekceler";

interface Props {
  oturumId: string | null;
}

const DOSYA_ETIKETLERI: Record<string, string> = {
  "katman_a.csv": "Katman A (Alan Bazlı Excel CSV)",
  "katman_b.csv": "Katman B (Form Bazlı Geniş CSV)",
  "katman_a.jsonl": "Katman A (JSONL)",
  "inceleme_kuyrugu.csv": "İnceleme Kuyruğu (CSV)",
};

export function SonuclarEkrani({ oturumId }: Props) {
  const [veri, setVeri] = useState<SonuclarYaniti | null>(null);
  const [yukleniyor, setYukleniyor] = useState<boolean>(false);
  const [hata, setHata] = useState<string | null>(null);
  /** Katman B tablosunda gösterilecek form (#106); null ise hepsi. */
  const [formFiltre, setFormFiltre] = useState<string | null>(null);

  useEffect(() => {
    setFormFiltre(null);
  }, [oturumId]);

  const yukle = useCallback(async () => {
    if (!oturumId) return;
    setYukleniyor(true);
    setHata(null);
    try {
      const sonuc = await sonuclariGetir(oturumId);
      setVeri(sonuc);
    } catch (err) {
      setHata(err instanceof Error ? err.message : "Sonuçlar alınamadı.");
    } finally {
      setYukleniyor(false);
    }
  }, [oturumId]);

  useEffect(() => {
    yukle();
  }, [yukle]);

  /** #118: okuması hatayla biten formlar; diğerleri okunmuş ve dışa aktarılmıştır. */
  const hataliFormlar = veri?.form_ozetleri?.filter((f) => f.okuma_durumu === "hata") ?? [];

  if (!oturumId) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-600">
        Sonuç ve CSV dışa aktarımlarını görmek için önce bir oturum yükleyin veya seçin.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Sonuçlar ve Dışa Aktarım</h2>
          <p className="text-xs text-slate-500">Oturum: {oturumId}</p>
        </div>
        <button
          type="button"
          onClick={yukle}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${yukleniyor ? "animate-spin" : ""}`} aria-hidden="true" />
          Yenile
        </button>
      </div>

      {hata && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {hata}
        </div>
      )}

      {veri && (
        <>
          <div className="grid gap-4 sm:grid-cols-4">
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs font-medium text-slate-500">Toplam Alan</div>
              <div className="mt-1 text-2xl font-bold text-slate-900">{veri.ozet.toplam}</div>
            </div>
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-4">
              <div className="text-xs font-medium text-emerald-700">Otomatik Kabul</div>
              <div className="mt-1 text-2xl font-bold text-emerald-900">{veri.ozet.otomatik_kabul}</div>
            </div>
            <div className="rounded-xl border border-marka-200 bg-marka-50/50 p-4">
              <div className="text-xs font-medium text-marka-700">İnsan Onay / Düzeltme</div>
              <div className="mt-1 text-2xl font-bold text-marka-900">
                {veri.ozet.incelemede_onaylandi + veri.ozet.incelemede_duzeltildi}
              </div>
            </div>
            <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-4">
              <div className="text-xs font-medium text-amber-800">Bekleyen İnceleme</div>
              <div className="mt-1 text-2xl font-bold text-amber-900">{veri.ozet.bekleyen}</div>
            </div>
          </div>

          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-3 flex items-center gap-2">
              <FileSpreadsheet className="h-5 w-5 text-marka-700" aria-hidden="true" />
              <h3 className="text-base font-semibold text-slate-900">Kesinleşen Dosyaları İndir</h3>
            </div>
            <div className="flex flex-wrap gap-2.5">
              {veri.dosyalar.map((dosya) => (
                <a
                  key={dosya}
                  href={indirmeUrl(oturumId, dosya)}
                  download={dosya}
                  className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-slate-50 px-3.5 py-2 text-xs font-semibold text-slate-800 transition hover:border-marka-600 hover:bg-marka-50 hover:text-marka-900"
                >
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                  {DOSYA_ETIKETLERI[dosya] ?? dosya}
                </a>
              ))}
            </div>
          </section>

          {veri.oturum.nusha_ozeti && <NushaPaneli ozet={veri.oturum.nusha_ozeti} />}

          {(veri.form_ozetleri?.length ?? 0) > 1 && (
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <h3 id="form-ozet-baslik" className="mb-3 text-base font-semibold text-slate-900">
                Formlar ({veri.form_ozetleri!.length})
              </h3>
              {hataliFormlar.length > 0 && (
                <p role="alert" className="mb-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
                  {hataliFormlar.length} form okunamadı; bu formlar inceleme kuyruğunda ve indirilen dosyalarda yok. Diğer formlar
                  okundu. Okunamayan dosyaları ayrı bir oturumda yeniden yükleyebilirsiniz.
                </p>
              )}
              <div tabIndex={0} role="region" aria-labelledby="form-ozet-baslik" className="table-wrapper rounded-xl border border-slate-200">
                <table className="data-table w-full text-left text-xs text-slate-800">
                  <thead>
                    <tr>
                      {["Form", "Dosya", "Okuma", "Kabul", "Bekleyen", ""].map((b) => (
                        <th key={b} scope="col" className="whitespace-nowrap border-b border-slate-200 px-3 py-2 font-semibold text-slate-700">
                          {b}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {veri.form_ozetleri!.map((f) => (
                      <tr key={f.form_id} className={formFiltre === f.form_id ? "bg-marka-50" : "hover:bg-slate-50"}>
                        <th scope="row" className="whitespace-nowrap border-b border-slate-100 px-3 py-2 font-semibold text-slate-900">
                          {f.form_id}
                        </th>
                        <td className="whitespace-nowrap border-b border-slate-100 px-3 py-2 text-slate-500">{f.girdi_dosyasi}</td>
                        <td className="border-b border-slate-100 px-3 py-2">
                          {f.okuma_durumu === "hata" ? (
                            <span className="text-rose-700" title={f.okuma_hatasi ?? undefined}>
                              Okuma hatası{f.okuma_hatasi ? `: ${f.okuma_hatasi}` : ""}
                            </span>
                          ) : f.birlesik_form_sayisi > 0 ? (
                            <span className="text-emerald-700">Okundu</span>
                          ) : (
                            <span className="text-rose-700">{gerekceMetni(f.inceleme_gerekcesi) ?? "Okunamadı"}</span>
                          )}
                        </td>
                        <td className="border-b border-slate-100 px-3 py-2 tabular-nums">
                          {f.kabul}/{f.toplam}
                        </td>
                        <td className={`border-b border-slate-100 px-3 py-2 tabular-nums ${f.bekleyen > 0 ? "font-semibold text-amber-800" : ""}`}>
                          {f.bekleyen}
                        </td>
                        <td className="border-b border-slate-100 px-3 py-2 text-right">
                          <button
                            type="button"
                            aria-pressed={formFiltre === f.form_id}
                            onClick={() => setFormFiltre((s) => (s === f.form_id ? null : f.form_id))}
                            className="rounded-md bg-slate-100 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-200"
                          >
                            {formFiltre === f.form_id ? "Tümünü göster" : "Katman B'de göster"}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <h3 id="katman-b-baslik" className="mb-3 text-base font-semibold text-slate-900">
              Katman B Analiz Tablosu (Yalnızca Kabul Edilen Değerler)
              {formFiltre && <span className="ml-2 text-sm font-normal text-slate-500">· yalnız {formFiltre}</span>}
            </h3>
            <div
              tabIndex={0}
              role="region"
              aria-labelledby="katman-b-baslik"
              className="table-wrapper rounded-xl border border-slate-200"
            >
              <table className="data-table w-full text-left text-xs text-slate-800">
                <thead>
                  <tr>
                    {veri.katman_b_sutunlari.map((s) => (
                      <th
                        key={s}
                        scope="col"
                        className="whitespace-nowrap border-b border-r border-slate-200 px-3 py-2 font-semibold text-slate-700"
                      >
                        {s}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {veri.katman_b_satirlari
                    .filter((satir) => formFiltre === null || satir.form_id === formFiltre)
                    .map((satir, idx) => (
                    <tr key={satir.form_id || idx} className="hover:bg-slate-50">
                      {veri.katman_b_sutunlari.map((sutun, sIdx) =>
                        sIdx === 0 ? (
                          <th
                            key={sutun}
                            scope="row"
                            className="whitespace-nowrap border-b border-r border-slate-200 px-3 py-2 font-semibold text-slate-900"
                          >
                            {satir[sutun] ?? ""}
                          </th>
                        ) : (
                          <td
                            key={sutun}
                            className="whitespace-nowrap border-b border-r border-slate-100 px-3 py-2"
                          >
                            {satir[sutun] ?? ""}
                          </td>
                        ),
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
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
        Nüsha denetimi{ozet.beklenen_aralik ? ` · beklenen ${ozet.beklenen_aralik}` : ""}
      </h3>
      {!sorunVar && (
        <p className="text-sm text-emerald-800">
          {ozet.beklenen_aralik
            ? "Beklenen bütün nüshalar tarandı; tekrar eden nüsha veya eşleşmeyen sayfa yok."
            : "Tekrar eden nüsha veya eşleşmeyen sayfa yok. Eksik nüsha denetimi için yüklemede beklenen aralığı girin."}
        </p>
      )}
      <dl className="grid gap-x-4 gap-y-2 text-sm sm:grid-cols-[auto_1fr]">
        {ozet.eksik_nushalar.length > 0 && (
          <>
            <dt className="font-medium text-amber-900">Taranmamış nüshalar ({ozet.eksik_nushalar.length})</dt>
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
