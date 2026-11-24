# Form envanteri

İlk proje tanımına göre formda şu bölümler var. Alan adları, seçeneklerin sırası ve sayfa yapısı boş form üzerinden doğrulanacak.

| Bölüm | İlk tarif | Doğrulanacak ayrıntılar |
| --- | --- | --- |
| Üst bilgiler | El yazısıyla doldurulan kısa alanlar | Boş formdaki gerçek alan adları, yerleri ve doldurma biçimi |
| Ölçek tablosu | Solda soru sütunu, sağda seçenek sütunları | Satır sayısı, seçenek sırası ve beklenen işaret türleri |
| Açık uçlu bölüm | Soruların karşısında el yazısı yanıt alanları | Alan sınırları, sayfalar arası devam ve soru eşleşmesi |

## Doğrulanacak form ayrıntıları

- **Üst bilgi alanları.** El yazısı araştırmasında `Bölümü`, `Programı`, `Uyruğu` ve `Cinsiyeti` alanları bildirildi. İlk tarifte ad ve soyad da geçiyordu. Boş şablon geldiğinde alan listesini ve ad veya soyad alanı bulunup bulunmadığını şablondan doğrula. [PR #9](https://github.com/yusufduman78/anket-tarama/pull/9)
- **Ölçek tablosunda değişken boyut.** Proje sahibine göre soru uzunluğuyla hücre boyutları değişebilir. Kısa ve birden fazla satıra yayılan soruları karşılaştır. Soru satırı sınırlarını, seçenek başlıklarının sırasını ve varsa bölünmüş veya birleşik hücreleri kaydet. Bir örnekte ölçülen konumları o örneğe ait olarak işaretle. [Issue #1](https://github.com/yusufduman78/anket-tarama/issues/1)
- **Sayfalar ve sürümler.** Sayfa sayısını, form kodunu veya tarihini ve varsa baskı düzeni farklarını kaydet. Birden fazla örnek bulunursa hangi alanların ve başlıkların aynı kaldığını, hangilerinin yer değiştirdiğini belgeye ekle.

Gözlemleri kaynak formun sürümü ve ilgili issue ile ilişkilendir. Buraya yalnızca sentetik örnekler veya paylaşımına izin verilmiş boş şablonlar eklenebilir.
