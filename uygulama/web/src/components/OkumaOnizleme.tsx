import { ChevronLeft, ChevronRight, Loader2, Maximize, ZoomIn, ZoomOut } from "lucide-react";
import { type KeyboardEvent, useEffect, useMemo, useRef, useState } from "react";
import { TransformComponent, TransformWrapper } from "react-zoom-pan-pinch";
import {
  type AlanSinifi,
  type OnizlemeAlani,
  type OnizlemeSayfasi,
  type OnizlemeVerisi,
  onizlemeGetir,
  type OturumMeta,
} from "../api";
import { gerekceMetni } from "../gerekceler";
import { FormOkunmadi } from "./FormOkunmadi";

interface Props {
  oturumId: string | null;
  onIncelemeyeGit: () => void;
  onYenidenOkundu: (eskiOturumId: string, yeni: OturumMeta) => void;
}

// Renk tek başına anlam taşımasın diye inceleme kesikli, hata noktalı çizilir.
const SINIFLAR: Record<AlanSinifi, { ad: string; renk: string; cizgi?: string; rozet: string }> = {
  kabul: { ad: "Kabul edildi", renk: "#15803d", rozet: "bg-green-50 text-green-800 border-green-200" },
  inceleme: { ad: "İncelenecek", renk: "#d97706", cizgi: "10 5", rozet: "bg-amber-50 text-amber-900 border-amber-200" },
  hata: { ad: "Hizalanamadı", renk: "#dc2626", cizgi: "3 4", rozet: "bg-rose-50 text-rose-800 border-rose-200" },
};

const yuzde = (o: number) => `%${(o * 100).toLocaleString("tr-TR", { maximumFractionDigits: 1 })}`;

export function OkumaOnizleme({ oturumId, onIncelemeyeGit, onYenidenOkundu }: Props) {
  const [veri, setVeri] = useState<OnizlemeVerisi | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [sayfaIdx, setSayfaIdx] = useState(0);
  const [seciliKod, setSeciliKod] = useState<string | null>(null);
  /** Çok formlu oturumda önizlenen form (#106); null ise ilk form. */
  const [formId, setFormId] = useState<string | null>(null);

  useEffect(() => {
    setFormId(null);
  }, [oturumId]);

  useEffect(() => {
    setVeri(null);
    setHata(null);
    setSayfaIdx(0);
    setSeciliKod(null);
    if (!oturumId) return;
    const iptal = new AbortController();
    onizlemeGetir(oturumId, iptal.signal, formId)
      .then(setVeri)
      .catch((err: unknown) => {
        if (!iptal.signal.aborted) setHata(err instanceof Error ? err.message : "Önizleme yüklenemedi.");
      });
    return () => iptal.abort();
  }, [oturumId, formId]);

  // Aynı form sayfası iki kez taranmışsa alan kodu tekrarlanır; sıra sayfayla birlikte tutulur.
  const bekleyenler = useMemo(
    () =>
      (veri?.sayfalar ?? []).flatMap((s, idx) =>
        s.alanlar.filter((a) => a.sinif !== "kabul").map((a) => ({ idx, kod: a.alan_kodu })),
      ),
    [veri],
  );

  if (!oturumId) {
    return (
      <p className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-600">
        Önce <strong>Tarama Yükle</strong> sekmesinden bir form okuyun ya da oturum seçin.
      </p>
    );
  }
  if (hata) {
    return (
      <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
        Önizleme hazırlanamadı: {hata}
      </p>
    );
  }
  if (!veri) {
    return (
      <p role="status" className="flex items-center justify-center gap-2 p-12 text-sm text-slate-600">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> Sayfalar hazırlanıyor…
      </p>
    );
  }

  const sayfa = veri.sayfalar[sayfaIdx];
  const secili = sayfa?.alanlar.find((a) => a.alan_kodu === seciliKod) ?? null;

  const bekleyeneGit = (yon: 1 | -1) => {
    if (!bekleyenler.length) return;
    const simdi = bekleyenler.findIndex((b) => b.idx === sayfaIdx && b.kod === seciliKod);
    const hedef =
      simdi === -1
        ? bekleyenler[yon === 1 ? 0 : bekleyenler.length - 1]
        : bekleyenler[(simdi + yon + bekleyenler.length) % bekleyenler.length];
    setSayfaIdx(hedef.idx);
    setSeciliKod(hedef.kod);
  };

  const formlar = veri.formlar ?? [];
  const formSira = veri.form_id ? formlar.indexOf(veri.form_id) : 0;

  return (
    <div className="space-y-4">
      {formlar.length > 1 && (
        <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm">
          <label htmlFor="onizleme-form" className="font-medium text-slate-700">
            Form
          </label>
          <select
            id="onizleme-form"
            value={veri.form_id ?? ""}
            onChange={(e) => setFormId(e.target.value)}
            className="h-8 min-w-48 rounded-md border border-slate-300 bg-white px-2 text-sm"
          >
            {formlar.map((f) => (
              <option key={f} value={f}>
                {f}
              </option>
            ))}
          </select>
          <span className="text-xs text-slate-500">
            {formSira + 1}/{formlar.length}
          </span>
          <button
            type="button"
            disabled={formSira <= 0}
            onClick={() => setFormId(formlar[formSira - 1])}
            className="rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-200 disabled:opacity-40"
          >
            Önceki form
          </button>
          <button
            type="button"
            disabled={formSira >= formlar.length - 1}
            onClick={() => setFormId(formlar[formSira + 1])}
            className="rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-200 disabled:opacity-40"
          >
            Sonraki form
          </button>
        </div>
      )}
      {!veri.form_okundu && (
        <FormOkunmadi
          key={`${oturumId}-${veri.form_id ?? ""}`}
          oturumId={oturumId}
          gerekce={veri.inceleme_gerekcesi}
          onYenidenOkundu={onYenidenOkundu}
          cokFormlu={formlar.length > 1}
        />
      )}
      {veri.form_okundu && veri.eksik_sayfalar.length > 0 && (
        <div role="alert" className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          Taramada {veri.eksik_sayfalar.join(", ")}. sayfa yok; {veri.gosterilemeyen_alanlar.length} alan gösterilemiyor.
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3">
        <div className="flex flex-wrap gap-2" role="group" aria-label="Taranan sayfalar">
          {veri.sayfalar.map((s, idx) => (
            <button
              key={s.sira}
              type="button"
              aria-pressed={idx === sayfaIdx}
              onClick={() => {
                setSayfaIdx(idx);
                setSeciliKod(null);
              }}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                idx === sayfaIdx ? "bg-marka-700 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {s.hizalandi ? `Sayfa ${s.sayfa_no}` : `${s.sira}. tarama · okunamadı`}
            </button>
          ))}
        </div>
        <ul className="flex flex-wrap gap-4 text-xs text-slate-700" aria-label="Renklerin anlamı">
          {(Object.keys(SINIFLAR) as AlanSinifi[]).map((k) => (
            <li key={k} className="flex items-center gap-1.5">
              <svg width="22" height="12" aria-hidden="true">
                <rect x="1.5" y="1.5" width="19" height="9" fill="none" stroke={SINIFLAR[k].renk} strokeWidth="2.5" strokeDasharray={k === "kabul" ? undefined : k === "inceleme" ? "5 3" : "2 2"} />
              </svg>
              {SINIFLAR[k].ad}: <strong>{veri.ozet[k]}</strong>
            </li>
          ))}
        </ul>
        <div className="flex items-center gap-1">
          <button type="button" disabled={!bekleyenler.length} onClick={() => bekleyeneGit(-1)} className="rounded-lg border border-slate-300 p-1.5 text-slate-700 hover:bg-slate-50 disabled:opacity-40" aria-label="Önceki incelenecek alan">
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
          </button>
          <button type="button" disabled={!bekleyenler.length} onClick={() => bekleyeneGit(1)} className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40">
            Sonraki incelenecek <ChevronRight className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </div>

      <div className="grid items-start gap-4 lg:grid-cols-12">
        {sayfa && <SayfaGorunumu key={sayfa.sira} sayfa={sayfa} seciliKod={seciliKod} onSec={setSeciliKod} />}
        <aside className="rounded-2xl border border-slate-200 bg-white p-5 lg:sticky lg:top-4 lg:col-span-4" aria-live="polite" aria-label="Seçili alan">
          {secili ? (
            <AlanAyrintisi alan={secili} esikler={veri.esikler} onIncelemeyeGit={onIncelemeyeGit} />
          ) : (
            <p className="text-sm text-slate-600">
              {sayfa?.hizalandi
                ? "Ölçülen değerleri görmek için sayfada bir soruya tıklayın."
                : `Bu sayfa okunamadı. ${gerekceMetni(sayfa?.gerekce ?? null) ?? ""}`}
            </p>
          )}
        </aside>
      </div>
    </div>
  );
}

function SayfaGorunumu({ sayfa, seciliKod, onSec }: { sayfa: OnizlemeSayfasi; seciliKod: string | null; onSec: (kod: string) => void }) {
  const { genislik: w, yukseklik: h } = sayfa;
  const katman = useRef<SVGSVGElement>(null);
  useEffect(() => {
    if (seciliKod) katman.current?.querySelector('[aria-pressed="true"]')?.scrollIntoView({ block: "nearest" });
  }, [seciliKod]);
  const tus = (e: KeyboardEvent, kod: string) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      onSec(kod);
    }
  };
  return (
    <div className={`overflow-hidden rounded-2xl border bg-slate-200 lg:col-span-8 ${sayfa.hizalandi ? "border-slate-200" : "border-4 border-rose-600"}`}>
      <TransformWrapper minScale={1} maxScale={6} doubleClick={{ disabled: true }} wheel={{ activationKeys: ["Control"] }}>
        {({ zoomIn, zoomOut, resetTransform }) => (
          <>
            <div className="flex items-center gap-1 border-b border-slate-300 bg-white px-3 py-2 text-slate-700">
              <button type="button" onClick={() => zoomIn()} aria-label="Yakınlaştır" className="rounded-lg p-1.5 hover:bg-slate-100"><ZoomIn className="h-4 w-4" aria-hidden="true" /></button>
              <button type="button" onClick={() => zoomOut()} aria-label="Uzaklaştır" className="rounded-lg p-1.5 hover:bg-slate-100"><ZoomOut className="h-4 w-4" aria-hidden="true" /></button>
              <button type="button" onClick={() => resetTransform()} aria-label="Sayfaya sığdır" className="rounded-lg p-1.5 hover:bg-slate-100"><Maximize className="h-4 w-4" aria-hidden="true" /></button>
              <span className="ml-2 text-xs text-slate-500">Ctrl + tekerlek yakınlaştırır, sürükleyerek gezdirin.</span>
              {sayfa.ters_cevrildi && <span className="ml-auto text-xs font-medium text-slate-600">Ters taranmıştı, çevrildi</span>}
            </div>
            <TransformComponent wrapperStyle={{ width: "100%" }} contentStyle={{ width: "100%" }}>
              <div className="relative w-full">
                <img src={sayfa.goruntu_url} width={w} height={h} alt={sayfa.hizalandi ? `Form sayfası ${sayfa.sayfa_no}` : `${sayfa.sira}. taranan sayfa, okunamadı`} className="block h-auto w-full" draggable={false} />
                <svg ref={katman} viewBox={`0 0 ${w} ${h}`} className="absolute inset-0 h-full w-full" role="group" aria-label="Sayfadaki alanlar">
                  {sayfa.alanlar.map((a) => {
                    const s = SINIFLAR[a.sinif];
                    const secili = a.alan_kodu === seciliKod;
                    if (!a.konum) return null;
                    return (
                      <g
                        key={a.alan_kodu}
                        role="button"
                        tabIndex={0}
                        aria-pressed={secili}
                        aria-label={`${a.alan_kodu}: ${a.soru_metni}. ${s.ad}${a.deger ? `, değer ${a.deger}` : ""}`}
                        onClick={() => onSec(a.alan_kodu)}
                        onKeyDown={(e) => tus(e, a.alan_kodu)}
                        className="onizleme-alani"
                      >
                        <rect x={a.konum.x * w} y={a.konum.y * h} width={a.konum.w * w} height={a.konum.h * h} fill={s.renk} fillOpacity={secili ? 0.16 : 0.03} stroke={s.renk} strokeWidth={secili ? 6 : 2.5} strokeDasharray={s.cizgi} />
                        {a.kutular.map((k) => (
                          <rect key={k.secenek} x={k.konum.x * w} y={k.konum.y * h} width={k.konum.w * w} height={k.konum.h * h} fill="none" stroke={s.renk} strokeWidth={k.durum && k.durum !== "bos" ? 5 : 1.5} />
                        ))}
                      </g>
                    );
                  })}
                </svg>
              </div>
            </TransformComponent>
          </>
        )}
      </TransformWrapper>
    </div>
  );
}

function AlanAyrintisi({ alan, esikler, onIncelemeyeGit }: { alan: OnizlemeAlani; esikler: OnizlemeVerisi["esikler"]; onIncelemeyeGit: () => void }) {
  const s = SINIFLAR[alan.sinif];
  const olculdu = alan.kutular.some((k) => k.doluluk !== null);
  // Çubuk, eşiğin dört katında dolar; aksi halde eşik çizgisi sıfıra yapışır.
  const tavan = esikler.isaret * 4;
  return (
    <div className="space-y-4 text-sm">
      <div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-md bg-slate-900 px-2 py-0.5 text-xs font-semibold text-white">{alan.alan_kodu}</span>
          <span className={`rounded-full border px-2 py-0.5 text-xs font-semibold ${s.rozet}`}>
            {alan.operator_karari ? "Operatör karar verdi" : s.ad}
          </span>
        </div>
        <h2 className="mt-2 font-medium text-slate-900">{alan.soru_metni}</h2>
      </div>

      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-slate-700">
        <dt className="text-slate-500">Sonuç</dt>
        <dd>{[alan.durum, alan.deger].filter(Boolean).join(" · ") || "-"}</dd>
        {alan.ham_deger && (<><dt className="text-slate-500">Okunan yazı</dt><dd>{alan.ham_deger}</dd></>)}
        {alan.norm_deger && (<><dt className="text-slate-500">Düzeltilmiş</dt><dd>{alan.norm_deger}</dd></>)}
      </dl>

      {alan.sinif !== "kabul" && (
        <p className="rounded-lg bg-amber-50 px-3 py-2 text-amber-900">{gerekceMetni(alan.inceleme_gerekcesi)}</p>
      )}

      {olculdu && (
        <div>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Kutuların doluluğu</h3>
          <ul className="space-y-2">
            {alan.kutular.map((k) => (
              <li key={k.secenek}>
                <div className="flex justify-between gap-2 text-xs">
                  <span className={k.secili ? "font-semibold text-slate-900" : "text-slate-700"}>
                    {k.etiket}{k.secili && " ✓"}{k.durum === "iz" && " · küçük koyu iz"}
                  </span>
                  <span className="tabular-nums text-slate-700">{k.doluluk === null ? "-" : yuzde(k.doluluk)}</span>
                </div>
                <div className="relative mt-1 h-2 rounded-full bg-slate-100" aria-hidden="true">
                  <div className="h-2 rounded-full bg-slate-500" style={{ width: `${Math.min(100, ((k.doluluk ?? 0) / tavan) * 100)}%` }} />
                  <span className="absolute -top-0.5 h-3 w-0.5 bg-marka-700" style={{ left: `${(esikler.isaret / tavan) * 100}%` }} />
                </div>
              </li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-slate-500">
            {yuzde(esikler.isaret)} ve üstü (çizginin sağı) işaret sayılır. {yuzde(esikler.belirsiz)}–{yuzde(esikler.isaret)} arası incelemeye gider.
          </p>
        </div>
      )}
      {alan.koridor_mm2 !== null && (
        <p className="text-xs text-slate-600">
          Kutuların arasındaki iz: {alan.koridor_mm2.toLocaleString("tr-TR")} mm² (sınır {esikler.koridor_mm2.toLocaleString("tr-TR")} mm²)
        </p>
      )}
      {alan.sinif !== "kabul" && (
        <button type="button" onClick={onIncelemeyeGit} className="w-full rounded-lg bg-marka-700 px-4 py-2 font-semibold text-white hover:bg-marka-800">
          İnceleme ekranına geç
        </button>
      )}
    </div>
  );
}
