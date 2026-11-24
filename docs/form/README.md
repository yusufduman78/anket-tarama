# Form envanteri

24 Kasım 2026'da paylaşılan iki boş **Öğrenci Memnuniyet ve Katılım Anketi** fotoğrafı incelendi. Aşağıdaki sayfa sırası başlık ve tablo akışına dayanır. Fotoğraflarda basılı sayfa numarası veya sürüm kodu görünmüyor. [Issue #1](https://github.com/yusufduman78/anket-tarama/issues/1)

| Sayfa | Bölüm | Doğrulanan yapı |
| --- | --- | --- |
| 1 | Başlık ve üst bilgiler | Sırayla **Bölümü**, **Programı**, **Uyruk** ve **Cinsiyet**. Her alan ayrı bir satırda ve yazma alanı etiketin sağında. |
| 1 | Önem Ölçeği | Solda soru sütunu, sağda beş işaret hücresi. Başlıkların altında 15 soru satırı var. |
| 2 | Önem Ölçeği devamı | Üstte aynı başlıklar ve 11 soru satırı var. |
| 2 | Açık uçlu bölüm | Solda beş soru, sağda her soruya karşılık gelen geniş bir yazma alanı var. |

Bu örnek 4 üst bilgi alanı, 26 ölçek sorusu ve 5 açık uçlu soru içeriyor. Ölçek tablosunda iki sayfa toplamında 130 işaret hücresi var. Üst bilgi bölümünde ad veya soyad alanı bulunmuyor.

## Düzenlenebilir kaynak ve sayfalama

24 Kasım 2026’da paylaşılan `Öğrenci Anketi.docx` dosyasında üst alanlar ve 26 ölçek sorusu aynı düzenlenebilir tabloda yer alıyor. Beş açık uçlu soru ayrı bir tabloda. Alan adları, soru sırası ve beş seçenek başlığı fotoğraflardaki form ile eşleşiyor. [Kaynak dosya kontrolü](https://github.com/yusufduman78/anket-tarama/issues/14#issuecomment-7131269987)

Fotoğraflarda ilk sayfa 15. soruyla bitiyor ve ikinci sayfa ölçek başlığı ile 16. sorudan başlıyor. Word dosyasının kayıtlı sayfa geçişi buna uyuyor. LibreOffice ile A4 PDF’ye dönüştürüldüğünde iki sayfa oluştu. Tekrar eden başlık ilk sayfanın sonuna geçti ve 16. soru iki sayfaya bölündü. Bu çıktı, aynı form içeriğinin farklı sayfalara dağılabildiğini gösteren bir pilot örneği olarak kullanılabilir. Fotoğraflardaki 15 + 11 ayrımı o baskıya aittir. [Pilot ölçütleri](../arastirma/ornekler-ve-basari-olcutleri.md#sayfa-geçişi-senaryoları)

## Ölçek seçenekleri

Her iki sayfada soldan sağa aynı sıra kullanılıyor.

1. Kesinlikle katılıyorum
2. Katılıyorum
3. Fikrim yok
4. Katılmıyorum
5. Kesinlikle katılmıyorum

Form yönergesi her soru için görüşü en iyi yansıtan seçeneğin işaretlenmesini istiyor. Yukarıdaki numaralar envanterdeki sütun sırasıdır. Fotoğrafta seçeneklerin sayısal puanı veya belirli bir işaret biçimi görünmüyor.

## Soru sırası

Aşağıdaki numaralar ve konu adları bu örnekteki satırları eşleştirmek için kullanılır. Ölçek soruları form üzerinde numaralandırılmamış.

| Sayfa 1 | Konu | Sayfa 2 | Konu |
| --- | --- | --- | --- |
| 1 | Enstitünün parçası olma | 16 | Bilgi işlem hizmetleri |
| 2 | Enstitüde değerli hissetme | 17 | Temizlik hizmetleri |
| 3 | Enstitüye değer katma çabası | 18 | Uzaktan Öğretim Sistemi |
| 4 | Enstitünün saygınlığı | 19 | Kamuoyunu bilgilendirme hizmetleri |
| 5 | Enstitünün yönetimi | 20 | Öğrenci sorunlarına duyarlılık |
| 6 | Aidiyeti güçlendiren etkinlikler | 21 | Dezavantajlı gruplara ve özel gereksinimli bireylere yönelik hizmetler |
| 7 | Kalite çalışmalarının yürütülmesi | 22 | Araştırmacı öğrenciyi teşvik |
| 8 | Karar süreçlerine öğrenci katılımı | 23 | Girişimci ve yenilikçi öğrenciyi teşvik |
| 9 | Öğrenci ve yönetim iş birliği | 24 | Eğitimin beklentileri karşılaması |
| 10 | Öğrenciler arası iş birliği | 25 | Lisansüstü programdan memnuniyet |
| 11 | Öğrenci ve personel iş birliği | 26 | Enstitüden memnuniyet |
| 12 | Akademik danışmanlık | | |
| 13 | Eğitim ve öğretim hizmetleri | | |
| 14 | Uzaktan eğitim teknik destek hizmetleri | | |
| 15 | İdari hizmetler | | |

Açık uçlu sorular, ikinci sayfada yukarıdan aşağıya şu konuları soruyor.

1. Öğrenim görülen programda açılması istenen ders
2. Bilişim Enstitüsü altında açılması istenen program
3. Enstitüde en çok beğenilen konu
4. Enstitüde en çok beğenilmeyen konu
5. Enstitüde değiştirilmesi istenen konu

## Hücre sınırları ve pilot etkisi

- Ölçek tablosunda tek satıra sığan temizlik ve idari hizmetler sorularının hücreleri, birden fazla satıra yayılan aidiyet ve bilgilendirme sorularının hücrelerinden daha kısa. Seçenek sütunları da eşit genişlikte değil. Örneğin **Fikrim yok** sütunu yanındakilerden belirgin biçimde dar.
- Açık uçlu yazma alanları kendi tablosunda, sorularla aynı satırı paylaşır. Bu tablonun satır sınırları ölçek tablosundan bağımsız değerlendirilir.
- Pilot, değişken satır yüksekliklerinde ve sütun genişliklerinde doğru hücrenin bulunmasını ölçmeli. İlk karşılaştırma için sayfayı başlığı veya bölüm düzeniyle tanıma, sütunları seçenek başlıklarına bağlama ve her satırı görünen tablo sınırlarıyla eşleme önerilir. Bu fotoğraflardan alınan piksel koordinatları örneğe özgüdür. [Pilot ölçütleri](../arastirma/ornekler-ve-basari-olcutleri.md)

## Açık noktalar

- Proje sahibi, okuma performansını artırmak için formun görsel yerleşiminde küçük değişiklikler yapılabileceğini bildirdi. Mevcut düzen pilotun başlangıç örneği olarak kayıtlı. [Baskı düzeni önerisi](../arastirma/form-baski-duzeni.md)
- Bu fotoğraflar tek bir düzeni gösteriyor. Başka baskı veya soru değişikliklerinin satır sırası ve sayfa düzenine etkisi için başka bir boş örnek gerekli.
- İki sayfanın çift taraflı mı yoksa ayrı kâğıtlarda mı toplandığı ve taramada aynı forma nasıl bağlanacağı doğrulanacak.
- Kurumun kullandığı işaret türleri, iptal edilmiş işaretlerin yorumu ve gerçek tarama cihazı ile çözünürlük pilot öncesi netleştirilecek.
