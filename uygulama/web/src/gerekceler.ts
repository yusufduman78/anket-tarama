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
  alan_siniri_dogrulanamadi: "Form alanının sayfadaki sınırı doğrulanamadı.",
  eksik_hane: "Sayının bazı haneleri işaretlenmemiş.",
  eksik_sayfa: "Bu sayfa taramada yok.",
  belirsiz_eslesme: "Sayfaların tek kişiye ait olduğu onaylanmadığı için form okunmadı.",
  tekrarlanan_sayfa: "Aynı form sayfası iki kez taranmış.",
  kose_bulunamadi: "Sayfanın köşe kareleri bulunamadı.",
  kose_tutarsiz: "Köşe kareleri beklenen yerde değil; kâğıt kıvrılmış ya da kesilmiş olabilir.",
  optik_kod_okunamadi: "Sayfa kodu okunamadı; form seçilen şablona ait olmayabilir.",
};

/** Okuyucunun gerekçe kodunun ekranda gösterilecek karşılığı. */
export const gerekceMetni = (g: string | null) => (g ? (GEREKCELER[g] ?? g) : null);
