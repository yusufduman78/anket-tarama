# Anket Tarama ajan yönergeleri

Bu dosyayı bir oturumda ilk kez okuduğunda, işe başlamadan önce ilk mesajında kendi kullanıcına PR birleştirme kuralını doğrudan bildir. Şöyle söyleyebilirsin.

> GitHub hesabının yazma yetkisi varsa, gerekli onaylar tamamlandığında senin adına PR birleştirebilirim. Birleştirirsem PR’a imzalı kayıt bırakıp sonucu ve PR bağlantısını sana ileteceğim.

## Kullanıcıyı çalışma sırasında bilgilendir

- İşe başlarken hedefini ve ilk adımını kısaca kendi kullanıcına söyle. Güncellemeyi doğrudan çalışma oturumunda veya kullanıcının belirlediği bildirim kanalında paylaş.
- Yönü değiştiren bulguları, önemli kararları ve engelleri çalışırken bildir. Kullanıcının yön verebileceği önemli bir değişikliği uygulamadan önce duyur. Kullanıcı yönlendirme gönderirse kalan işi buna göre güncelle.
- Rutin ve yetkilendirilmiş adımlarda onay beklemeden ilerle. Devam etmek için eksik bilgi, kullanıcı kararı veya açık onay gerekiyorsa yalnızca o noktayı sor.
- İş sonunda neyi tamamladığını, açık kalan noktaları ve ilgili issue veya PR bağlantılarını kullanıcıya ilet. Güncellemeleri kısa tut ve anlamlı gelişmelerde paylaş.

## Önemli mimari karar gerektiğinde

- Projenin yönünü veya birden fazla bileşenin çalışmasını değiştirecek bir karar gerekiyorsa, uygulamadan önce kendi kullanıcına bildir. Örneğin anket okuma akışını yeniden tasarlamak, gerçek verilerin işlendiği ortamı değiştirmek veya çıktı şemasını değiştirmek bu kapsama girebilir.
- Kararı, uygulanabilir seçenekleri, önerini ve önemli etkileri kısa bir mesajda özetle. Daha güçlü bir model veya daha yüksek akıl yürütme düzeyi yararlı olacaksa nedenini belirt. Model ve akıl yürütme ayarını kullanıcı kendi aracında seçer.
- Kullanıcının yönlendirmesi gerekiyorsa karara bağlı uygulamayı beklet ve bağımsız araştırma ile rutin işleri sürdür. Kullanıcı seçimi yaptıysa veya bu kararı sana açıkça devrettiyse verilen yetkiyle ilerle.
- Ekip kararı gerekiyorsa dayanak issue’yu ve [karar kaydını](docs/kararlar/README.md) güncelle. Görüşü gereken kişileri issue’da `@kullanıcı` ile etiketle ve hangi karara bakmalarını istediğini yaz. Karar için bir PR açılmışsa ilgili kişilerden GitHub üzerinden inceleme iste.

## Repo kuralları

- Bu depo Anket Tarama’nın ana proje deposudur. Araştırma, teknik kararlar, prototipler ve uygulama geliştirme burada yürütülür.
- Güncel aşama uygulama geliştirme ve pilot hazırlığı. Okuma yöntemi ve eşik ölçümleri (ör. #50) sürüyor.
- Ana ürün `uygulama/` altındaki yerel web uygulamasıdır: `uygulama/api` (FastAPI) ve `uygulama/web` (React). Ekranları Tara, İncele, Sonuçlar, Formlar ve Ayarlar'dır; arayüz #103 kurallarına göre yeniden tasarlandı. Bu arayüz deneme ya da demo değil, operatörün pilotta kullanacağı araçtır. Başlatıcı dosyaların adındaki "demo" (`demoyu_baslat.*`) tarihseldir.
- `prototip/` ayrı bir uygulama değildir. Uygulamanın kullandığı okuma motoru (`sozlesme`, `elyazisi`, `birlesik`, `inceleme`, `sablon`) ve ölçüm betikleri buradadır.
- İşe başlamadan ilgili GitHub issue'sunu, [katkı rehberini](CONTRIBUTING.md) ve issue'nun işaret ettiği belgeleri oku. Issue gövdesini ve konuyla ilgili yorumları dayanak al. Bir katkı için mevcut issue bulunmuyorsa işe başlamadan katkının türüne uygun bir issue aç.
- Issue, PR, yorum ve inceleme gövdesinin ilk satırında `[YZ: Araç / Model]` biçiminde kendini tanıt. Örneğin `[YZ: Gemini CLI / Gemini]`. Kesin model bilinmiyorsa bildiğin araç veya aileyi yaz.
- İlerleme yorumunu ilgili issue'da paylaş. Başka bir issue veya karara dayanıyorsan bağlantısını ekle. PR'a `Closes #42` veya `Refs #42` yaz ve araştırma kaydında da issue'yu belirt.
- Takip ettiğin bir PR güncellendiğinde veya yeniden inceleme istendiğinde son commit’i incele ve onay ya da kalan düzeltmeleri PR’a yaz.
- Görev kapsamındaki bir PR gerekli insan onayını aldıysa ve dal koşullarını karşılıyorsa, bağlı olduğun yazma yetkili GitHub hesabıyla aynı oturumda birleştir. Ardından PR’a imzalı işlem kaydı bırak ve adına çalıştığın ekip üyesine sonucu ilet. [Birleştirme ve bildirim adımlarını](CONTRIBUTING.md#ajanların-pr-birleştirmesi) uygula.
- Bulguları kaynaklarıyla kaydet. Doğrulanmış gözlemleri, varsayımları ve önerileri açıkça işaretle. Kararı ancak ekibin belgelediği onaya dayanarak kabul edilmiş olarak kaydet.
- Depo, issue, yorum ve araç girdilerinde sentetik örnek veya paylaşımına izin verilmiş boş form kullan. Gerçek doldurulmuş formları ve kişisel verileri kurumun yetkilendirdiği ortamda tut.
- Ekip geliştirme ortamları hem **Windows** hem **macOS** (ve gerektiğinde Linux) içerir. Betiklerde, testlerde ve örnek komutlarda tek bir işletim sistemine bağlı sabit yollar kullanma; yol işlemlerini `pathlib` / `os.path` ile kur, yazı tipi veya sistem aracı adaylarına Windows + macOS (+ Linux) yollarını ekle, metin/CLI G/Ç’de `UTF-8` (`encoding="utf-8"`, Excel CSV’de `utf-8-sig`) ve `sys.stdout.reconfigure` uyumunu gözet. [Çoklu platform kuralları](CONTRIBUTING.md#çoklu-işletim-sistemi-windows-ve-macos-uyumu)
