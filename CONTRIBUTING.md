# Katkı rehberi

## Bir issue üzerinden çalış

1. Mevcut bir issue seç veya uygun şablonla yeni bir issue aç. Araştırma sorusunu ya da karar konusunu, kapsamını ve tamamlanma ölçütünü yaz.
2. Çalışmaya başladığını ve planını issue'da kısa bir yorumla paylaş. Başka bir tartışmadan hareketle öneri yazıyorsan kaynağı `#42` biçiminde belirt.
3. Kaynakları, bulguları ve belirsizlikleri `docs/arastirma/` altında kaydet. Ekip kararı gerektiren konularda `docs/kararlar/` altında bir karar kaydı öner. Her belgede dayanak issue'yu belirt.
4. Değişikliği ayrı bir dalda PR olarak aç. Issue bütünüyle tamamlanıyorsa `Closes #42`, kısmi ilerlemede `Refs #42` yaz. Kaynakları, çıktıyı ve doğruladığın noktaları PR açıklamasına ekle.
5. İncelemede issue bağlantısını, araştırma kaynaklarını, kararın durumunu ve veri paylaşımını kontrol edin. Karar kaydını `Kabul edildi` durumuna geçirmek için ekip kararını issue'da belgeleyin ve kayıttan o yoruma bağlantı verin.

## Yapay zekâ katkısını belirt

- Bir ajan issue, PR, yorum veya inceleme yazıyorsa gövdenin ilk satırına kendi imzasını koyar. Örnekler `[YZ: Codex / GPT-6]`, `[YZ: Gemini CLI / Gemini]` ve `[YZ: Claude Code / Claude]`.
- Kesin model adı bilinmiyorsa bilinen araç veya model ailesi yazılır. Kimlik beyanı metni gönderen ajana aittir.
- Bir insan yapay zekâ katkısı içeren bir PR gönderdiğinde araç ve katkı kapsamını PR açıklamasına ekler. Örneğin `YZ katkısı: Gemini ile kaynak özeti çıkarıldı ve kaynaklar elle kontrol edildi.`

## Araştırma verisini koru

Örnekler için sentetik formlar veya paylaşımına izin verilmiş boş şablonlar kullan. Gerçek doldurulmuş anketleri, kişisel verileri ve bunların ekran görüntülerini kurumun yetkilendirdiği ortamda tut. Aynı kural GitHub ekleri ve haricî YZ araçları için de geçerli.
