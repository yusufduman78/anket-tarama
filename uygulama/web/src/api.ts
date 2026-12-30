export interface SablonBilgisi {
  id: string;
  ad: string;
  aciklama: string;
  sablon_surumu: string;
  toplam_sayfa: number | null;
  alan_sayisi: number;
  nusha_kodlu?: boolean;
}

export interface IncelemeOzeti {
  toplam: number;
  otomatik_kabul: number;
  incelemede_onaylandi: number;
  incelemede_duzeltildi: number;
  bekleyen: number;
  oncelik_dagilimi: Record<string, number>;
}

export interface OturumMeta {
  oturum_id: string;
  olusturma_zamani_utc: string;
  form_id: string;
  sablon_id: string;
  sablon_surumu: string;
  girdi_dosyasi: string;
  sayfa_gruplamasi: string | null;
  birlesik_form_sayisi: number;
  inceleme_gerekcesi: string | null;
  sayfa_sira_hatasi: boolean;
  eksik_sayfalar: number[];
  notlar: string[];
  motor?: string | null;
  el_yazisi_motoru?: string | null;
  el_yazisi_motor_notu?: string | null;
  ozet?: IncelemeOzeti;
  /** #106: eski oturumlarda yoktur ve tamamlanmış sayılır. */
  okuma_durumu?: OkumaDurumu;
  okuma_hatasi?: string | null;
  ilerleme?: OkumaIlerlemesi;
  /** #106: bir oturumda birden çok form; eski oturumlarda yoktur. */
  form_sayisi?: number;
  formlar?: OturumFormu[];
  /** #106: nüsha kodlu (aday-v2) şablonda sayfalar nüsha numarasına göre formlara ayrılır. */
  nusha_modu?: boolean;
  girdi_dosyalari?: string[];
  nusha_ozeti?: NushaOzeti;
  /** #118: çok formlu oturumda okuması hatayla biten form sayısı. */
  hatali_form_sayisi?: number;
}

export interface NushaOzeti {
  beklenen_aralik: string | null;
  /** #103: aralık elle girilmez; Formlar'daki baskı kaydından çıkarılır. */
  aralik_kaynagi?: "baski_kaydi" | "elle" | null;
  eksik_nushalar: number[];
  aralik_disi: number[];
  tekrarlanan_nushalar: number[];
  eslesmeyen_sayfalar: { kaynak_sayfa: number; dosya: string; dosya_sayfasi: number; gerekce: string | null }[];
}

/** [1,2,3,7] → "1–3, 7" */
export function araliklariKisalt(sayilar: number[]): string {
  const parcalar: string[] = [];
  let i = 0;
  while (i < sayilar.length) {
    let j = i;
    while (j + 1 < sayilar.length && sayilar[j + 1] === sayilar[j] + 1) j++;
    parcalar.push(j > i ? `${sayilar[i]}–${sayilar[j]}` : `${sayilar[i]}`);
    i = j + 1;
  }
  return parcalar.join(", ");
}

export interface OturumFormu {
  form_id: string;
  tur?: "dosya" | "nusha" | "eslesmeyen_sayfa";
  nusha_no?: number | null;
  girdi_dosyasi: string;
  okuma_durumu?: string;
  okuma_hatasi?: string | null;
  birlesik_form_sayisi: number;
  inceleme_gerekcesi: string | null;
}

/** Oturumun formları; çok form desteğinden önceki oturumlarda tek form üst alanlardadır. */
export function oturumFormlari(o: OturumMeta): OturumFormu[] {
  return o.formlar?.length
    ? o.formlar
    : [{ form_id: o.form_id, girdi_dosyasi: o.girdi_dosyasi, birlesik_form_sayisi: o.birlesik_form_sayisi, inceleme_gerekcesi: o.inceleme_gerekcesi }];
}

/** Listelerde ve bildirimlerde oturumun kısa adı. */
export function oturumEtiketi(o: OturumMeta): string {
  const n = o.form_sayisi ?? 1;
  return n > 1 ? `${o.form_id} + ${n - 1} form` : o.form_id;
}

export type OkumaDurumu = "okunuyor" | "tamam" | "hata" | "yarida_kaldi";

export interface OkumaIlerlemesi {
  asama: "hizalama" | "el_yazisi" | "kaydetme";
  el_yazisi_tamamlanan: number;
  el_yazisi_toplam: number;
  form_tamamlanan?: number;
  form_toplam?: number;
  form_id?: string;
  baslangic_utc: string;
}

/** Başlatıcının arka planda yürüttüğü Ollama kurulumu ve model indirmesi (#163). */
export interface ElYazisiHazirlik {
  asama: "bekliyor" | "ollama_kuruluyor" | "ollama_baslatiliyor" | "indiriliyor" | "hazir" | "ollama_yok" | "hata";
  model: string | null;
  /** İnen ve toplam bayt; toplam bilinmiyorsa 0. */
  inen: number;
  toplam: number;
  sira: number;
  model_sayisi: number;
  mesaj: string | null;
}

export interface ElYazisiDurum {
  ollama_erisilebilir: boolean;
  /** Ollama bu bilgisayarda kurulu mu (kapalı olsa bile). */
  ollama_kurulu?: boolean;
  /** Kapalı bulunduğu için uygulama az önce başlattı; birkaç saniye sonra hazır olur. */
  ollama_baslatiliyor?: boolean;
  kurulu_modeller: string[];
  varsayilan_kisa_model: string;
  varsayilan_acik_model: string;
  motorlar: string[];
  varsayilan_motor?: string;
  ayarlar?: Ayarlar;
  /** Başlatıcıyla açılmadıysa null. */
  hazirlik?: ElYazisiHazirlik | null;
}

export type AyarMotoru = "hibrit" | "ollama" | "kirpma";

/** Ayarlar ekranındaki el yazısı tercihleri; okuma bunlarla yapılır (#103). */
export interface Ayarlar {
  el_yazisi_motoru: AyarMotoru;
  kisa_model: string;
  acik_model: string;
  turkce_duzeltme: boolean;
}

export interface SecenekTanimi {
  kod: string;
  etiket: string;
}

export interface KuyrukKarti {
  oncelik: number;
  form_id: string;
  sablon_surumu: string;
  sayfa_no: number | null;
  bolum: string;
  alan_kodu: string;
  ham_deger: string | null;
  supheli_kelimeler?: number[];
  norm_deger: string | null;
  son_deger: string | null;
  durum: string;
  guven_puani: number | null;
  inceleme_karari: string;
  inceleme_gerekcesi: string | null;
  kaynak_goruntu: string;
  kirpim_referansi: string | null;
  kirpim_url: string | null;
  soru_turu: string;
  soru_metni: string;
  secenekler: SecenekTanimi[];
  /** Kısa yazıda karışabilecek liste adları; ilki öneri. Eski sunucularda yok (#184). */
  yakin_adaylar?: string[];
}

export interface TabloSutunu {
  kod: string;
  ad: string;
  metin: string;
  /** "olcek", "tek_secim", "evet_hayir", "kisa_yazi"… (eski sunucularda yok). */
  tur?: string;
  /** Formdaki sırasıyla şıklar; ölçekte tablo değeri kod, tek seçimde etikettir. */
  secenekler?: { kod: string; etiket: string }[];
}

export interface SonuclarYaniti {
  oturum: OturumMeta;
  ozet: IncelemeOzeti;
  form_ozetleri?: FormOzeti[];
  /** Form numarası → incelemede bekleyen alan kodları (tabloda bu hücreler boş görünür). */
  bekleyen_alanlar?: Record<string, string[]>;
  katman_b_sutunlari: string[];
  katman_b_satirlari: Record<string, string>[];
  /** Ekran tablosu (#103): teknik sütunlar yok, sütun adları soru adı ("Soru 1", "Cinsiyet"). */
  tablo_sutunlari?: TabloSutunu[];
  tablo_satirlari?: Record<string, string>[];
  dosyalar: string[];
}

export interface FormOzeti {
  form_id: string;
  tur?: "dosya" | "nusha" | "eslesmeyen_sayfa";
  nusha_no?: number | null;
  girdi_dosyasi: string | null;
  /** #118: "hata" ise form okunamadı; kuyrukta ve dışa aktarımda yoktur. */
  okuma_durumu?: string;
  okuma_hatasi?: string | null;
  birlesik_form_sayisi: number;
  inceleme_gerekcesi: string | null;
  toplam: number;
  kabul: number;
  bekleyen: number;
}

export interface EklentiTanimi {
  id: string;
  baslik: string;
  issue: number;
  durum: string;
  aciklama: string;
}

export interface SaglikYaniti {
  durum: string;
  yerel_ag: string;
  cevrimdisi: boolean;
  moduller: string[];
  web_arayuz_hazir: boolean;
  eklentiler: EklentiTanimi[];
}

export const BAGLANTI_YOK = "Uygulamaya ulaşılamıyor. Uygulama penceresi kapanmış olabilir; yeniden başlatıp sayfayı yenileyin.";

async function jsonIstek<T>(url: string, init?: RequestInit): Promise<T> {
  let yanit: Response;
  try {
    yanit = await fetch(url, init);
  } catch (err) {
    // Tarayıcının "Load failed" / "Failed to fetch" iletisi yerine anlaşılır Türkçe metin.
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    throw new Error(BAGLANTI_YOK);
  }
  if (!yanit.ok) {
    let mesaj = `HTTP ${yanit.status}`;
    try {
      const veri = (await yanit.json()) as { detail?: string };
      if (veri.detail) mesaj = veri.detail;
    } catch {
      // JSON olmayan hata yanıtlarında HTTP kodu korunur.
    }
    throw new Error(mesaj);
  }
  return (await yanit.json()) as T;
}

export function saglikGetir(): Promise<SaglikYaniti> {
  return jsonIstek<SaglikYaniti>("/api/saglik");
}

export function elYazisiDurumuGetir(): Promise<ElYazisiDurum> {
  return jsonIstek<ElYazisiDurum>("/api/elyazisi/durum");
}

export function elYazisiHazirla(): Promise<{ hazirlik: ElYazisiHazirlik }> {
  return jsonIstek<{ hazirlik: ElYazisiHazirlik }>("/api/elyazisi/hazirla", { method: "POST" });
}

/** Kurulum ya da indirme hâlâ sürüyor mu. */
export function hazirlikSuruyor(h: ElYazisiHazirlik | null | undefined): boolean {
  return !!h && ["bekliyor", "ollama_kuruluyor", "ollama_baslatiliyor", "indiriliyor"].includes(h.asama);
}

export function ayarlariGetir(): Promise<{ ayarlar: Ayarlar }> {
  return jsonIstek<{ ayarlar: Ayarlar }>("/api/ayarlar");
}

export function ayarlariKaydet(degisiklik: Partial<Ayarlar>): Promise<{ ayarlar: Ayarlar }> {
  return jsonIstek<{ ayarlar: Ayarlar }>("/api/ayarlar", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(degisiklik),
  });
}

export function sablonlariGetir(): Promise<{ sablonlar: SablonBilgisi[] }> {
  return jsonIstek<{ sablonlar: SablonBilgisi[] }>("/api/sablonlar");
}

export interface BaskiKaydi {
  id: number;
  sablon_id: string;
  sablon_surumu: string;
  ilk_no: number;
  son_no: number;
  adet: number;
  sayfa_sayisi: number;
  dosya: string;
  olusturma_utc: string;
  ilk_etiket: string;
  son_etiket: string;
}

export function baskilariGetir(): Promise<{ sonraki_no: number; baskilar: BaskiKaydi[] }> {
  return jsonIstek<{ sonraki_no: number; baskilar: BaskiKaydi[] }>("/api/baskilar");
}

export function baskiOlustur(sablonId: string, adet: number): Promise<{ baski: BaskiKaydi; sonraki_no: number }> {
  return jsonIstek<{ baski: BaskiKaydi; sonraki_no: number }>("/api/baskilar", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ sablon_id: sablonId, adet }),
  });
}

export function baskiPdfUrl(id: number): string {
  return `/api/baskilar/${id}/pdf`;
}

export function oturumlariGetir(): Promise<{ oturumlar: OturumMeta[] }> {
  return jsonIstek<{ oturumlar: OturumMeta[] }>("/api/oturumlar");
}

/** Okumayı arka planda başlatır; oturum `okuma_durumu: "okunuyor"` ile hemen döner (#106). */
export function taramaOku(formData: FormData): Promise<{ oturum: OturumMeta; ozet: IncelemeOzeti | null }> {
  formData.set("arka_planda", "true");
  return jsonIstek<{ oturum: OturumMeta; ozet: IncelemeOzeti | null }>("/api/oturumlar/oku", {
    method: "POST",
    body: formData,
  });
}

export function okumaDurumuGetir(oturumId: string): Promise<{ oturum: OturumMeta; ozet: IncelemeOzeti | null }> {
  return jsonIstek<{ oturum: OturumMeta; ozet: IncelemeOzeti | null }>(
    `/api/oturumlar/${encodeURIComponent(oturumId)}/durum`,
  );
}

/** Okuması bitmemiş veya başarısız olmuş oturum (eski oturumlarda alan yoktur). */
export function okumaBitmedi(o: Pick<OturumMeta, "okuma_durumu">): boolean {
  return (o.okuma_durumu ?? "tamam") !== "tamam";
}

export function kuyrukGetir(
  oturumId: string,
  oncelik: number | null = null,
): Promise<{ kuyruk: KuyrukKarti[]; ozet: IncelemeOzeti }> {
  const q = oncelik ? `?oncelik=${oncelik}` : "";
  return jsonIstek<{ kuyruk: KuyrukKarti[]; ozet: IncelemeOzeti }>(
    `/api/oturumlar/${encodeURIComponent(oturumId)}/kuyruk${q}`,
  );
}

export function kararGonder(
  oturumId: string,
  payload: {
    form_id: string;
    alan_kodu: string;
    islem: string;
    /** Verilmezse sunucu bilgisayarın kullanıcı adını yazar (#103). */
    operator?: string;
    son_deger: string | null;
    /** Kartın ekranda açıldığı an (ISO, UTC); karar süresi günlüğe yazılır (#103). */
    acilis_utc?: string | null;
  },
): Promise<{ satir: Record<string, unknown>; ozet: IncelemeOzeti }> {
  return jsonIstek<{ satir: Record<string, unknown>; ozet: IncelemeOzeti }>(
    `/api/oturumlar/${encodeURIComponent(oturumId)}/karar`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
}

/** Alanın son kararını geri alır; alan karardan önceki hâline (çoğunlukla incelemeye) döner. */
export function kararGeriAl(
  oturumId: string,
  payload: { form_id: string; alan_kodu: string; operator?: string },
): Promise<{ satir: Record<string, unknown>; ozet: IncelemeOzeti }> {
  return jsonIstek<{ satir: Record<string, unknown>; ozet: IncelemeOzeti }>(
    `/api/oturumlar/${encodeURIComponent(oturumId)}/karar/geri-al`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
}

export interface TopluElYazisiYaniti {
  alan_kodu: string;
  beklenen_oneri: string;
  son_deger: string;
}

export function elYazisiTopluKaydet(
  oturumId: string,
  formId: string,
  yanitlar: TopluElYazisiYaniti[],
  acilisUtc: string,
): Promise<{ adet: number; ozet: IncelemeOzeti }> {
  return jsonIstek<{ adet: number; ozet: IncelemeOzeti }>(
    `/api/oturumlar/${encodeURIComponent(oturumId)}/karar/toplu-el-yazisi`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ form_id: formId, yanitlar, acilis_utc: acilisUtc }),
    },
  );
}

export function sonuclariGetir(oturumId: string): Promise<SonuclarYaniti> {
  return jsonIstek<SonuclarYaniti>(
    `/api/oturumlar/${encodeURIComponent(oturumId)}/sonuclar`,
  );
}

export function excelUrl(oturumId: string): string {
  return `/api/oturumlar/${encodeURIComponent(oturumId)}/excel`;
}

export function indirmeUrl(oturumId: string, dosya: string): string {
  return `/api/oturumlar/${encodeURIComponent(oturumId)}/indir/${encodeURIComponent(dosya)}`;
}

export function oturumSil(oturumId: string): Promise<{ silindi: string }> {
  return jsonIstek<{ silindi: string }>(
    `/api/oturumlar/${encodeURIComponent(oturumId)}`,
    { method: "DELETE" },
  );
}

/** Kullanıcı sayfaların tek kişiye ait olduğunu onayladığında; eski oturumun yerini yenisi alır. */
export function tekKisiOlarakYenidenOku(oturumId: string): Promise<{ oturum: OturumMeta; ozet: IncelemeOzeti }> {
  return jsonIstek(`/api/oturumlar/${encodeURIComponent(oturumId)}/tek-kisi-olarak-oku`, { method: "POST" });
}

// --- Okuma Önizleme ve Şablon Stüdyosu (#76) ---

/** Sayfa genişliğinin ve yüksekliğinin oranı (0–1). */
export interface Konum {
  x: number;
  y: number;
  w: number;
  h: number;
}

export type AlanSinifi = "kabul" | "inceleme" | "hata";

export interface OnizlemeKutusu {
  secenek: string;
  etiket: string;
  konum: Konum;
  doluluk: number | null;
  durum: "isaretli" | "belirsiz" | "iz" | "bos" | null;
  secili: boolean;
}

export interface OnizlemeAlani {
  alan_kodu: string;
  soru_turu: string;
  soru_metni: string;
  sinif: AlanSinifi;
  durum: string | null;
  deger: string | null;
  inceleme_karari: string | null;
  inceleme_gerekcesi: string | null;
  operator_karari: boolean;
  konum: Konum | null;
  kutular: OnizlemeKutusu[];
  koridor_mm2: number | null;
  ham_deger: string | null;
  norm_deger: string | null;
}

export interface OnizlemeSayfasi {
  sira: number;
  sayfa_no: number | null;
  hizalandi: boolean;
  ters_cevrildi: boolean;
  gerekce: string | null;
  goruntu_url: string;
  genislik: number;
  yukseklik: number;
  alanlar: OnizlemeAlani[];
}

export interface OnizlemeVerisi {
  form_okundu: boolean;
  inceleme_gerekcesi: string | null;
  eksik_sayfalar: number[];
  gosterilemeyen_alanlar: string[];
  ozet: Record<AlanSinifi, number>;
  esikler: { isaret: number; belirsiz: number; koridor_mm2: number };
  sayfalar: OnizlemeSayfasi[];
  /** #106: önizlenen form ve oturumdaki tüm formlar. */
  form_id?: string;
  formlar?: string[];
}

export function onizlemeGetir(oturumId: string, signal?: AbortSignal, formId?: string | null): Promise<OnizlemeVerisi> {
  const q = formId ? `?form_id=${encodeURIComponent(formId)}` : "";
  return jsonIstek<OnizlemeVerisi>(`/api/oturumlar/${encodeURIComponent(oturumId)}/onizleme${q}`, { signal });
}

/** Hazır formlarda seçeneğin kodu da yazılıdır; kod kayda geçen değerdir, ad değişince değişmez. */
export type Secenek = string | { kod: string; etiket: string };

export interface Soru {
  alan_kodu: string;
  soru_turu?: string;
  metin?: string;
  etiket?: string;
  secenekler?: Secenek[];
  hane_sayisi?: number;
  hane_etiketleri?: string[];
  yanit_satir_sayisi?: 2 | 3 | 5 | 8;
  yanit_tam_genislik?: boolean;
}

export interface FormTanimi {
  sablon_surumu: string;
  sablon_kodu: number;
  nusha_kodu?: boolean;
  baslik: string;
  yonerge: string;
  ust_alanlar: Soru[];
  olcek_basligi: string;
  olcek_secenekleri: string[];
  olcek_sorulari: Soru[];
  acik_uclu_basligi?: string;
  acik_uclu_gizlilik_notu: string;
  acik_uclu_sorular: Soru[];
  ek_sorular_basligi: string;
  ek_sorular: Soru[];
}

export interface SoruTuru {
  tur: string;
  ad: string;
  grup: string;
  otomatik_okunur: boolean;
}

export interface KayitliSablon {
  sablon_surumu: string;
  sablon_kodu: number;
  toplam_sayfa: number;
  yerlesik: boolean;
}

export interface StudyoBaslangici {
  soru_turleri: SoruTuru[];
  yerlesik_tanimlar: Partial<FormTanimi>[];
  kayitli_sablonlar: KayitliSablon[];
  bos_sablon_kodu: number;
}

export interface Sorun {
  yol: string;
  alan_kodu: string | null;
  mesaj: string;
}

export interface StudyoOnizlemesi {
  uretildi: boolean;
  kaydedilebilir: boolean;
  sorunlar: Sorun[];
  toplam_sayfa: number;
  sayfalar: {
    sayfa_no: number;
    goruntu_url: string;
    genislik: number;
    yukseklik: number;
    alanlar: { alan_kodu: string; soru_turu: string; konum: Konum }[];
  }[];
}

export function studyoGetir(): Promise<StudyoBaslangici> {
  return jsonIstek<StudyoBaslangici>("/api/studyo");
}

const jsonPost = (govde: unknown, signal?: AbortSignal): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(govde),
  signal,
});

export function studyoOnizle(tanim: FormTanimi, signal?: AbortSignal): Promise<StudyoOnizlemesi> {
  return jsonIstek<StudyoOnizlemesi>("/api/studyo/onizle", jsonPost(tanim, signal));
}

/** Kaydedilemeyen formda hata fırlatmaz, sorun listesini döndürür. */
export async function studyoKaydet(tanim: FormTanimi): Promise<{ kayit?: KayitliSablon; sorunlar: Sorun[] }> {
  const yanit = await fetch("/api/studyo/kaydet", jsonPost(tanim));
  if (yanit.status === 422) return { sorunlar: ((await yanit.json()) as { sorunlar: Sorun[] }).sorunlar };
  if (!yanit.ok) throw new Error(`HTTP ${yanit.status}`);
  return { kayit: (await yanit.json()) as KayitliSablon, sorunlar: [] };
}

export function sablonDosyaUrl(surum: string, dosya: "sablon.pdf" | "geometri.json" | "tanim.json"): string {
  return `/api/studyo/sablonlar/${encodeURIComponent(surum)}/${dosya}`;
}
