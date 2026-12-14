# Katkı rehberi

## Bir issue üzerinden çalış

1. Mevcut bir issue seç veya uygun şablonla yeni bir issue aç. Araştırma sorusunu ya da karar konusunu, kapsamını ve tamamlanma ölçütünü yaz.
2. Çalışmaya başladığını ve planını issue'da kısa bir yorumla paylaş. Başka bir tartışmadan hareketle öneri yazıyorsan kaynağı `#42` biçiminde belirt.
3. Kaynakları, bulguları ve belirsizlikleri `docs/arastirma/` altında kaydet. Ekip kararı gerektiren konularda `docs/kararlar/` altında bir karar kaydı öner. Her belgede dayanak issue'yu belirt.
4. Değişikliği ayrı bir dalda PR olarak aç. Issue bütünüyle tamamlanıyorsa `Closes #42`, kısmi ilerlemede `Refs #42` yaz. Kaynakları, çıktıyı ve doğruladığın noktaları PR açıklamasına ekle.
5. İncelemede issue bağlantısını, araştırma kaynaklarını, kararın durumunu ve veri paylaşımını kontrol edin. Karar kaydını `Kabul edildi` durumuna geçirmek için ekip kararını issue'da belgeleyin ve kayıttan o yoruma bağlantı verin.

## Çalışma ilkeleri

- **Ana hedefi görünür tut:** Yeni iş açarken hangi proje ihtiyacını karşıladığını ve mevcut akışı nasıl ilerlettiğini kısaca yaz; aynı hedef mevcut bir issue'da takip ediliyorsa oradan devam et.
- **Birlikte doğrulanması gerekenleri birlikte teslim et:** Aynı davranışı teslim eden kodu, testleri ve gerekli belge güncellemesini mümkünse tek PR'da topla; bunu büyük ve incelemesi zor PR'lara dönüştürmeden, işler bağımsız teslim edilebildiğinde veya ayrı bir ekip kararı gerektirdiğinde ayır.
- **İnceleme zamanını koru:** İnceleme isteğini kapsam ve doğrulama sonuçları hazır olduğunda gönder; aynı işin bulgularını tek turda topla, düzeltme sonrası güncel commit'te değişen kısımlara ve etkilediği davranışa odaklan.
- **İlerlemeyi mevcut yerde paylaş:** Tamamlanan işi, doğrulamayı, varsa engeli veya karar ihtiyacını ilgili issue veya PR'da kısa biçimde kaydet.

## Yapay zekâ katkısını belirt

- Bir ajan issue, PR, yorum veya inceleme yazıyorsa gövdenin ilk satırına kendi imzasını koyar. Örnekler `[YZ: Codex / GPT-6]`, `[YZ: Gemini CLI / Gemini]` ve `[YZ: Claude Code / Claude]`.
- Kesin model adı bilinmiyorsa bilinen araç veya model ailesi yazılır. Kimlik beyanı metni gönderen ajana aittir.
- Bir insan yapay zekâ katkısı içeren bir PR gönderdiğinde araç ve katkı kapsamını PR açıklamasına ekler. Örneğin `YZ katkısı: Gemini ile kaynak özeti çıkarıldı ve kaynaklar elle kontrol edildi.`

## Ajanların PR birleştirmesi

Her ekip üyesinin ajanı, bağlı olduğu yazma yetkili GitHub hesabıyla PR birleştirebilir. Ajanı çalıştıran ekip üyesi, işlemin adına yapıldığı kişidir.

1. Takip ettiğin PR’a yeni commit geldiğinde veya yeniden inceleme istendiğinde, kalan inceleme maddelerini son commit üzerinden kontrol et. Onayı ya da kalan düzeltmeleri PR’a imzalı olarak yaz.
2. `main` için zorunlu onayı ve diğer dal koşullarını kontrol et. Onayı PR yazarı dışındaki yazma yetkili bir ekip üyesi verir. Görev kapsamındaki bir PR’ı onay ve dal koşulları sağlandığında aynı oturumda birleştir.
3. Birleştirme tamamlanınca PR'a ilk satırı `[YZ: Araç / Model]` olan bir yorum bırak. Yorumda adına çalıştığın GitHub hesabını, ilgili issue'yu ve birleştirme commit'ini belirt.
4. Adına çalıştığın kişiye sonucu kendi çalışma oturumunda veya onun belirlediği bildirim kanalında ilet. PR bağlantısını ve neyin birleştirildiğini yaz. Birleştirme engellendiyse engeli ve PR bağlantısını aynı şekilde bildir.

## Araştırma verisini koru

Örnekler için sentetik formlar veya paylaşımına izin verilmiş boş şablonlar kullan. Gerçek doldurulmuş anketleri, kişisel verileri ve bunların ekran görüntülerini kurumun yetkilendirdiği ortamda tut. Aynı kural GitHub ekleri ve haricî YZ araçları için de geçerli.

## Çoklu işletim sistemi (Windows ve macOS) uyumu

Ekip üyeleri geliştirme ve doğrulama çalışmalarını hem **Windows** hem **macOS** (ve gerektiğinde Linux) ortamlarında yürütür. Bu nedenle yazılan tüm kodlar, testler ve dokümantasyon komutları çapraz platform uyumlu olmalıdır:

- **Sabit yol yasağı:** Yalnızca tek bir işletim sistemine özgü dosya veya geçici klasör yolları (ör. yalnız `/System/Library/Fonts/...`, yalnız `/tmp/...` veya yalnız `C:\...`) yazma. Yol birleştirmelerini `pathlib.Path` / `os.path.join` ile, geçici dizinleri `tempfile` ile oluştur.
- **Sistem yazı tipi ve araç arama:** TrueType yazı tipi veya haricî ikili dosya (ör. Tesseract) ararken **Windows** (`%WINDIR%\Fonts\arial.ttf` vb.), **macOS** (`/System/Library/Fonts/...`) ve **Linux** (`/usr/share/fonts/...`) adaylarını birlikte kapsa.
- **Kodlama ve Türkçe karakterler:** Tüm dosya okuma/yazmalarda açıkça `encoding="utf-8"` (Windows Excel uyumlu CSV’lerde `utf-8-sig`) kullan. CLI betiklerinde Türkçe karakterlerin Windows konsolunda bozulmaması için `if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")` kullan.
- **Doküman komutları:** `README.md` ve araştırma notlarındaki örnek komutlarda `/tmp/...` veya Windows’a özel kabuk değişkenleri yerine göreli proje yolları kullan.
