import { CircleAlert, FileUp, FolderOpen, Layers, Loader2, ShieldCheck, Trash2 } from "lucide-react";
import { FormEvent, useEffect, useRef, useState } from "react";
import {
  type ElYazisiDurum,
  type OturumMeta,
  type SablonBilgisi,
  elYazisiDurumuGetir,
  okumaBitmedi,
  oturumEtiketi,
  taramaOku,
} from "../api";
import { Logo } from "./Logo";
import { OkumaIlerlemesi } from "./OkumaIlerlemesi";

interface Props {
  sablonlar: SablonBilgisi[];
  oturumlar: OturumMeta[];
  aktifOturumId: string | null;
  onOturumSec: (oturumId: string) => void;
  onYeniOturum: (oturum: OturumMeta) => void;
  onOturumSil: (oturumId: string) => Promise<void> | void;
}

export function YuklemeEkrani({
  sablonlar,
  oturumlar,
  aktifOturumId,
  onOturumSec,
  onYeniOturum,
  onOturumSil,
}: Props) {
  const [sablonModu, setSablonModu] = useState<"yerlesik" | "ozel">("yerlesik");
  // Varsayılan güncel basılan form: nüsha numaralı aday-v2 (toplu ve karışık tarama bu şablonla çalışır).
  const [yerlesikSablon, setYerlesikSablon] = useState<string>("aday-v2");
  useEffect(() => {
    if (sablonlar.length > 0 && !sablonlar.some((s) => s.id === yerlesikSablon)) {
      setYerlesikSablon(sablonlar[0].id);
    }
  }, [sablonlar, yerlesikSablon]);
  const [formId, setFormId] = useState<string>("ANK-YEREL-0001");
  const [gruplama, setGruplama] = useState<string>("");
  /** Her dosya ayrı bir form olarak okunur (#106). */
  const [pdfDosyalari, setPdfDosyalari] = useState<File[]>([]);
  const cokDosya = pdfDosyalari.length > 1;
  const [geometriDosya, setGeometriDosya] = useState<File | null>(null);
  const [sablonPdfDosya, setSablonPdfDosya] = useState<File | null>(null);
  // Karar 0004: varsayılan iki geçişli hibrit; Ollama kapalıysa motorsuz kırpıma düşülür.
  const [elMotoru, setElMotoru] = useState<string>("hibrit");
  const motorElleSecildi = useRef(false);
  const [elModel, setElModel] = useState<string>("");
  const [elAcikModel, setElAcikModel] = useState<string>("");
  const [elSonDuzeltme, setElSonDuzeltme] = useState<boolean>(false);
  /** Nüsha kodlu (aday-v2) şablonda beklenen nüsha numaraları, ör. "1-200" (#106). */
  const [nushaAraligi, setNushaAraligi] = useState<string>("");
  const [elDurum, setElDurum] = useState<ElYazisiDurum | null>(null);
  const [yukleniyor, setYukleniyor] = useState<boolean>(false);
  const [hata, setHata] = useState<string | null>(null);
  const [bilgi, setBilgi] = useState<string | null>(null);
  /** Bu ekrandan başlatılan son okuma; ilerlemesi gönder düğmesinin altında gösterilir (#106). */
  const [sonOkumaId, setSonOkumaId] = useState<string | null>(null);
  const sonOkuma = oturumlar.find((o) => o.oturum_id === sonOkumaId) ?? null;
  const okumaSuruyor = sonOkuma?.okuma_durumu === "okunuyor";

  const kuruluMu = (ad: string) => {
    const kurulu = elDurum?.kurulu_modeller ?? [];
    return kurulu.includes(ad) || (!ad.includes(":") && kurulu.includes(`${ad}:latest`));
  };
  const gerekenModeller =
    elDurum?.ollama_erisilebilir && (elMotoru === "hibrit" || elMotoru === "ollama")
      ? [
          elModel.trim() || elDurum.varsayilan_kisa_model,
          ...(elMotoru === "hibrit" ? [elAcikModel.trim() || elDurum.varsayilan_acik_model] : []),
        ]
      : [];
  const eksikModeller = [...new Set(gerekenModeller)].filter((ad) => !kuruluMu(ad));

  useEffect(() => {
    let aktif = true;
    elYazisiDurumuGetir()
      .then((d) => {
        if (!aktif) return;
        setElDurum(d);
        if (!motorElleSecildi.current) {
          setElMotoru(d.ollama_erisilebilir ? (d.varsayilan_motor ?? "hibrit") : "kirpma");
        }
      })
      .catch(() => {
        // El yazısı durum ucu yanıt vermezse varsayılan yerel seçenekler korunur.
      });
    return () => {
      aktif = false;
    };
  }, []);

  async function gonder(e: FormEvent) {
    e.preventDefault();
    if (pdfDosyalari.length === 0) {
      setHata("Lütfen taranmış bir PDF veya sayfa görüntüsü seçin.");
      return;
    }
    if (sablonModu === "ozel" && (!geometriDosya || !sablonPdfDosya)) {
      setHata("Özel şablon modu için hem geometri.json hem boş sablon.pdf seçilmelidir.");
      return;
    }

    setHata(null);
    setBilgi(null);
    setYukleniyor(true);
    try {
      const veri = new FormData();
      for (const dosya of pdfDosyalari) veri.append("pdf", dosya);
      veri.append("form_id", formId.trim() || "ANK-YEREL-0001");
      veri.append("sayfa_gruplamasi", gruplama);
      if (nushaAraligi.trim()) veri.append("beklenen_nusha_araligi", nushaAraligi.trim());
      if (sablonModu === "yerlesik") {
        veri.append("yerlesik_sablon", yerlesikSablon);
      } else {
        veri.append("geometri", geometriDosya!);
        veri.append("sablon_pdf", sablonPdfDosya!);
      }
      if (elMotoru !== "kapali") {
        veri.append("el_yazisi_motoru", elMotoru);
        if ((elMotoru === "ollama" || elMotoru === "hibrit") && elModel.trim()) {
          veri.append("el_yazisi_model", elModel.trim());
        }
        if (elMotoru === "hibrit" && elAcikModel.trim()) {
          veri.append("el_yazisi_acik_model", elAcikModel.trim());
        }
        if ((elMotoru === "ollama" || elMotoru === "hibrit") && elSonDuzeltme) {
          veri.append("el_yazisi_son_duzeltme", "true");
        }
      }
      const sonuc = await taramaOku(veri);
      const oturumTam: OturumMeta = { ...sonuc.oturum, ozet: sonuc.ozet ?? undefined };
      if (sonuc.ozet) {
        setBilgi(
          `Oturum oluşturuldu (${oturumTam.oturum_id}): ${sonuc.ozet.otomatik_kabul} otomatik kabul, ${sonuc.ozet.bekleyen} inceleme bekliyor.` +
            (oturumTam.el_yazisi_motor_notu ? ` ${oturumTam.el_yazisi_motor_notu}` : ""),
        );
      }
      setSonOkumaId(oturumTam.oturum_id);
      onYeniOturum(oturumTam);
    } catch (err) {
      setHata(err instanceof Error ? err.message : "Tarama işlenemedi.");
    } finally {
      setYukleniyor(false);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-7">
        <div className="mb-5 flex items-start justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Tarama Yükle ve Oku</h2>
            <p className="mt-1 text-sm text-slate-600">
              Taranmış PDF dosyası yalnızca yerel sunucuda (<code className="rounded bg-slate-100 px-1">127.0.0.1</code>)
              sözleşme okuyucusu ile işlenir; dış ağa veri çıkmaz.
            </p>
          </div>
          <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            Çevrimdışı
          </span>
        </div>

        <form onSubmit={gonder} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="form-id" className="block text-sm font-medium text-slate-700">
                Form Kimliği
              </label>
              <input
                id="form-id"
                type="text"
                value={cokDosya ? "" : formId}
                disabled={cokDosya}
                onChange={(e) => setFormId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-marka-600 focus:outline-2 focus:outline-marka-600/20"
                placeholder={cokDosya ? "Dosya adlarından alınır" : "ANK-YEREL-0001"}
              />
              {cokDosya && (
                <p className="mt-1 text-xs text-slate-500">Birden çok dosyada her formun kimliği dosya adıdır.</p>
              )}
            </div>

            <div>
              <label htmlFor="sayfa-gruplamasi" className="block text-sm font-medium text-slate-700">
                Sayfa Gruplaması
              </label>
              <select
                id="sayfa-gruplamasi"
                value={gruplama}
                onChange={(e) => setGruplama(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-marka-600 focus:outline-2 focus:outline-marka-600/20"
              >
                <option value="">Gruplamasız (varsayılan — çok sayfalı form güvenlik incelemesine gider)</option>
                <option value="doğrulanmış">Doğrulanmış (bu PDF&apos;teki sayfaların tek kişiye ait olduğunu onaylıyorum)</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="nusha-araligi" className="block text-sm font-medium text-slate-700">
              Beklenen nüsha aralığı <span className="font-normal text-slate-500">(yalnız nüsha kodlu aday-v2 formlar, isteğe bağlı)</span>
            </label>
            <input
              id="nusha-araligi"
              type="text"
              value={nushaAraligi}
              onChange={(e) => setNushaAraligi(e.target.value)}
              placeholder="Örn. 1-200"
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-marka-600 focus:outline-2 focus:outline-marka-600/20"
            />
            <p className="mt-1 text-xs text-slate-500">
              Nüsha kodlu şablonda taramadaki sayfalar dosyadan bağımsız olarak nüsha numarasına göre formlara ayrılır;
              form kimliği nüsha kodudur (N-000037) ve sayfa gruplaması gerekmez. Aralık verilirse hiç taranmamış
              nüshalar Sonuçlar ekranında listelenir.
            </p>
          </div>

          <fieldset className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <legend className="px-1 text-xs font-semibold uppercase tracking-wide text-slate-600">
              Geometri Sözleşmesi ve Boş Şablon
            </legend>
            <div className="mt-2 flex flex-wrap gap-3">
              <label className="inline-flex cursor-pointer items-center gap-2 text-sm font-medium text-slate-800">
                <input
                  type="radio"
                  name="sablonModu"
                  checked={sablonModu === "yerlesik"}
                  onChange={() => setSablonModu("yerlesik")}
                  className="accent-marka-700"
                />
                Yerleşik Şablon Seç
              </label>
              <label className="inline-flex cursor-pointer items-center gap-2 text-sm font-medium text-slate-800">
                <input
                  type="radio"
                  name="sablonModu"
                  checked={sablonModu === "ozel"}
                  onChange={() => setSablonModu("ozel")}
                  className="accent-marka-700"
                />
                Özel <code className="rounded bg-slate-200/70 px-1 text-xs">geometri.json</code> + Boş PDF Yükle
              </label>
            </div>

            {sablonModu === "yerlesik" ? (
              <div className="mt-3">
                <label htmlFor="yerlesik-sablon" className="block text-sm font-medium text-slate-700">
                  Kayıtlı Sözleşme
                </label>
                <select
                  id="yerlesik-sablon"
                  value={yerlesikSablon}
                  onChange={(e) => setYerlesikSablon(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
                >
                  {sablonlar.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.ad} — {s.alan_sayisi} alan ({s.toplam_sayfa ?? "?"} sayfa)
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <div>
                  <label htmlFor="geometri-json" className="block text-xs font-medium text-slate-700">
                    Sözleşme JSON (<code className="rounded bg-slate-200/70 px-1">geometri.json</code>)
                  </label>
                  <input
                    id="geometri-json"
                    type="file"
                    accept=".json,application/json"
                    onChange={(e) => setGeometriDosya(e.target.files?.[0] ?? null)}
                    className="mt-1 block w-full text-xs text-slate-700 file:mr-2 file:rounded-md file:border-0 file:bg-slate-200 file:px-2.5 file:py-1.5 file:font-medium file:text-slate-800 hover:file:bg-slate-300"
                  />
                </div>
                <div>
                  <label htmlFor="sablon-pdf" className="block text-xs font-medium text-slate-700">
                    Boş Şablon PDF (<code className="rounded bg-slate-200/70 px-1">bos.pdf</code>)
                  </label>
                  <input
                    id="sablon-pdf"
                    type="file"
                    accept=".pdf,application/pdf"
                    onChange={(e) => setSablonPdfDosya(e.target.files?.[0] ?? null)}
                    className="mt-1 block w-full text-xs text-slate-700 file:mr-2 file:rounded-md file:border-0 file:bg-slate-200 file:px-2.5 file:py-1.5 file:font-medium file:text-slate-800 hover:file:bg-slate-300"
                  />
                </div>
              </div>
            )}
          </fieldset>

          <fieldset className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <legend className="px-1 text-xs font-semibold uppercase tracking-wide text-slate-600">
              El Yazısı Okuma Motoru (Yerel)
            </legend>
            <div className="mt-1 flex flex-wrap items-center justify-between gap-2">
              <label htmlFor="el-yazisi-motoru" className="text-xs font-medium text-slate-700">
                Kısa ve açık uçlu el yazısı alanları motoru
              </label>
              {elDurum && (
                <span
                  className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                    elDurum.ollama_erisilebilir
                      ? "bg-emerald-50 text-emerald-700"
                      : "bg-slate-200 text-slate-600"
                  }`}
                >
                  {elDurum.ollama_erisilebilir
                    ? `Yerel Ollama hazır (${elDurum.kurulu_modeller.length} model)`
                    : "Yerel Ollama kapalı · el yazısı motorsuz okunur"}
                </span>
              )}
            </div>
            <select
              id="el-yazisi-motoru"
              value={elMotoru}
              onChange={(e) => {
                motorElleSecildi.current = true;
                setElMotoru(e.target.value);
              }}
              className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
            >
              <option value="kapali">Kapalı (yalnızca ölçek ve işaretleme kutuları okunur)</option>
              <option value="hibrit">Hibrit Ollama (kısa alan + açık uçlu Türkçe OCR)</option>
              <option value="ollama">Tekil Ollama modeli (kısa + açık uçlu)</option>
              <option value="kirpma">Yalnız boş kutu kontrolü ve kırpım çıkarma (motorsuz)</option>
              <option value="tesseract">Yerel Tesseract CLI</option>
            </select>

            {(elMotoru === "ollama" || elMotoru === "hibrit") && (
              <div className="mt-3 space-y-2.5">
                <div className={`grid gap-3 ${elMotoru === "hibrit" ? "sm:grid-cols-2" : ""}`}>
                  <div>
                    <label htmlFor="el-kisa-model" className="block text-xs font-medium text-slate-700">
                      {elMotoru === "hibrit" ? "Kısa alan modeli" : "Ollama modeli"}
                    </label>
                    <input
                      id="el-kisa-model"
                      type="text"
                      list="ollama-kurulu-modeller"
                      value={elModel}
                      onChange={(e) => setElModel(e.target.value)}
                      placeholder={elDurum?.varsayilan_kisa_model ?? "qwen3.5:4b"}
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900"
                    />
                  </div>
                  {elMotoru === "hibrit" && (
                    <div>
                      <label htmlFor="el-acik-model" className="block text-xs font-medium text-slate-700">
                        Açık uçlu model
                      </label>
                      <input
                        id="el-acik-model"
                        type="text"
                        list="ollama-kurulu-modeller"
                        value={elAcikModel}
                        onChange={(e) => setElAcikModel(e.target.value)}
                        placeholder={elDurum?.varsayilan_acik_model ?? "hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0"}
                        className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900"
                      />
                    </div>
                  )}
                </div>
                {eksikModeller.length > 0 && (
                  <p role="status" className="rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-2 text-xs text-amber-900">
                    Kurulu olmayan model: {eksikModeller.join(", ")}. Bu alanlar okunamayıp incelemeye düşer. Kurmak için
                    terminalde: {eksikModeller.map((m) => (
                      <code key={m} className="mx-0.5 rounded bg-white px-1 font-mono">ollama pull {m}</code>
                    ))}
                  </p>
                )}
                <datalist id="ollama-kurulu-modeller">
                  {(elDurum?.kurulu_modeller ?? []).map((ad) => (
                    <option key={ad} value={ad} />
                  ))}
                </datalist>
                <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-700">
                  <input
                    type="checkbox"
                    checked={elSonDuzeltme}
                    onChange={(e) => setElSonDuzeltme(e.target.checked)}
                    className="accent-marka-700"
                  />
                  Kısa alanlarda 2. katman Türkçe düzeltme önerisi üret (orijinal okunan metin korunur)
                </label>
              </div>
            )}
          </fieldset>

          <div>
            <label htmlFor="tarama-pdf" className="block text-sm font-medium text-slate-700">
              Doldurulmuş / Taranmış Form PDF'leri
            </label>
            <div className="mt-1 flex items-center gap-3">
            <input
              id="tarama-pdf"
              type="file"
              multiple
              accept=".pdf,application/pdf,.png,.jpg,.jpeg"
              onChange={(e) => setPdfDosyalari(Array.from(e.target.files ?? []))}
              className="block w-full min-w-0 flex-1 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-3 py-2.5 text-sm text-slate-700 file:mr-3 file:rounded-md file:border-0 file:bg-marka-700 file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-white hover:file:bg-marka-800"
            />
            <Logo taraniyor={yukleniyor || okumaSuruyor} className="size-11" />
            </div>
          </div>

          <p className="-mt-2 text-xs text-slate-500">
            {pdfDosyalari.length > 1
              ? `${pdfDosyalari.length} dosya seçildi; her dosya ayrı bir form olarak okunur (nüsha kodlu şablonda sayfalar nüsha koduna göre bölünür).`
              : "Birden çok dosya seçebilirsiniz; her dosya ayrı bir form olarak okunur (nüsha kodlu şablonda sayfalar nüsha koduna göre bölünür)."}
          </p>

          {hata && (
            <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800">
              {hata}
            </div>
          )}
          {bilgi && (
            <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-800">
              {bilgi}
            </div>
          )}

          {sonOkuma && okumaSuruyor && (
            <div role="status" className="rounded-lg border border-border bg-muted/40 px-3.5 py-3">
              <p className="mb-2 text-sm font-medium text-foreground">{oturumEtiketi(sonOkuma)} okunuyor</p>
              <OkumaIlerlemesi ilerleme={sonOkuma.ilerleme} />
              <p className="mt-2 text-xs text-muted-foreground">
                Okuma bitince inceleme ekranı açılır. Bu sırada başka bir tarama da yükleyebilirsiniz.
              </p>
            </div>
          )}

          <button
            type="submit"
            disabled={yukleniyor}
            className="inline-flex items-center gap-2 rounded-lg bg-marka-700 px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-marka-800 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {yukleniyor ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <FileUp className="h-4 w-4" aria-hidden="true" />
            )}
            {yukleniyor ? "Tarama yükleniyor..." : "Oku ve İnceleme Kuyruğunu Hazırla"}
          </button>
        </form>
      </section>

      <aside className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-5">
        <div className="mb-4 flex items-center gap-2">
          <FolderOpen className="h-5 w-5 text-marka-700" aria-hidden="true" />
          <h2 className="text-lg font-semibold text-slate-900">Yerel Oturumlar</h2>
        </div>

        {oturumlar.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-500">
            Henüz yerel oturum yok. Soldaki formdan sentetik veya tarama PDF yükleyerek başlayabilirsiniz.
          </div>
        ) : (
          <ul className="space-y-2.5">
            {oturumlar.map((o) => {
              const secili = o.oturum_id === aktifOturumId;
              return (
                <li
                  key={o.oturum_id}
                  className={`flex items-start gap-2 rounded-xl border p-3.5 transition ${
                    secili
                      ? "border-marka-600 bg-marka-50/70 ring-2 ring-marka-600/15"
                      : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => onOturumSec(o.oturum_id)}
                    className="min-w-0 flex-1 text-left"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-slate-900">{oturumEtiketi(o)}</span>
                      <span className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                        <Layers className="h-3 w-3" aria-hidden="true" />
                        {o.sablon_surumu ?? o.sablon_id}
                      </span>
                    </div>
                    <div className="mt-1 truncate text-xs text-slate-500">
                      {o.girdi_dosyasi} · {o.oturum_id}
                    </div>
                    {o.okuma_durumu === "okunuyor" && (
                      <div className="mt-2">
                        <OkumaIlerlemesi ilerleme={o.ilerleme} kucuk />
                      </div>
                    )}
                    {okumaBitmedi(o) && o.okuma_durumu !== "okunuyor" && (
                      <div className="mt-2 flex items-start gap-1.5 text-xs text-rose-700">
                        <CircleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        <span>{o.okuma_hatasi ?? "Okuma tamamlanamadı."}</span>
                      </div>
                    )}
                    {o.ozet && (
                      <div className="mt-2 flex flex-wrap gap-2 text-xs">
                        <span className="rounded bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700">
                          Kabul:{" "}
                          {o.ozet.otomatik_kabul +
                            o.ozet.incelemede_onaylandi +
                            o.ozet.incelemede_duzeltildi}
                        </span>
                        <span className="rounded bg-amber-50 px-2 py-0.5 font-medium text-amber-800">
                          Bekleyen: {o.ozet.bekleyen}
                        </span>
                      </div>
                    )}
                  </button>
                  <button
                    type="button"
                    aria-label={`Oturumu sil: ${o.form_id}`}
                    title="Oturumu yerel diskten sil"
                    onClick={() => onOturumSil(o.oturum_id)}
                    className="shrink-0 rounded-lg p-1.5 text-slate-400 transition hover:bg-rose-50 hover:text-rose-700"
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
