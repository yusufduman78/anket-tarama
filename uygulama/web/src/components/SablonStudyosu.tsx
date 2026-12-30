import { closestCenter, DndContext, type DragEndEvent, KeyboardSensor, PointerSensor, useSensor, useSensors } from "@dnd-kit/core";
import { arrayMove, SortableContext, sortableKeyboardCoordinates, useSortable, verticalListSortingStrategy } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { AlertTriangle, CheckCircle2, Download, GripVertical, Loader2, Plus, Printer, Save, Trash2, X } from "lucide-react";
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import {
  type FormTanimi,
  type KayitliSablon,
  sablonDosyaUrl,
  type Secenek,
  type Soru,
  type Sorun,
  type SoruTuru,
  type StudyoBaslangici,
  type StudyoOnizlemesi,
  studyoGetir,
  studyoKaydet,
  studyoOnizle,
} from "../api";
import { secenekAdi, secenekAdiYaz, secenekEkle, SORU_GRUPLARI, type SoruGrubu, soruEkle, taslakAc, taslakGecerli, UST_BILGI_EN_COK_SECENEK } from "../tanim";

interface Props {
  onSablonKaydedildi: () => void;
  /** Kaydedilen formu basmaya geç (Formlar ekranı). */
  onBas?: (sablonId: string) => void;
}

const TASLAK_ANAHTARI = "anket-tarama.studyo-taslak";
const GRUP_BASLIKLARI: Record<SoruGrubu, { ad: string; ekle: string }> = {
  ust_alanlar: { ad: "Üst bilgiler", ekle: "Bilgi alanı ekle" },
  olcek_sorulari: { ad: "Ölçek soruları", ekle: "Ölçek sorusu ekle" },
  acik_uclu_sorular: { ad: "Açık uçlu sorular", ekle: "Açık uçlu soru ekle" },
  ek_sorular: { ad: "Diğer sorular", ekle: "" },
};
const GIRDI = "w-full rounded-lg border bg-white px-3 py-1.5 text-sm text-slate-900 focus:outline-2 focus:outline-marka-600/40";

const SURUKLEME_METINLERI = {
  screenReaderInstructions: { draggable: "Soruyu taşımak için boşluk tuşuna basın, ok tuşlarıyla yerini değiştirin, boşlukla bırakın. Vazgeçmek için Escape." },
  announcements: {
    onDragStart: ({ active }: { active: { id: string | number } }) => `${active.id} taşınıyor.`,
    onDragOver: ({ active, over }: { active: { id: string | number }; over: { id: string | number } | null }) => (over ? `${active.id}, ${over.id} yerinde.` : undefined),
    onDragEnd: ({ active, over }: { active: { id: string | number }; over: { id: string | number } | null }) => (over ? `${active.id}, ${over.id} yerine bırakıldı.` : `${active.id} eski yerinde.`),
    onDragCancel: ({ active }: { active: { id: string | number } }) => `${active.id} eski yerinde.`,
  },
};

const elemanId = (yol: string) => `tanim-${yol.replaceAll("/", "-")}`;

function taslakOku(): FormTanimi | null {
  try {
    const t: unknown = JSON.parse(localStorage.getItem(TASLAK_ANAHTARI) ?? "null");
    return taslakGecerli(t) ? t : null;
  } catch {
    return null;
  }
}

function taslakYaz(tanim: FormTanimi) {
  try {
    localStorage.setItem(TASLAK_ANAHTARI, JSON.stringify(tanim));
  } catch {
    // Depolama kapalıysa taslak yalnız sayfa açıkken yaşar.
  }
}

const GRUP_TURU: Partial<Record<SoruGrubu, string>> = {
  ust_alanlar: "kisa_yazi",
  olcek_sorulari: "olcek",
  acik_uclu_sorular: "acik_uclu",
};

export function SablonStudyosu({ onSablonKaydedildi, onBas }: Props) {
  const [baslangic, setBaslangic] = useState<StudyoBaslangici | null>(null);
  const [tanim, setTanim] = useState<FormTanimi | null>(null);
  const [onizleme, setOnizleme] = useState<StudyoOnizlemesi | null>(null);
  const [onizlenen, setOnizlenen] = useState<FormTanimi | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [kaydediliyor, setKaydediliyor] = useState(false);
  const [kayit, setKayit] = useState<KayitliSablon | null>(null);
  const [kayitSorunlari, setKayitSorunlari] = useState<Sorun[]>([]);
  const [silinen, setSilinen] = useState<{ grup: SoruGrubu; sira: number; soru: Soru } | null>(null);
  const [seciliKod, setSeciliKod] = useState<string | null>(null);
  const [oncekiSayfaSayisi, setOncekiSayfaSayisi] = useState<number | null>(null);
  const sonSayfaSayisi = useRef<number | null>(null);
  const odaklanacak = useRef<string | null>(null);

  useEffect(() => {
    studyoGetir()
      .then((b) => {
        setBaslangic(b);
        const taslak = taslakOku();
        const aday = b.yerlesik_tanimlar.find((t) => t.sablon_surumu === "aday-v1") ?? null;
        setTanim(taslak ? { ...taslak, sablon_kodu: b.bos_sablon_kodu } : taslakAc(aday, b.bos_sablon_kodu));
      })
      .catch((err: unknown) => setHata(err instanceof Error ? err.message : "Stüdyo açılamadı."));
  }, []);

  // Yazma durunca önizle; yeni değişiklik gelirse eski isteğin yanıtı kullanılmaz.
  useEffect(() => {
    if (!tanim) return;
    taslakYaz(tanim);
    const iptal = new AbortController();
    const zamanlayici = window.setTimeout(() => {
      studyoOnizle(tanim, iptal.signal)
        .then((o) => {
          if (iptal.signal.aborted) return;
          if (o.uretildi) {
            setOncekiSayfaSayisi(sonSayfaSayisi.current);
            sonSayfaSayisi.current = o.toplam_sayfa;
          }
          setHata(null);
          setOnizlenen(tanim);
          // Üretilemeyen ara durumda son sayfalar kalsın, yalnız sorunlar yenilensin.
          setOnizleme((onceki) => (o.uretildi || !onceki ? o : { ...o, sayfalar: onceki.sayfalar }));
        })
        .catch((err: unknown) => {
          if (!iptal.signal.aborted) setHata(err instanceof Error ? err.message : "Önizleme alınamadı.");
        });
    }, 450);
    return () => {
      window.clearTimeout(zamanlayici);
      iptal.abort();
    };
  }, [tanim]);

  useEffect(() => {
    if (!odaklanacak.current) return;
    document.getElementById(odaklanacak.current)?.focus();
    odaklanacak.current = null;
  }, [tanim]);

  const degistir = useCallback((f: (t: FormTanimi) => FormTanimi) => {
    setKayit(null);
    setKayitSorunlari([]);
    setTanim((t) => (t ? f(t) : t));
  }, []);

  const algilayicilar = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 4 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  if (!tanim || !baslangic) {
    return hata ? (
      <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">Stüdyo açılamadı: {hata}</p>
    ) : (
      <p role="status" className="flex items-center justify-center gap-2 p-12 text-sm text-slate-600">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> Stüdyo açılıyor…
      </p>
    );
  }

  const guncel = onizlenen === tanim;
  const sorunlar = kayitSorunlari.length ? kayitSorunlari : (onizleme?.sorunlar ?? []);
  const sorunBul = (yol: string) => sorunlar.find((s) => s.yol === yol)?.mesaj;

  const soruDegistir = (grup: SoruGrubu, sira: number, parca: Partial<Soru>) =>
    degistir((t) => ({ ...t, [grup]: t[grup].map((s, i) => (i === sira ? { ...s, ...parca } : s)) }));

  const ekle = (grup: SoruGrubu, tur: string) => {
    const sonuc = soruEkle(tanim, grup, tur);
    odaklanacak.current = elemanId(`${grup}/${tanim[grup].length}/${grup === "ust_alanlar" ? "etiket" : "metin"}`);
    degistir(() => sonuc.tanim);
  };

  const sil = (grup: SoruGrubu, sira: number) => {
    setSilinen({ grup, sira, soru: tanim[grup][sira] });
    degistir((t) => ({ ...t, [grup]: t[grup].filter((_, i) => i !== sira) }));
  };

  const geriAl = () => {
    if (!silinen) return;
    const { grup, sira, soru } = silinen;
    degistir((t) => ({ ...t, [grup]: [...t[grup].slice(0, sira), soru, ...t[grup].slice(sira)] }));
    setSilinen(null);
  };

  const tasi = (grup: SoruGrubu) => (e: DragEndEvent) => {
    const { active, over } = e;
    if (!over || active.id === over.id) return;
    degistir((t) => {
      const kodlar = t[grup].map((s) => s.alan_kodu);
      return { ...t, [grup]: arrayMove(t[grup], kodlar.indexOf(String(active.id)), kodlar.indexOf(String(over.id))) };
    });
  };

  const yeniTaslak = (deger: string) => {
    if (!window.confirm("Şu anki taslak silinip yenisi açılacak. Devam edilsin mi?")) return;
    const kaynak = baslangic.yerlesik_tanimlar.find((t) => t.sablon_surumu === deger) ?? null;
    sonSayfaSayisi.current = null;
    setSilinen(null);
    degistir(() => taslakAc(kaynak, baslangic.bos_sablon_kodu));
  };

  const kaydet = async () => {
    setKaydediliyor(true);
    setHata(null);
    try {
      const sonuc = await studyoKaydet(tanim);
      if (!sonuc.kayit) {
        setKayitSorunlari(sonuc.sorunlar);
        return;
      }
      const b = await studyoGetir();
      setBaslangic(b);
      // Kaydedilen form değişmez; ekranda kalan metin yeni kodla yeni taslaktır.
      setTanim({ ...tanim, sablon_kodu: b.bos_sablon_kodu });
      setKayit(sonuc.kayit);
      onSablonKaydedildi();
    } catch (err) {
      setHata(err instanceof Error ? `Kaydedilemedi: ${err.message}` : "Kaydedilemedi.");
    } finally {
      setKaydediliyor(false);
    }
  };

  const soruyaGit = (kod: string) => {
    setSeciliKod(kod);
    for (const g of SORU_GRUPLARI) {
      const i = tanim[g].findIndex((s) => s.alan_kodu === kod);
      if (i >= 0) document.getElementById(elemanId(`${g}/${i}/${g === "ust_alanlar" ? "etiket" : "metin"}`))?.focus();
    }
  };

  const metin = (anahtar: "sablon_surumu" | "baslik" | "olcek_basligi" | "acik_uclu_basligi" | "acik_uclu_gizlilik_notu" | "ek_sorular_basligi", etiket: string, ipucu?: string) => (
    <MetinKutusu yol={anahtar} etiket={etiket} ipucu={ipucu} deger={tanim[anahtar] ?? "Açık Uçlu Sorular"} sorun={sorunBul(anahtar)} onDegis={(v) => degistir((t) => ({ ...t, [anahtar]: v }))} />
  );

  const soruListesi = (grup: SoruGrubu) => (
    <DndContext sensors={algilayicilar} accessibility={SURUKLEME_METINLERI} collisionDetection={closestCenter} onDragEnd={tasi(grup)}>
      <SortableContext items={tanim[grup].map((s) => s.alan_kodu)} strategy={verticalListSortingStrategy}>
        <ol className="space-y-2">
          {tanim[grup].map((soru, i) => (
            <SoruSatiri
              key={soru.alan_kodu}
              soru={soru}
              yol={`${grup}/${i}`}
              sira={i + 1}
              // Sabit gruplarda (üst bilgi, ölçek, açık uçlu) tür yazılmaz; gruptan anlaşılır.
              tur={baslangic.soru_turleri.find((t) => t.tur === (soru.soru_turu ?? GRUP_TURU[grup]))}
              metinAnahtari={grup === "ust_alanlar" || (soru.metin === undefined && soru.etiket !== undefined) ? "etiket" : "metin"}
              yanitYerlesimi={grup === "acik_uclu_sorular" || soru.soru_turu === "acik_uclu"}
              secili={soru.alan_kodu === seciliKod}
              sorunlar={sorunlar}
              onDegis={(p) => soruDegistir(grup, i, p)}
              onSil={() => sil(grup, i)}
              onOdak={() => setSeciliKod(soru.alan_kodu)}
            />
          ))}
        </ol>
      </SortableContext>
    </DndContext>
  );

  // Kullanıcıya alan kodu (OLCEK_08) değil, sorunun kendisi gösterilir (#103).
  const soruBul = (kod: string): Soru | null => {
    for (const grup of SORU_GRUPLARI) {
      const bulunan = tanim[grup]?.find((s) => s.alan_kodu === kod);
      if (bulunan) return bulunan;
    }
    return null;
  };
  const soruAdi = (soru: Soru): string => {
    const metin = (soru.metin || soru.etiket || "").trim();
    return metin ? (metin.length > 40 ? `“${metin.slice(0, 40)}…”` : `“${metin}”`) : "Adsız soru";
  };

  const ekleDugmesi = (grup: SoruGrubu, tur: string, ad: string) => (
    <button key={tur} type="button" onClick={() => ekle(grup, tur)} className="inline-flex items-center gap-1 rounded-lg border border-dashed border-slate-400 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50">
      <Plus className="h-3.5 w-3.5" aria-hidden="true" /> {ad}
    </button>
  );

  return (
    <div className="grid items-start gap-6 lg:grid-cols-2">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3">
          <label className="flex items-center gap-2 text-xs text-slate-600">
            Yeniden başla:
            <select value="" onChange={(e) => e.target.value && yeniTaslak(e.target.value)} className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs text-slate-800">
              <option value="">seçin</option>
              <option value="bos">Boş form</option>
              {baslangic.yerlesik_tanimlar.map((t) => (
                <option key={t.sablon_surumu} value={t.sablon_surumu}>
                  {t.baslik || t.sablon_surumu} örneği{t.nusha_kodu ? " (numaralı)" : ""}
                </option>
              ))}
            </select>
          </label>
          <button type="button" onClick={kaydet} disabled={!guncel || !onizleme?.kaydedilebilir || kaydediliyor} className="inline-flex items-center gap-2 rounded-lg bg-marka-700 px-4 py-2 text-sm font-semibold text-white hover:bg-marka-800 disabled:cursor-not-allowed disabled:bg-slate-300">
            {kaydediliyor ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Save className="h-4 w-4" aria-hidden="true" />}
            {kaydediliyor ? "Okuyucuyla sınanıyor…" : "Formu kaydet"}
          </button>
        </div>

        {hata && <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{hata}</p>}
        {kayit && (
          <div role="status" className="rounded-xl border border-green-300 bg-green-50 px-4 py-3 text-sm text-green-900">
            <p className="flex items-center gap-2 font-semibold"><CheckCircle2 className="h-4 w-4" aria-hidden="true" /> {kayit.sablon_surumu} kaydedildi ({kayit.toplam_sayfa} sayfa).</p>
            <p className="mt-2 flex flex-wrap items-center gap-3">
              {tanim.nusha_kodu && onBas ? (
                <button type="button" onClick={() => onBas(kayit.sablon_surumu)} className="inline-flex items-center gap-1.5 rounded-lg bg-marka-700 px-3 py-1.5 font-semibold text-white hover:bg-marka-800">
                  <Printer className="h-4 w-4" aria-hidden="true" /> Bas
                </button>
              ) : (
                <a className="inline-flex items-center gap-1 font-semibold underline" href={sablonDosyaUrl(kayit.sablon_surumu, "sablon.pdf")}><Download className="h-4 w-4" aria-hidden="true" /> Boş form PDF'i</a>
              )}
            </p>
          </div>
        )}
        {silinen && (
          <p role="status" className="flex items-center justify-between rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm text-slate-700">
            {soruAdi(silinen.soru)} silindi.
            <button type="button" onClick={geriAl} className="font-semibold text-marka-800 underline">Geri al</button>
          </p>
        )}
        {!kayit && sorunlar.length > 0 && (
          <div role="alert" className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
            <p className="flex items-center gap-2 font-semibold"><AlertTriangle className="h-4 w-4" aria-hidden="true" /> Kaydetmeden önce düzeltilecek {sorunlar.length} şey var:</p>
            <ul className="mt-1 list-disc space-y-0.5 pl-6">
              {sorunlar.slice(0, 8).map((s, i) => {
                const soru = s.alan_kodu ? soruBul(s.alan_kodu) : null;
                return <li key={i}>{soru && <strong>{soruAdi(soru)}: </strong>}{s.mesaj}</li>;
              })}
              {sorunlar.length > 8 && <li>ve {sorunlar.length - 8} tane daha</li>}
            </ul>
          </div>
        )}

        <Bolum baslik="Form bilgileri">
          {metin("sablon_surumu", "Formun kısa adı", "Dosya adı ve sayfa başlığı olur; ör. memnuniyet-2027")}
          {metin("baslik", "Başlık")}
          <MetinKutusu yol="yonerge" etiket="Yönerge" cokSatir deger={tanim.yonerge} sorun={sorunBul("yonerge")} onDegis={(v) => degistir((t) => ({ ...t, yonerge: v }))} />
          <label className="flex items-start gap-2 text-sm text-slate-800">
            <input
              type="checkbox"
              className="mt-0.5 h-4 w-4 accent-marka-700"
              checked={tanim.nusha_kodu ?? false}
              onChange={(e) => degistir((t) => ({ ...t, nusha_kodu: e.target.checked }))}
            />
            <span>
              <span className="font-semibold">Her kâğıda nüsha numarası bas</span>
              <span className="block text-xs text-slate-600">
                Karışık taranan kâğıtlar formlara kendiliğinden ayrılır. Numaralı kâğıtlar Formlar ekranından basılır; fotokopi çekilmemeli.
              </span>
            </span>
          </label>
        </Bolum>

        <Bolum baslik={GRUP_BASLIKLARI.ust_alanlar.ad} sayi={tanim.ust_alanlar.length}>
          {soruListesi("ust_alanlar")}
          <div className="flex flex-wrap gap-2">
            {ekleDugmesi("ust_alanlar", "kisa_yazi", GRUP_BASLIKLARI.ust_alanlar.ekle)}
            {ekleDugmesi("ust_alanlar", "tek_secim", "Kutucuklu alan ekle")}
          </div>
        </Bolum>

        <Bolum baslik={GRUP_BASLIKLARI.olcek_sorulari.ad} sayi={tanim.olcek_sorulari.length}>
          {tanim.olcek_sorulari.length > 0 && (
            <>
              {metin("olcek_basligi", "Bölüm başlığı")}
              <SecenekListesi yol="olcek_secenekleri" ad="Ölçek seçenekleri" secenekler={tanim.olcek_secenekleri} sorunlar={sorunlar} onDegis={(v) => degistir((t) => ({ ...t, olcek_secenekleri: v }))} />
            </>
          )}
          {soruListesi("olcek_sorulari")}
          {ekleDugmesi("olcek_sorulari", "olcek", GRUP_BASLIKLARI.olcek_sorulari.ekle)}
        </Bolum>

        <Bolum baslik={GRUP_BASLIKLARI.acik_uclu_sorular.ad} sayi={tanim.acik_uclu_sorular.length}>
          {tanim.acik_uclu_sorular.length > 0 && (
            <>
              {metin("acik_uclu_basligi", "Bölüm başlığı", "Boş bırakırsanız bu başlık basılmaz.")}
              {metin("acik_uclu_gizlilik_notu", "Gizlilik notu")}
            </>
          )}
          {soruListesi("acik_uclu_sorular")}
          {ekleDugmesi("acik_uclu_sorular", "acik_uclu", GRUP_BASLIKLARI.acik_uclu_sorular.ekle)}
        </Bolum>

        <Bolum baslik={GRUP_BASLIKLARI.ek_sorular.ad} sayi={tanim.ek_sorular.length}>
          {tanim.ek_sorular.length > 0 && metin("ek_sorular_basligi", "Bölüm başlığı")}
          {baslangic.soru_turleri.some((t) => t.grup === "ek_sorular" && !t.otomatik_okunur) && (
            <p className="text-xs text-slate-500">Otomatik okuyucusu olmayan türlerin yanıtları taramadan sonra insan incelemesine gider.</p>
          )}
          {soruListesi("ek_sorular")}
          <div className="flex flex-wrap gap-2">
            {baslangic.soru_turleri.filter((t) => t.grup === "ek_sorular").map((t) => ekleDugmesi("ek_sorular", t.tur, t.ad))}
          </div>
        </Bolum>
      </div>

      <section aria-label="Basılacak form" className="space-y-4 lg:sticky lg:top-4 lg:max-h-[calc(100vh-2rem)] lg:overflow-y-auto">
        <p role="status" className="flex items-center gap-2 text-xs text-slate-600">
          {guncel ? (
            onizleme?.uretildi && oncekiSayfaSayisi !== null && oncekiSayfaSayisi !== onizleme.toplam_sayfa
              ? `Form ${oncekiSayfaSayisi} sayfadan ${onizleme.toplam_sayfa} sayfaya ${oncekiSayfaSayisi < onizleme.toplam_sayfa ? "çıktı" : "indi"}.`
              : `${onizleme?.sayfalar.length ?? 0} sayfa`
          ) : <><Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> Önizleme yenileniyor…</>}
          {guncel && onizleme && !onizleme.uretildi && onizleme.sayfalar.length > 0 && " · Son geçerli hali gösteriliyor"}
        </p>
        {onizleme?.sayfalar.map((s) => (
          <div key={s.sayfa_no} className="relative overflow-hidden rounded-xl border border-slate-300 bg-white shadow-sm">
            <img src={s.goruntu_url} width={s.genislik} height={s.yukseklik} alt={`Basılacak formun ${s.sayfa_no}. sayfası`} className="block h-auto w-full" />
            {/* Fareyle kestirme; klavyeyle aynı sorulara soldaki listeden ulaşılır. */}
            <svg viewBox={`0 0 ${s.genislik} ${s.yukseklik}`} className="absolute inset-0 h-full w-full" aria-hidden="true">
              {s.alanlar.map((a) => (
                <rect key={a.alan_kodu} x={a.konum.x * s.genislik} y={a.konum.y * s.yukseklik} width={a.konum.w * s.genislik} height={a.konum.h * s.yukseklik} onClick={() => soruyaGit(a.alan_kodu)} className="cursor-pointer fill-marka-600 hover:opacity-15" opacity={a.alan_kodu === seciliKod ? 0.2 : 0} />
              ))}
            </svg>
          </div>
        ))}
      </section>
    </div>
  );
}

function Bolum({ baslik, sayi, children }: { baslik: string; sayi?: number; children: ReactNode }) {
  return (
    <section className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4">
      <h2 className="text-sm font-semibold text-slate-900">{baslik}{sayi !== undefined && <span className="ml-2 font-normal text-slate-500">{sayi}</span>}</h2>
      {children}
    </section>
  );
}

interface MetinProps {
  yol: string;
  etiket: string;
  ipucu?: string;
  deger: string;
  sorun?: string;
  cokSatir?: boolean;
  onDegis: (v: string) => void;
}

function MetinKutusu({ yol, etiket, ipucu, deger, sorun, cokSatir, onDegis }: MetinProps) {
  const id = elemanId(yol);
  const ortak = {
    id,
    value: deger,
    "aria-invalid": Boolean(sorun),
    "aria-describedby": sorun || ipucu ? `${id}-not` : undefined,
    className: `${GIRDI} ${sorun ? "border-amber-600" : "border-slate-300"}`,
  };
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-xs font-medium text-slate-700">{etiket}</label>
      {cokSatir ? <textarea {...ortak} rows={3} onChange={(e) => onDegis(e.target.value)} /> : <input {...ortak} type="text" onChange={(e) => onDegis(e.target.value)} />}
      {(sorun || ipucu) && <p id={`${id}-not`} className={`mt-1 text-xs ${sorun ? "text-amber-800" : "text-slate-500"}`}>{sorun ?? ipucu}</p>}
    </div>
  );
}

interface SecenekProps<S extends Secenek> {
  yol: string;
  ad: string;
  secenekler: S[];
  enCok?: number;
  sabit?: boolean;
  sorunlar: Sorun[];
  onDegis: (v: S[]) => void;
}

function SecenekListesi<S extends Secenek>({ yol, ad, secenekler, enCok = 12, sabit, sorunlar, onDegis }: SecenekProps<S>) {
  return (
    <fieldset>
      <legend className="mb-1 text-xs font-medium text-slate-700">{ad}</legend>
      <ol className="space-y-1.5">
        {secenekler.map((s, i) => {
          const sorun = sorunlar.find((x) => x.yol === `${yol}/${i}`)?.mesaj;
          return (
            <li key={i}>
              <div className="flex items-center gap-2">
                <span className="w-5 text-right text-xs tabular-nums text-slate-500">{i + 1}</span>
                <input type="text" value={secenekAdi(s)} aria-label={`${ad}, ${i + 1}. seçenek`} aria-invalid={Boolean(sorun)} onChange={(e) => onDegis(secenekler.map((x, j) => (j === i ? secenekAdiYaz(x, e.target.value) : x)))} className={`${GIRDI} ${sorun ? "border-amber-600" : "border-slate-300"}`} />
                {!sabit && (
                  <button type="button" disabled={secenekler.length <= 2} onClick={() => onDegis(secenekler.filter((_, j) => j !== i))} aria-label={`${i + 1}. seçeneği sil`} className="rounded p-1 text-slate-500 hover:bg-slate-100 disabled:opacity-30"><X className="h-4 w-4" aria-hidden="true" /></button>
                )}
              </div>
              {sorun && <p className="ml-7 mt-0.5 text-xs text-amber-800">{sorun}</p>}
            </li>
          );
        })}
      </ol>
      {!sabit && secenekler.length < enCok && (
        <button type="button" onClick={() => onDegis(secenekEkle(secenekler))} className="ml-7 mt-1.5 text-xs font-semibold text-marka-800 hover:underline">Seçenek ekle</button>
      )}
    </fieldset>
  );
}

interface SoruProps {
  soru: Soru;
  yol: string;
  sira: number;
  tur?: SoruTuru;
  metinAnahtari: "metin" | "etiket";
  yanitYerlesimi: boolean;
  secili: boolean;
  sorunlar: Sorun[];
  onDegis: (p: Partial<Soru>) => void;
  onSil: () => void;
  onOdak: () => void;
}

function SoruSatiri({ soru, yol, sira, tur, metinAnahtari, yanitYerlesimi, secili, sorunlar, onDegis, onSil, onOdak }: SoruProps) {
  const { attributes, listeners, setNodeRef, setActivatorNodeRef, transform, transition, isDragging } = useSortable({ id: soru.alan_kodu });
  const id = elemanId(`${yol}/${metinAnahtari}`);
  const kendi = sorunlar.filter((s) => s.yol === `${yol}/${metinAnahtari}` || s.yol === yol || (!s.yol && s.alan_kodu === soru.alan_kodu));
  return (
    <li ref={setNodeRef} style={{ transform: CSS.Translate.toString(transform), transition }} onFocus={onOdak} className={`rounded-xl border bg-white p-2 ${secili ? "border-marka-600" : "border-slate-200"} ${isDragging ? "relative z-10 shadow-lg" : ""}`}>
      <div className="flex items-start gap-1.5">
        <button type="button" ref={setActivatorNodeRef} {...attributes} {...listeners} aria-label={`${sira}. soruyu taşı`} className="mt-1 cursor-grab touch-none rounded p-1 text-slate-400 hover:bg-slate-100"><GripVertical className="h-4 w-4" aria-hidden="true" /></button>
        <div className="min-w-0 flex-1 space-y-2">
          <label htmlFor={id} className="flex items-center gap-2 text-xs text-slate-500">{sira}. {tur?.ad}</label>
          <textarea id={id} rows={1} value={soru[metinAnahtari] ?? ""} aria-invalid={kendi.length > 0} onChange={(e) => onDegis({ [metinAnahtari]: e.target.value })} className={`${GIRDI} field-sizing-content resize-none ${kendi.length ? "border-amber-600" : "border-slate-300"}`} />
          {kendi.map((s, i) => <p key={i} className="text-xs text-amber-800">{s.mesaj}</p>)}
          {yanitYerlesimi && (
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-slate-700">
              <div className="flex items-center gap-2">
                <label htmlFor={`${id}-yanit-satiri`}>Yanıt için yer</label>
                <select
                  id={`${id}-yanit-satiri`}
                  value={soru.yanit_satir_sayisi ?? 2}
                  onChange={(e) => {
                    const satir = Number(e.target.value) as Soru["yanit_satir_sayisi"];
                    onDegis({ yanit_satir_sayisi: satir === 2 ? undefined : satir });
                  }}
                  className="rounded-lg border border-slate-300 bg-white px-2 py-1"
                >
                  {[2, 3, 5, 8].map((n) => <option key={n} value={n}>{n} satır</option>)}
                </select>
              </div>
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={soru.yanit_tam_genislik ?? false}
                  onChange={(e) => onDegis({ yanit_tam_genislik: e.target.checked || undefined })} />
                Soru altında tam genişlik
              </label>
              {sorunlar.filter((s) => s.yol.startsWith(`${yol}/yanit_`)).map((s) => (
                <p key={s.yol} className="text-amber-800">{s.mesaj}</p>
              ))}
            </div>
          )}
          {soru.secenekler && (
            <SecenekListesi yol={`${yol}/secenekler`} ad="Seçenekler" secenekler={soru.secenekler} enCok={yol.startsWith("ust_alanlar/") ? UST_BILGI_EN_COK_SECENEK : undefined} sabit={soru.soru_turu === "evet_hayir"} sorunlar={sorunlar} onDegis={(v) => onDegis({ secenekler: v })} />
          )}
          {soru.soru_turu === "kutucuklu_sayi" && (
            <label className="flex items-center gap-2 text-xs text-slate-700">
              Kaç basamaklı?
              <select value={soru.hane_sayisi ?? 2} onChange={(e) => onDegis({ hane_sayisi: Number(e.target.value), hane_etiketleri: undefined })} className="rounded-lg border border-slate-300 bg-white px-2 py-1">
                {[1, 2, 3, 4, 5, 6, 7, 8].map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
            </label>
          )}
        </div>
        <button type="button" onClick={onSil} aria-label={`${sira}. soruyu sil`} className="mt-1 rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-700"><Trash2 className="h-4 w-4" aria-hidden="true" /></button>
      </div>
    </li>
  );
}
