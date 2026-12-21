const GEREKCELER: Record<string, string> = {
  belirsiz_isaret: "Bir kutudaki iz, işaret saymak için zayıf.",
  kutuda_iz: "İşaretli sayılmayan bir kutuda küçük ama koyu bir iz var.",
  coklu_isaret: "Birden çok kutu işaretli.",
  tek_iz_degil: "Kutudaki iz tek parça değil; yazı ya da karalama olabilir.",
  koridor_tasma: "İşaret kutunun dışına, kutuların arasına taşıyor.",
  yerel_hizalama_belirsiz: "Kutunun basılı çerçevesi bulunamadı.",
  otomatik_okuyucu_yok: "Bu soru türü henüz otomatik okunmuyor.",
  guven_puani_yok: "El yazısı çıktısı güvenlik gereği operatör onayına sunuldu.",
  dusuk_guven: "Okuma güven puanı otomatik kabul eşiğinin altında.",
  supheli_zayif_iz: "Kutuda çok hafif bir iz tespit edildi; boş mu yazı mı doğrulanmalı.",
  yanit_kesildi: "Model yanıtı uzunluk sınırında kesildi; metin eksik olabilir.",
  okunaksiz: "Kutudaki el yazısı otomatik okunamadı.",
  motor_yapilandirilmadi: "El yazısı kırpımı çıkarıldı; okuma motoru seçilmediği için incelemeye geldi.",
  motor_hatasi: "Yerel okuma motorundan yanıt alınamadı.",
  sozluk_disi: "Okunan değer kurum sözlüğünde bulunamadı.",
  sozluk_belirsiz: "Okunan değer birden fazla sözlük kaydına yakın.",
  sozluk_eslesmedi: "Okunan yazı listedeki hiçbir değere benzemiyor.",
  kisaltma_eslestirme: "Okunan yazı listedeki en yakın değere çevrildi; öneriyi görüntüyle karşılaştırın.",
  alan_siniri_dogrulanamadi: "Form alanının sayfadaki sınırı doğrulanamadı.",
  eksik_hane: "Sayının bazı haneleri işaretlenmemiş.",
  eksik_sayfa: "Bu sayfa taramada yok.",
  belirsiz_eslesme: "Sayfaların tek kişiye ait olduğu onaylanmadığı için form okunmadı.",
  tekrarlanan_sayfa: "Aynı form sayfası iki kez taranmış.",
  kose_bulunamadi: "Sayfanın köşe kareleri bulunamadı.",
  kose_tutarsiz: "Köşe kareleri beklenen yerde değil; kâğıt kıvrılmış ya da kesilmiş olabilir.",
  optik_kod_okunamadi: "Sayfa kodu okunamadı; form seçilen şablona ait olmayabilir.",
  nusha_kodu_okunamadi: "Nüsha kodu okunamadı; sayfanın altındaki kod hasarlı ya da basılmamış olabilir.",
  farkli_nusha_kodlari: "Sayfalarda farklı nüsha kodları var; bu sayfalar aynı forma ait değil.",
  tekrarlanan_nusha: "Aynı nüsha numarasında yinelenen sayfa var; form fotokopiyle çoğaltılmış ya da çift taranmış olabilir.",
};

/** Okuyucunun gerekçe kodunun ekranda gösterilecek karşılığı. */
export const gerekceMetni = (g: string | null) => (g ? (GEREKCELER[g] ?? g) : null);

/**
 * Gerekçenin önem derecesi (#103):
 * - `hata`: sayfa/form ya da motor sorunu; değer güvenilmez, görüntüye mutlaka bakılmalı.
 * - `uyari`: işaret veya okuma şüpheli; operatör karar vermeli.
 * - `bilgi`: okuma çoğunlukla sorunsuz, kural gereği onaya geldi.
 */
export type GerekceOnemi = "hata" | "uyari" | "bilgi";

const HATA_GEREKCELERI = new Set([
  "eksik_sayfa",
  "belirsiz_eslesme",
  "tekrarlanan_sayfa",
  "kose_bulunamadi",
  "kose_tutarsiz",
  "optik_kod_okunamadi",
  "yerel_hizalama_belirsiz",
  "alan_siniri_dogrulanamadi",
  "motor_hatasi",
  "yanit_kesildi",
  "okunaksiz",
]);

const BILGI_GEREKCELERI = new Set(["guven_puani_yok", "otomatik_okuyucu_yok", "motor_yapilandirilmadi"]);

export const ONEM_ETIKETLERI: Record<GerekceOnemi, string> = {
  hata: "Sorunlu",
  uyari: "Şüpheli",
  bilgi: "Onay bekliyor",
};

export function gerekceOnemi(g: string | null): GerekceOnemi {
  if (!g) return "bilgi";
  if (HATA_GEREKCELERI.has(g)) return "hata";
  if (BILGI_GEREKCELERI.has(g)) return "bilgi";
  return "uyari";
}

const KISA_GEREKCELER: Record<string, string> = {
  belirsiz_isaret: "Silik işaret",
  kutuda_iz: "Kutuda küçük iz",
  coklu_isaret: "Birden çok kutu işaretli",
  tek_iz_degil: "Karalama olabilir",
  koridor_tasma: "İşaret kutudan taşmış",
  yerel_hizalama_belirsiz: "Kutu yeri bulunamadı",
  dusuk_guven: "Okuma emin değil",
  supheli_zayif_iz: "Çok hafif iz",
  yanit_kesildi: "Metin yarım kalmış olabilir",
  okunaksiz: "Okunamadı",
  motor_hatasi: "Okuyucu yanıt vermedi",
  sozluk_disi: "Listede yok",
  sozluk_belirsiz: "Birden çok eşleşme",
  sozluk_eslesmedi: "Listede yok",
  kisaltma_eslestirme: "Listeden yakın eşleşme",
  alan_siniri_dogrulanamadi: "Alan sınırı bulunamadı",
  eksik_hane: "Eksik hane",
};

/**
 * İncele ekranındaki kısa gerekçe (#103 kural 4): yalnız gerçek bir sorun varsa tek ifade.
 * Kural gereği onaya gelen alanlarda (el yazısı onayı gibi) hiçbir şey gösterilmez.
 * Birden çok işaret varsa işaretli şıklar sayılır: "2 ve 4 birlikte işaretli".
 */
export function kisaGerekce(g: string | null, isaretliler: string[] = []): string | null {
  if (!g || BILGI_GEREKCELERI.has(g)) return null;
  if (g === "coklu_isaret" && isaretliler.length > 1) {
    const son = isaretliler[isaretliler.length - 1];
    return `${isaretliler.slice(0, -1).join(", ")} ve ${son} birlikte işaretli`;
  }
  return KISA_GEREKCELER[g] ?? gerekceMetni(g);
}
