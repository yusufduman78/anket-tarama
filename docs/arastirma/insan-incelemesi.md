# İnsan İncelemesi (HITL) Akışı Araştırması

## İlgili issue ve tarih

- **İlgili issue:** [#18](https://github.com/yusufduman78/anket-tarama/issues/18) (bağlantılı issue'lar: [#1](https://github.com/yusufduman78/anket-tarama/issues/1), [#2](https://github.com/yusufduman78/anket-tarama/issues/2), [#3](https://github.com/yusufduman78/anket-tarama/issues/3), [#4](https://github.com/yusufduman78/anket-tarama/issues/4), [#14](https://github.com/yusufduman78/anket-tarama/issues/14), [#15](https://github.com/yusufduman78/anket-tarama/issues/15), [#17](https://github.com/yusufduman78/anket-tarama/issues/17), [#19](https://github.com/yusufduman78/anket-tarama/issues/19))
- **Tarih:** 2026-11-24

İşaretler: **[Kaynak]** proje içi doğrulanmış belge veya dış birincil belgeden aktarılan bilgi, **[Çıkarım]** kaynaklara dayanan teknik değerlendirme, **[Varsayım]** kurumdan henüz doğrulanmamış veya pilotta ölçülmemiş kabul, **[Öneri]** pilot ve sonraki aşamalar için önerilen akış veya tasarım.

## Araştırma sorusu

Otomatik kabul edilmeyen sayfa eşleme vakaları, ölçek satırları ve el yazısı alanları kurum içinde kim tarafından, hangi öncelik sırasıyla, hangi ekran bilgileri ve araçlarla incelenmeli; verilen kararlar `#17` çıktı şemasına nasıl yansıtılmalıdır?

## İncelenen kaynaklar ve yöntem

- **[Form envanteri](../form/README.md)** (`#1`) ve **[Pilot öncesi kurum bilgileri](kurum-bilgileri.md)** (`#14`): İncelenen boş formdaki 35 alan (4 üst kısa alan, 26 ölçek sorusu, 5 açık uçlu soru) ile ekip varsayımı olan sınav sonrası ~200 form hacmi için dayanak alındı.
- **[Ölçek tablosu işaret okuma notu](olcek-isaret-okuma.md)** (`#2`) ve **[Türkçe el yazısı tanıma notu](turkce-el-yazisi-tanima.md)** (`#3`): İncelemeye düşecek belirsiz, çoklu, silinmiş, sözlük dışı ve düşük güvenli vaka türleri için dayanak alındı.
- **[Örnekler ve başarı ölçütleri](ornekler-ve-basari-olcutleri.md)** (`#4`): Otomatik kabul kapsamı, otomatik kabullerde hata, inceleme vakalarını yakalama ve form başına inceleme sayısı ölçütleri için dayanak alındı.
- **[İki sayfanın aynı forma eşlenmesi](sayfa-eslestirme.md)** (`#15`): `eksik_sayfa`, `yinelenen_sayfa` ve `belirsiz_eslesme` sayfa düzeyi inceleme gerekçeleri için dayanak alındı.
- **[Okunan anket verisi çıktı biçimi](cikti-bicimi.md)** (`#17`): Katman A (alan bazlı uzun tablo) ile Katman B (form bazlı geniş tablo) alan tanımları ve `inceleme_karari` / `duzelten_kullanici` / `duzeltme_zamani_utc` / `kirpim_referansi` eşlemesi için dayanak alındı.
- **[Label Studio Belgeleri](https://labelstud.io/guide/)**: Hazır açık kaynak etiketleme/inceleme aracının yerel kurulum ve özelleştirilebilir arayüz seçenekleri için incelendi.

## Bulgular

### 1. İnceleme Gerekçelerinin Sınıfları ve Öncelik Sırası *(Çıkarım / Öneri)*

Tüm şüpheli vakaları düz bir liste halinde karışık sunmak operatörün bağlam değiştirmesine ve zaman kaybına yol açar. İnceleme kuyruğunun **yapısal hatadan içerik hatasına doğru 4 aşamalı öncelik sırasıyla** işlenmesi önerilir:

| Öncelik | Düzey | İnceleme Gerekçesi Kodu (`inceleme_gerekcesi`) | Kaynak / Tetikleyici | Operatör Eylemi *(Öneri)* |
| --- | --- | --- | --- | --- |
| **1** | **Sayfa / Form** | `eksik_sayfa`, `yinelenen_sayfa`, `belirsiz_eslesme`, `hizalama_hatasi`, `satir_sayisi_uyusmazligi` | `#15` sayfa eşleme veya `#2` hizalama/tablo çizgisi uyuşmazlığı | Önce sayfa çiftini doğrula, yinelenen kopyayı seç veya eksik sayfayı `görüntü eksik` olarak işaretle. Sayfa düzeyi çözülmeden alt alanlara geçilmez. |
| **2** | **Ölçek Satırı** | `coklu_isaret`, `belirsiz_isaret`, `silinmis_iptal_izi`, `kenara_tasma` | `#2` iki eşikli veya göreli baskınlık kararı belirsiz aralıkta | Kırpılmış satır görüntüsüne bakarak tek tuşla (`1`–`5`, `Boş`, `Çoklu/Geçersiz`, `Görüntü Eksik`) karar ver. |
| **3** | **Kısa El Yazısı** (`Bölümü`, `Programı`, `Uyruk`, `Cinsiyet`) | `kisaltma_eslestirme`, `sozluk_eslesmedi`, `dusuk_guven` | `#3` VLM çıktısı kurum sözlüğü eşiğinin altında veya boş/şüpheli | Kırpılmış alan görüntüsüne bakarak önerilen sözlük değerini onayla, açılır listeden seç veya metni düzelt. |
| **4** | **Açık Uçlu Yanıt** (`ACIK_01`–`ACIK_05`) | `dusuk_guven`, `kismen_okunabilir`, `okunaksiz`, `goruntu_eksik` | `#3` düşük güven, taşma, kırpılmış kutu veya okunaksız yazı | Kırpılmış yanıt kutusuyla metni karşılaştır, gerekirse düzelt veya `kısmen okunabilir` / `okunaksız` olarak işaretle. |

**[Çıkarım]** Aynı türdeki vakaların art arda (ör. önce tüm ölçek satırları, sonra tüm kısa alanlar) sunulması, operatörün tek bir zihinsel model ve aynı klavye kısayollarıyla çok daha hızlı karar vermesini sağlar.

### 2. İnceleme Ekranında Gösterilecek Bilgiler *(Öneri)*

Her inceleme kartında operatörün başka bir dosya açmadan karar verebilmesi için şu bilgiler yer almalıdır:

1. **Kırpılmış satır veya alan görüntüsü (`kirpim_referansi`):** Varsayılan odak görüntüsü; ölçekte tüm 5 seçenek sütunu ve soru metnini, el yazısında alan etiketini ve kutu çevresini biraz taşma payıyla (margin) gösterecek biçimde kırpılmalıdır (`#2`, `#3`).
2. **Tam sayfa bağlamı (`kaynak_goruntu`):** Tek tıkla/kısayolla açılabilen tam sayfa önizlemesi (komşu kutuya taşma, silgi izi veya üstteki satırla karışma şüphesi için).
3. **Alan kimliği ve soru metni:** `form_id`, `sayfa_no`, `alan_kodu` ve ilgili soru/alan başlığı (`#1` envanterinden).
4. **Önerilen değerler ve güven puanı:** `ham_deger`, varsa kısa alan sözlük önerisi (`norm_deger`), `durum` ve `guven_puani` (ayrıca `inceleme_gerekcesi` etiketi).
5. **Hızlı karar kontrolleri (klavye odaklı):**
   - `Onayla` (önerilen değeri kabul et),
   - `Düzelt` (ölçekte `1`–`5` tuşları; kısa alanda sözlükten otomatik tamamlama; açık uçluda metin kutusu),
   - `Boş` / `Çoklu` / `Okunaksız` / `Görüntü Eksik` durum düğmeleri,
   - `Atla / Üst İncelemeye Bırak` (operatör emin olamazsa ayrı kuyruğa alır).
6. **İlerleme göstergesi:** Kalan vaka sayısı ve aktif inceleme grubu (ör. `Ölçek: 14 / 62`).

### 3. Uçtan Uca Akış Adımları ve Karar Kaydının Çıktıya Yansıması (`#17`) *(Öneri)*

1. **Kuyruk oluşturma:** Okuma boru hattı (`#2`, `#3`, `#15`) çıktıyı [Katman A (Alan Bazlı Uzun Tablo)](cikti-bicimi.md#4-aday-şema-alan-tanımları-katman-a--uzun-tablo-öneri) biçiminde yazar. `inceleme_karari = insan incelemesi gerekli` olan tüm satırlar öncelik sırasına göre inceleme kuyruğuna alınır.
2. **Oturum ve yetki:** Operatör kurum içi yetkili ortamda (`#19`) kendi kurum içi kullanıcı kimliğiyle (`duzelten_kullanici`, ör. `op_01`) oturum açar.
3. **Karar işleme (değişmez ham kayıt kuralı):**
   - `ham_deger` ve `guven_puani` **asla üzerine yazılmaz**; böylece model performansı sonradan `#4` ölçütleriyle yeniden denetlenebilir.
   - Operatör önerilen değeri olduğu gibi kabul ederse `son_deger` kesinleşir ve `inceleme_karari = incelemede onaylandi` kaydedilir.
   - Operatör değeri veya durumu değiştirirse `son_deger` ve gerekirse `durum` güncellenir, `inceleme_karari = incelemede duzeltildi` kaydedilir.
   - Her iki durumda da `duzelten_kullanici` ve ISO 8601 UTC zaman damgası (`duzeltme_zamani_utc`) otomatik yazılır.
4. **Kapanış ve Katman B üretimi:** Kuyrukta açık `insan incelemesi gerekli` kaydı kalmadığında (veya kurum onayıyla çözülemeyenler açıkça `belirsiz`/`okunaksız` işaretlenerek kapatıldığında) Katman A'dan analiz teslimatı olan **Katman B (Form Bazlı Geniş Tablo)** deterministik olarak üretilir (`#17`).

### 4. Sınav Başına (~200 Form) İş Yükü Kestirimi *(Varsayım — ölçülmemiş tahmin)*

**[Kaynak: #1, #14]** İncelenen boş formda form başına **35 alan** (4 üst kısa alan + 26 ölçek sorusu + 5 açık uçlu soru) vardır. Ekip varsayımı olan **200 formluk** tek sınav sonrası toplu okumada toplam **7.000 alan** (800 üst alan, 5.200 ölçek satırı, 1.000 açık uçlu alan) işlenir.

**[Varsayım — ölçülmemiş]** Gerçek inceleme yönlendirme oranları ve alan başı inceleme süreleri pilotta (`#4`) ölçülene kadar, kapasite planlaması için üç parametrik senaryo kestirimi aşağıdadır *(sayfa düzeyi istisnalar hariç)*:

| Senaryo *(varsayım)* | Ölçek Yönlendirme (% / adet) | Kısa Alan Yönlendirme (% / adet) | Açık Uçlu Yönlendirme (% / adet) | Toplam İncelenecek Alan | Tahmini Operatör Süresi *(varsayım)* |
| --- | --- | --- | --- | --- | --- |
| **İyimser (düşük yük)** | %2 (~104 satır) | %5 (~40 alan) | %10 (~100 alan) | **~244 alan** (~1.2 alan/form) | **~25–40 dk** *(ölçek ~4 sn, kısa ~6 sn, açık uçlu ~12–15 sn)* |
| **Orta (temel planlama)** | %5 (~260 satır) | %15 (~120 alan) | %25 (~250 alan) | **~630 alan** (~3.2 alan/form) | **~1.5–2 saat** *(aynı birim süre varsayımıyla)* |
| **Yüksek (zor baskı/yazı)** | %10 (~520 satır) | %30 (~240 alan) | %40 (~400 alan) | **~1.160 alan** (~5.8 alan/form) | **~2.5–3.5 saat** *(tek operatörle)* |

**[Çıkarım]** 200 formun tamamen elle veri girişine kıyasla, orta senaryoda bile 1–2 saatlik tek kişilik inceleme yükü anlamlı bir zaman kazancı sağlayabilir; ancak bu varsayım pilotta ölçülecek gerçek yönlendirme oranı ve kurumun ayırabileceği operatör süresiyle (`#14`) doğrulanmalıdır.

### 5. İnceleme Aracı Seçenekleri *(Kaynak + Çıkarım)*

Tüm seçenekler `AGENTS.md` / `CONTRIBUTING.md` gereği **kurum içi yetkili ortamda tamamen yerel (çevrimdışı)** çalışmalıdır (`#19`).

| Seçenek | Artıları | Eksileri / Sınırlamalar | Uygunluk Değerlendirmesi *(Öneri)* |
| --- | --- | --- | --- |
| **A) Basit E-Tablo (Excel / LibreOffice Calc) + Görsel Klasörü** | Sıfır yazılım geliştirme maliyeti; kurum çalışanlarının alışık olduğu arayüz. | Operatör her şüpheli satırda ayrı kırpım dosyasını elle açmak zorunda kalır; 250–1.000 vakada hız ciddi düşer ve yanlış satıra yazma riski yüksektir. | Yalnızca çok küçük pilot denemelerinde (ör. 10–20 form) geçici çözüm olarak uygundur. |
| **B) Hazır Açık Kaynak Etiketleme Aracı** *(ör. [Label Studio](https://labelstud.io/guide/) yerel kurulum)* | Yerel/offline çalışabilir; görüntü + metin/seçenek şablonu ve kullanıcı kaydı hazırdır; geliştirme süresi kısadır. | Varsayılan akış ML veri seti etiketlemeye yöneliktir; 4 aşamalı anket inceleme önceliği, kurum sözlüğü otomatik tamamlama ve doğrudan Katman A/B dışa aktarımı için uyarlama ve bakım (sunucu/veritabanı) gerekir. | Pilotta hızlı prototip veya bağımsız sentetik etiketleme (`#4`) için güçlü adaydır. |
| **C) İncelemeye Özel Hafif Yerel Web / Masaüstü Arayüzü** *(Katman A CSV/JSONL okuyup yazan)* | Doğrudan bu projenin 4 öncelikli kuyruğuna, tek tuşlu ölçek kısayollarına (`1`–`5`), kısa alan sözlük önerisine ve Katman A/B şemasına (`#17`) göre tasarlanır; haricî servis veya karmaşık veritabanı gerektirmez. | İlk geliştirme ve test maliyeti vardır (ancak kapsam dar ve yerel bir arayüzle sınırlıdır). | Üretim ve düzenli sınav sonrası 200 formluk toplu akış için **en hızlı operatör deneyimini** sunan adaydır. |

## Belirsizlikler ve açık sorular

Aşağıdaki noktalar kurumdan (`#14`, `#19`) ve pilot ölçümlerinden (`#4`) doğrulanmadan kesinleştirilmemelidir:

1. **İnceleme kapasitesi ve teslim süresi (`#14`):** Sınav sonrası 200 formun incelemesine kaç kişi ve toplam kaç saat ayrılabilir? Sonuçların aynı gün mü yoksa birkaç gün içinde mi hazır olması gerekiyor?
2. **Kurumun belirsiz/iptal edilmiş işaret kuralları (`#14`):** Üstü çizilip başka seçeneğe konan işaretler operatör tarafından geçerli tek seçim mi sayılacak, yoksa o satır geçersiz/çoklu mu bırakılacak?
3. **Çift göz / üst onay gereksinimi:** Operatörün emin olamadığı (`kısmen okunabilir`, `belirsiz`) vakalar için ikinci bir inceleyici veya sorumlu onayı gerekiyor mu?
4. **Yetkili ortam ve erişim kontrolü (`#19`):** İnceleme ekranını kullanacak operatörlerin tam sayfa ham görüntülere (`kaynak_goruntu`) erişim sınırları ve oturum kaydı (`duzelten_kullanici`) kurumun veri güvenliği politikasına nasıl bağlanacak?
5. **Gerçek yönlendirme oranları (`#4`):** Bölüm 4'teki %2–%40 aralığı ölçülmemiş varsayımdır; gerçek oranlar sentetik pilot testinde belirlenecektir.

## Karara etkisi

- Bu not, üretimde kullanılacak insan incelemesi aracı ve operatör akışı için açılacak **karar kaydına (ADR)** girdi sağlar; şu aşamada herhangi bir araç ekip kararı olarak kabul edilmemiştir.
- **Bağlantılı sonraki adımlar:**
  - `#14` kapsamında operatör sayısı ve ayrılabilir süre netleştiğinde Bölüm 4'teki iş yükü tablosu ve `#4` otomatik kabul eşikleri bu kapasiteye göre ayarlanmalıdır.
  - `#19` kapsamında operatör yetkileri ve ham/kırpım görüntülerinin saklama süresi tanımlanmalıdır.
  - Pilot aşamasında önce sentetik formlarla (`#4`) gerçek yönlendirme oranı ve vaka başı inceleme süresi ölçülerek Seçenek B (hazır araç) ile Seçenek C (özel hafif yerel arayüz) arasında karar verilmelidir.
