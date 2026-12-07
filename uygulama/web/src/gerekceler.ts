const GEREKCELER: Record<string, string> = {
  belirsiz_isaret: "Bir kutudaki iz, işaret saymak için zayıf.",
  kutuda_iz: "İşaretli sayılmayan bir kutuda küçük ama koyu bir iz var.",
  coklu_isaret: "Birden çok kutu işaretli.",
  tek_iz_degil: "Kutudaki iz tek parça değil; yazı ya da karalama olabilir.",
  koridor_tasma: "İşaret kutunun dışına, kutuların arasına taşıyor.",
  yerel_hizalama_belirsiz: "Kutunun basılı çerçevesi bulunamadı.",
  otomatik_okuyucu_yok: "Bu soru türü henüz otomatik okunmuyor.",
  eksik_sayfa: "Bu sayfa taramada yok.",
  belirsiz_eslesme: "Sayfaların tek kişiye ait olduğu onaylanmadığı için form okunmadı.",
  tekrarlanan_sayfa: "Aynı form sayfası iki kez taranmış.",
  kose_bulunamadi: "Sayfanın köşe kareleri bulunamadı.",
  kose_tutarsiz: "Köşe kareleri beklenen yerde değil; kâğıt kıvrılmış ya da kesilmiş olabilir.",
  optik_kod_okunamadi: "Sayfa kodu okunamadı; form seçilen şablona ait olmayabilir.",
};

/** Okuyucunun gerekçe kodunun ekranda gösterilecek karşılığı. */
export const gerekceMetni = (g: string | null) => (g ? (GEREKCELER[g] ?? g) : null);
