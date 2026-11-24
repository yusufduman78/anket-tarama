# Gerçek formların işlenme ortamı ve veri gizliliği süreci

## İlgili issue ve tarih

- **İlgili issue:** [#19](https://github.com/yusufduman78/anket-tarama/issues/19)
- **Bağlantılı belgeler ve issue'lar:** [AGENTS.md](../../AGENTS.md), [CONTRIBUTING.md](../../CONTRIBUTING.md), [#1](https://github.com/yusufduman78/anket-tarama/issues/1) ([Form envanteri](../form/README.md)), [#3](https://github.com/yusufduman78/anket-tarama/issues/3) ([Türkçe el yazısı tanıma](turkce-el-yazisi-tanima.md)), [#4](https://github.com/yusufduman78/anket-tarama/issues/4) ([Örnekler ve başarı ölçütleri](ornekler-ve-basari-olcutleri.md)), [#14](https://github.com/yusufduman78/anket-tarama/issues/14) ([Pilot öncesi kurum bilgileri](kurum-bilgileri.md)), [#15](https://github.com/yusufduman78/anket-tarama/issues/15) ([Sayfa eşleme](sayfa-eslestirme.md)), [#17](https://github.com/yusufduman78/anket-tarama/issues/17) ([Çıktı biçimi](cikti-bicimi.md)), [#18](https://github.com/yusufduman78/anket-tarama/issues/18) ([İnsan incelemesi akışı](insan-incelemesi.md)), [#34](https://github.com/yusufduman78/anket-tarama/issues/34), [#35](https://github.com/yusufduman78/anket-tarama/issues/35)
- **Tarih:** 2026-11-24

İşaretler: **[Doğrulanmış Kural]** `AGENTS.md` ve `CONTRIBUTING.md` içinde ekipçe kesinleştirilmiş bağlayıcı proje kuralı, **[Gözlem — #1]** boş form fotoğraflarından ve Word kaynağından doğrulanan yapı, **[Kaynak]** doğrudan okunan mevzuat veya resmi araç belgesinden aktarılan bilgi, **[Çıkarım]** kaynaklara ve form yapısına dayanan teknik değerlendirme, **[Varsayım — Kurumdan Doğrulanacak]** kurumun veri sorumlusu veya bilgi işlem birimi tarafından henüz teyit edilmemiş çalışma kabulü, **[Öneri]** pilot ve üretim aşaması için önerilen teknik/idari tedbir. Bu belgede gerçek doldurulmuş form verisi yoktur; yalnızca kavramsal ve sentetik örnekler (`op_01`, `ANK-20261124-0001` vb.) kullanılır.

> **Kapsam notu:** Bu belge bağlayıcı bir hukuki mütalaa değildir; 6698 sayılı Kanun maddeleri çerçevesinde teknik ve idari önlemleri yapılandırmak ve kurumun veri sorumlusuyla doğrulanacak noktaları kayıt altına almak için hazırlanmıştır.

## Araştırma sorusu

Pilot ve sonraki aşamalarda gerçek doldurulmuş anket formları hangi yetkili ortamda, kimler tarafından, hangi saklama süreleri ve araç sınırlarıyla işlenmeli; projede hâlihazırda doğrulanmış kurallar ile kurumun veri sorumlusundan doğrulanacak varsayımlar nelerdir?

## İncelenen kaynaklar ve yöntem

### Proje içi dayanaklar

- **[AGENTS.md](../../AGENTS.md)** ve **[CONTRIBUTING.md](../../CONTRIBUTING.md)**: Gerçek doldurulmuş anketlerin, kişisel verilerin ve bunların ekran görüntülerinin kurumun yetkilendirdiği ortamda tutulması; Git deposuna, GitHub eklerine ve haricî YZ araçlarına yüklenmemesi kuralları için dayanak alındı.
- **[Form envanteri](../form/README.md)** (`#1`), **[Türkçe el yazısı tanıma](turkce-el-yazisi-tanima.md)** (`#3`) ve **[Örnekler ve başarı ölçütleri](ornekler-ve-basari-olcutleri.md)** (`#4`): İncelenen formda ad ve soyad alanı olmamasına karşın 4 kısa el yazısı alanı (`Bölümü`, `Programı`, `Uyruk`, `Cinsiyet`) ve 5 açık uçlu alan bulunması, el yazısının dolaylı tanımlayıcı olabilmesi ve pilotun sentetik formlarla yürütülmesi kabulleri için dayanak alındı.
- **[Pilot öncesi kurum bilgileri](kurum-bilgileri.md)** (`#14`), **[Sayfa eşleme](sayfa-eslestirme.md)** (`#15`), **[Çıktı biçimi](cikti-bicimi.md)** (`#17`) ve **[İnsan incelemesi akışı](insan-incelemesi.md)** (`#18`): ~200 formluk toplu okuma hacmi, 4 GB VRAM yerel donanım varsayımı, `form_id`/`kaynak_goruntu`/`kirpim_referansi` alanları ile Katman A ve Katman B çıktı ayrımı için dayanak alındı.

### Dış birincil kaynaklar

Tüm dış kaynaklar doğrudan okunarak doğrulandı.

| # | Kaynak | Doğrudan desteklediği nokta |
| --- | --- | --- |
| K1 | **6698 sayılı Kişisel Verilerin Korunması Kanunu (KVKK)** ([Mevzuat Bilgi Sistemi](https://www.mevzuat.gov.tr/mevzuat?MevzuatNo=6698&MevzuatTur=1&MevzuatTertip=5) · [Resmî PDF](https://www.mevzuat.gov.tr/MevzuatMetin/1.5.6698.pdf)) | Madde 3(1)(b) ve (d) (anonim hâle getirme ve kimliği belirli veya *belirlenebilir* gerçek kişiye ilişkin kişisel veri tanımı), Madde 4(2)(ç) ve (d) (amaçla sınırlılık/ölçülülük ve gerekli süre kadar muhafaza), Madde 6 (özel nitelikli kişisel veriler — 7499 sayılı Kanun değişikliğiyle güncel), Madde 7(1) (işleme sebebi ortadan kalkınca silme, yok etme veya anonim hâle getirme), Madde 8–9 (üçüncü kişilere ve yurt dışına aktarım şartları) ve Madde 12 (veri sorumlusunun teknik/idari tedbir yükümlülüğü, denetim ve görev sonrasında da süren sır saklama yükümlülüğü). |
| K2 | **Ollama Belgeleri (`Local FAQ`)** ([docs.ollama.com/faq](https://docs.ollama.com/faq) · [`docs/faq.mdx`](https://github.com/ollama/ollama/blob/main/docs/faq.mdx)) | `OLLAMA_NO_CLOUD=1` ortam değişkeni veya `~/.ollama/server.json` içinde `"disable_ollama_cloud": true` ile bulut modellerinin ve web aramasının devre dışı bırakılması; sunucunun varsayılan olarak `127.0.0.1:11434` üzerinde dinlemesi (`OLLAMA_HOST`). |
| K3 | **Hugging Face Hub Ortam Değişkenleri Belgesi** ([`environment_variables`](https://huggingface.co/docs/huggingface_hub/en/package_reference/environment_variables)) | Dosyalar yerel önbellekte bulunsa bile `hf_hub_download` çağrısının yeni sürüm kontrolü için HTTP isteği tetiklediği; tüm dış HTTP çağrılarını kapatmak için `HF_HUB_OFFLINE=1` ayarlanması gerektiği. |
| K4 | **Label Studio Yapılandırma Kaynağı** ([`base.py`](https://github.com/HumanSignal/label-studio/blob/develop/label_studio/core/settings/base.py)) | Community sürümünde `COLLECT_ANALYTICS` ayarının varsayılan olarak `True` tanımlı olduğu; yerel kullanımda telemetriyi kapatmak için `COLLECT_ANALYTICS=False` ortam değişkeninin açıkça verilmesi gerektiği. |

## Bulgular

### 1. Doğrulanmış kurallar ile varsayım sınırının özeti

| Konu | Projede Doğrulanmış Kural / Gözlem | Kurumdan Doğrulanacak Varsayım / Öneri |
| --- | --- | --- |
| **Veri paylaşım sınırı** | **[Doğrulanmış Kural]** Gerçek doldurulmuş anketler, kişisel veriler ve bunların ekran görüntüleri Git deposuna, GitHub issue/PR/yorumlarına ve haricî YZ araçlarına yüklenemez ([AGENTS.md](../../AGENTS.md), [CONTRIBUTING.md](../../CONTRIBUTING.md)). | — |
| **Pilot ve prototip verisi** | **[Doğrulanmış Kural]** Pilot hazırlığı (`#4`, `#34`, `#35`) yalnızca sentetik örnekler ve paylaşımına izin verilmiş boş şablonla yürütülür ([Kurum bilgileri](kurum-bilgileri.md)). | Gerçek doldurulmuş formlarla doğrulamaya izin verilirse bunun kurum içinde kimlerle ve hangi tarihte yapılacağı henüz belirlenmemiştir (`#4`). |
| **Formdaki alan yapısı** | **[Gözlem — #1]** Boş formda ad ve soyad alanı yoktur; 1. sayfada 4 kısa el yazısı alanı (`Bölümü`, `Programı`, `Uyruk`, `Cinsiyet`), 2. sayfada 5 açık uçlu alan ve 26 ölçek sorusu vardır. | Katılımcıların açık uçlu alanlara isteğe bağlı ad, ders/hoca adı veya özel nitelikli bilgi yazıp yazmadığı henüz görülmemiştir. |
| **Yetkili ortam ve donanım** | **[Doğrulanmış Kural]** Gerçek formlar kurumun yetkilendirdiği ortamda tutulur; ancak bu ortamın nerede olduğu henüz tanımlı değildir. | **[Varsayım — Kurumdan Doğrulanacak]** 4 GB VRAM GPU'lu kurum bilgisayarı veya kurum içi sunucu (`#14`), disk şifreleme ve ağ izolasyonu koşulları henüz teyit edilmemiştir. |
| **Operatör ve erişim rolleri** | — | **[Varsayım — Kurumdan Doğrulanacak]** `#18` incelemesini yapacak personel sayısı, çıkar çatışması kuralı ve yetki sınırları kurumdan yanıt beklemektedir (`#14`). |
| **Saklama süresi ve imha** | — | **[Varsayım — Kurumdan Doğrulanacak]** Ham taranmış görüntülerin (`kaynak_goruntu`), kırpımların (`kirpim_referansi`), Katman A/B tablolarının (`#17`) ve fiziksel kâğıtların kesin saklama süreleri kurum politikasına göre netleştirilecektir. |

### 2. Neden ad ve soyad olmayan anket kişisel veri kapsamındadır?

- **[Kaynak K1: KVKK m. 3/1-d]** Kişisel veri yalnızca adı ve soyadı değil, *"kimliği belirli veya **belirlenebilir** gerçek kişiye ilişkin her türlü bilgiyi"* kapsar.
- **[Gözlem — #1 / Çıkarım — #3]** İncelenen formda doğrudan ad/soyad alanı bulunmasa da gerçek doldurulmuş bir nüsha üç farklı yoldan kişiyi belirlenebilir kılar:
  1. **Dolaylı tanımlayıcı kombinasyonu:** `Bilişim Enstitüsü` bünyesindeki lisansüstü programlarda (`#1`) `Bölümü` + `Programı` + `Uyruk` + `Cinsiyet` dörtlüsü bir araya geldiğinde, özellikle kontenjanı az olan programlarda veya az sayıda yabancı uyruklu öğrencinin bulunduğu gruplarda tek bir katılımcıyı ayırt edebilir (`#3`).
  2. **El yazısı örneği:** Taranmış tam sayfa (`kaynak_goruntu`) ve kırpım (`kirpim_referansi`) görüntüleri öğrencinin el yazısını taşır. Dersi veya programı yürüten öğretim elemanları el yazısından öğrenciyi tanıyabilir.
  3. **Açık uçlu alanlarda gönüllü beyan ve özel nitelikli veri riski (`[Kaynak K1: KVKK m. 6]`):** Katılımcılar 2. sayfadaki 5 açık uçlu soruda (ör. beğenilmeyen/değiştirilmesi istenen konu) kendilerini, danışmanlarını veya tekil bir dersi doğrudan adlandırabilir. Ayrıca 21. ölçek maddesi (*"Dezavantajlı gruplara ve özel gereksinimli bireylere yönelik hizmetler"*, `#1`) bağlamında açık uçlu alana yazılan ifadeler sağlık, engellilik veya etnik/inanç temelli **özel nitelikli kişisel veri** (`KVKK m. 6`) niteliği taşıyabilir.
- **[Kaynak K1: KVKK m. 3/1-b + Çıkarım]** Bir form setinin yalnızca ad sütunu içermemesi onu **anonim** yapmaz; başka kayıtlarla (ör. öğrenci listesi, ders yoklaması, el yazısı bilgisi) eşleştirilerek kişi belirlenebildiği sürece tüm işlem zinciri `KVKK m. 4` ve `m. 12` kapsamındaki teknik ve idari tedbirlere tabi olmalıdır.

### 3. Yetkili ortam tanımı ve erişim kontrolü

#### Geliştirme ortamı ile gerçek veri işleme ortamının ayrımı (`[Doğrulanmış Kural + Öneri]`)

- **[Doğrulanmış Kural]** Kod, belge, şablon ve yapay zekâ destekli geliştirme çalışmaları yalnızca sentetik formlar (`#4`, `#35`) ve paylaşımına izin verilmiş boş şablon (`#1`) üzerinde yapılır.
- **[Öneri — Tek yönlü aktarım ilkesi]** Geliştirme ortamından yetkili kurum ortamına yalnızca incelenmiş uygulama kodu, şablon koordinatları ve doğrulama özeti (SHA-256) kontrol edilmiş açık ağırlıklı model dosyaları taşınır. **Gerçek veri ortamından geliştirici makinelerine veya Git deposuna hiçbir tarama görüntüsü, kırpım, gerçek `ham_deger`/`son_deger` satırı veya hata ekran görüntüsü geri taşınmaz.** Gerçek veride bir hata gözlenirse geliştiricilere yalnızca kişisel veri içermeyen hata türü (ör. *"tablo satırı bölündü"*, *"kısa alanda kısaltma eşleşmedi"*) iletilir ve hata `#35` altındaki sentetik örneklerle yeniden üretilir.

#### Kurum içi yetkili ortam için iki aday mimari (`[Öneri — kurumdan seçilecek]`)

Kurumun bilgi işlem altyapısı doğrulanana kadar (`#14`), `#3`'teki 4 GB VRAM donanım varsayımı ve ~200 form/sınav hacmiyle uyumlu iki yetkili ortam seçeneği önerilir:

| Boyut | Aday Y1: Adanmış Kurum İçi İş İstasyonu *(tek makine)* | Aday Y2: Kurum İçi Sunucu + İntranet İnceleme Ekranı |
| --- | --- | --- |
| **Fiziksel / ağ konumu** | Kurumun kilitli ofisindeki tekil iş istasyonu; tarayıcıya doğrudan USB veya izole kurum içi ağ segmenti üzerinden bağlı. | Kurum veri merkezinde GPU'lu yerel sunucu; `#18` arayüzüne yalnızca kurum içi VLAN/VPN üzerinden TLS ile erişim. |
| **Ağ izolasyonu** | Kurulum sonrasında **gerçek veri işlenirken haricî internet çıkışı kapalı** (yerel ağ duvarı veya fiziksel bağlantı kesimi). | Sunucunun dış internet çıkışı güvenlik duvarıyla tamamen engelli; yalnızca kurum içi operatör istemcileri erişir. |
| **Depolama güvenliği** | Tam disk şifrelemesi (BitLocker / FileVault / LUKS), ayrı standart kullanıcı oturumu, otomatik ekran kilidi. | Şifreli sunucu birimi, kurumsal kimlik doğrulama ve operatör cihazına görsel indirme/önbellek kısıtı. |
| **Uygunluk** | Sınav sonrası ~200 form / aylık ~300 form hacminde tek ya da iki operatör için **en yalın ve en düşük maliyetli başlangıç adayıdır** (`[Öneri]`). | Birden fazla operatör aynı anda inceleme yapacaksa veya GPU makinesine fiziksel erişim sınırlandırılacaksa tercih edilir. |

#### Tarayıcı / Çok İşlevli Yazıcı (MFP) aktarım güvenliği (`[Öneri]`)

- Tarayıcıdan dosyalar haricî *Scan-to-Email*, bulut depolama veya kişisel USB bellek üzerinden aktarılmamalıdır; tarama doğrudan kablolu masaüstü tarayıcıyla ya da kurum içi yetkilendirilmiş kimlik doğrulamalı ağ paylaşımı (SMB/SFTP) üzerinden yetkili ortama düşmelidir (`[Öneri]`).
- Çok işlevli fotokopi/tarayıcı (MFP) cihazları kullanılacaksa, cihazın dahili diskinde tutulan geçici tarama önbelleğinin parti bitiminde silindiği veya şifreli otomatik temizleme özelliğinin açık olduğu kurum bilgi işlem birimiyle doğrulanmalıdır (`[Varsayım — Kurumdan Doğrulanacak]`).

#### Rol bazlı erişim ve görev ayrımı (`[Kaynak K1: KVKK m. 12 + Öneri]`)

| Rol | Yetkili Olduğu Veriler (`#17`, `#18`) | Yasaklanan Erişim ve Çıkar Çatışması Önlemi |
| --- | --- | --- |
| **Tarama ve İnceleme Operatörü** (`duzelten_kullanici`, `#18`) | Yetkili ortamda kırpılmış alan görüntüleri (`kirpim_referansi`), Katman A inceleme kuyruğu ve yalnızca taşma/eşleme istisnalarında tam sayfa önizlemesi (`kaynak_goruntu`). | Kurumca görevlendirilmiş ve `KVKK m. 12/4` kapsamında gizlilik/sır saklama taahhüdü alınmış idari/kalite personeli olmalıdır. **Çıkar çatışması önlemi:** İlgili bölüm/programda ders veya not veren öğretim elemanları el yazısından öğrenciyi tanıma riskine karşı inceleme operatörü olmamalıdır. |
| **Veri Sorumlusu / Kalite Yöneticisi** | Katman A denetim kaydı (`duzelten_kullanici`, `duzeltme_zamani_utc`), imha tutanakları ve erişim günlükleri. | Veriyi işleme amacı dışında kopyalayamaz (`KVKK m. 12/4`); Katman B anonimleştirme kontrolünü onaylar. |
| **Analiz ve Raporlama Birimi** | Yalnızca inceleme kapanışı ve anonimleştirme kontrolü sonrası üretilen **Katman B** geniş tablosu. | Ham taranmış görüntülere (`kaynak_goruntu`), kırpımlara (`kirpim_referansi`) ve ham el yazısı çıktısı taşıyan Katman A kaydına erişimi **yoktur**. |
| **Geliştirici Ekip ve YZ Ajanları** | Yalnızca sentetik pilot verileri (`#35`), boş form şablonu (`#1`) ve kişisel veri içermeyen hata özetleri. | Gerçek doldurulmuş formlara, taranmış görüntülere ve gerçek Katman A/B çıktılarına erişimi **yoktur** (`[Doğrulanmış Kural]`). |

### 4. Taranmış görüntülerin ve çıktıların yaşam döngüsü ve saklama süresi (`#17` uyumlu)

**[Kaynak K1: KVKK m. 4/2-d, m. 7/1]** Kişisel veriler işlendikleri amaç için gerekli olan süre kadar muhafaza edilmeli; işleme sebepleri ortadan kalktığında veri sorumlusu tarafından silinmeli, yok edilmeli veya anonim hâle getirilmelidir.

Kurumun resmî Saklama ve İmha Politikası henüz doğrulanmadığı için aşağıdaki süreler ve eşikler **`[Varsayım — Kurumdan Doğrulanacak]`** ve **`[Öneri]`** niteliğindedir:

| Veri Katmanı (`#17` Referansı) | İşleme Amacı ve Risk | Önerilen Saklama / İmha Kuralı *(Kurumdan Doğrulanacak)* |
| --- | --- | --- |
| **1. Tarayıcı geçici dosyaları ve alan kırpımları** (`kirpim_referansi`) | Yalnızca `#18` inceleme ekranında operatöre satır/kutu göstermek için üretilen türev görüntülerdir. | Parti incelemesi tamamlanıp Katman B onaylandığında **derhal silinir** (`[Öneri]`). |
| **2. Tam sayfa taranmış görüntüler** (`kaynak_goruntu`, `kaynak_s1`, `kaynak_s2`) | Sayfa eşleme (`#15`), kırpma hatası ve itiraz/kalite doğrulaması için gereklidir; el yazısı içerir. | Şifreli yetkili ortamda yalnızca kurumun belirleyeceği doğrulama penceresi boyunca (ör. dönemlik kalite raporu kesinleşene kadar `[Varsayım]`) saklanır; süre sonunda güvenli biçimde silinir ve tablolardaki dosya yolu sütunları temizlenir. |
| **3. Katman A — Alan Bazlı Uzun Tablo** (`ham_deger`, `duzelten_kullanici`, `duzeltme_zamani_utc`) | Okuma kalitesi ve insan incelemesi denetim izini taşır. | Yalnızca kalite/veri sorumlusu erişiminde dönemlik denetim tamamlanana dek tutulur; ardından silinir veya `ham_deger` / kullanıcı izi arındırılır. |
| **4. Katman B — Form Bazlı Geniş Tablo** *(analiz teslimatı)* | Kurum içi istatistiksel analiz ve eğitim kalitesi raporlaması için kullanılır. | Kurum içi paylaşımdan önce aşağıdaki **3 anonimleştirme kontrolü** uygulanır (`[Öneri]`). Kontrol sonrası kişisel veri içermediği teyit edilirse uzun süreli kurumsal raporlamada tutulabilir (`KVKK m. 3/1-b`). |
| **5. Fiziksel kâğıt anketler** | Tarama kaynağı olan ıslak/el yazılı asıl belgelerdir. | Sayısallaştırma ve kalite kontrolü tamamlanana kadar kilitli dolap/arşivde saklanır; kurumun evrak saklama cetvelindeki süre dolduğunda tutanakla (kağıt kırpma vb.) imha edilir. |

#### Katman B teslimatı öncesi üç anonimleştirme kontrolü (`[Kaynak K1: KVKK m. 3/1-b + Öneri]`)

1. **İzlenebilirlik yollarının kaldırılması:** Kurum içi analiz birimine gönderilen Katman B kopyasından tam sayfa görsel yolu sütunları (`kaynak_s1`, `kaynak_s2`) çıkarılır; yalnızca analiz için gerekliyse rastgele `form_id` bırakılır.
2. **Küçük grup (dolaylı tanımlama) baskılaması:** `UST_BOLUM + UST_PROGRAM + UST_UYRUK + UST_CINSIYET` kırılımında tekil öğrenciyi ele verebilecek çok küçük gruplar (ör. grup mevcudunun `k < 5` olması `[Varsayım — kurumun minimum eşiği doğrulanacak]`) üst kategoriye yuvarlanır veya `Diğer / Gizlendi` olarak birleştirilir.
3. **Açık uçlu metin ayıklaması:** `ACIK_01`–`ACIK_05` sütunları raporlamaya açılmadan önce kişi adı, öğrenci/sicil numarası veya `KVKK m. 6` kapsamında özel nitelikli kişisel veri içeren ifadeler operatör/kalite sorumlusu tarafından maskelenir (ör. `[KISI_ADI_GIZLENDI]`).

### 5. Yerel araçların ve haricî servislerin kullanım sınırları

#### Haricî servis ve depo yasakları (`[Doğrulanmış Kural + Kaynak K1: KVKK m. 8–9]`)

- **[Doğrulanmış Kural]** Gerçek anket taramaları, kırpımlar, el yazısı metinleri ve gerçek çıktı dosyaları hiçbir koşulda:
  - Bulut tabanlı OCR, VLM veya LLM API'lerine (`Gemini`, `GPT`, `Claude`, `Azure`, `Google Vision` vb.),
  - Bulut bağlantılı IDE/kodlama ajanlarına veya haricî tarayıcı araçlarına,
  - Kişisel e-posta hesaplarına, bulut sürücülere veya mesajlaşma uygulamalarına (ör. akıllı telefonla fotoğraf çekip sohbet uygulamasından gönderme) aktarılamaz.
- **[Kaynak K1: KVKK m. 8–9 + Çıkarım]** Verilerin yurt dışındaki bulut sunucularına veya yetkisiz üçüncü taraflara aktarılması açık hukuki dayanak ve yeterlilik/uygun güvence şartı olmaksızın Kanuna aykırı aktarım riski doğurur.
- **[Öneri — Depo ve dosya yolu hijyeni]** Gerçek veri klasörleri her zaman Git çalışma ağacının **dışındaki** şifreli bir kurum dizininde tutulmalıdır. Uygulama geliştirme (`#34`) başladığında ise kazara commit'i önlemek için ikinci bir savunma katmanı olarak depo `.gitignore` dosyasında ham tarama, kırpım ve yerel çıktı kalıpları engellenmelidir.

#### Yerel araçlar için çevrimdışı ve telemetri kapatma kuralları (`[Kaynak K2, K3, K4 + Öneri]`)

Gerçek veri işlenmeye başlanmadan önce model ağırlıkları ve paketler temiz ortamda indirilir, bütünlükleri doğrulanır ve **gerçek veri işleme sırasında dış ağ bağlantısı kapatılır**. Ayrıca projede aday gösterilen yerel araçlarda (`#3`, `#18`) dışarıya ağ isteği veya telemetri gönderimini engellemek için şu ayarlar zorunlu tutulmalıdır:

| Araç / Katman | Doğrulanan Risk / Davranış | Zorunlu Çevrimdışı Ayarı (`[Öneri]`) |
| --- | --- | --- |
| **Ollama** (`#3` aday VLM çalıştırıcısı) | **[Kaynak K2]** Bulut modelleri ve web araması özellikleri sunabilir; ayrıca `OLLAMA_HOST` değiştirilirse ağa açılabilir. | `OLLAMA_NO_CLOUD=1` (veya `~/.ollama/server.json` içinde `"disable_ollama_cloud": true`) ayarlanır; sunucu yalnızca `127.0.0.1:11434` üzerinde dinler. |
| **Hugging Face / `huggingface_hub`** (`#3` Python tabanlı yerel modeller) | **[Kaynak K3]** Dosyalar yerel önbellekte bulunsa bile `hf_hub_download` çağrısı yeni sürüm kontrolü için HTTP isteği tetikler. | Gerçek veri ortamında `HF_HUB_OFFLINE=1` ortam değişkeni zorunlu tanımlanır; yalnızca önceden indirilip doğrulanmış önbellek kullanılır. |
| **Label Studio** (`#18` Seçenek B adayı) | **[Kaynak K4]** Community sürümünde `COLLECT_ANALYTICS` ayarı varsayılan olarak `True` tanımlıdır. | Yerel kurulumda `COLLECT_ANALYTICS=False` ortam değişkeni zorunlu tanımlanır; yerel web sunucusu yalnızca `127.0.0.1` veya kurum içi yetkili ağa bağlanır. |
| **OpenCV / `llama.cpp` / Özel Arayüz (`#18` Seçenek C)** | **[Çıkarım]** Yerel kütüphaneler doğrudan ağ gerektirmez; ancak geliştirilen arayüze eklenebilecek haricî CDN yazı tipi/betik çağrıları veya hata izleme servisleri veri sızıntısına yol açabilir. | Tüm CSS/JS varlıkları yerel paketlenir; haricî CDN, otomatik güncelleme ve haricî hata raporlama (telemetry) tamamen yasaklanır (`[Öneri]`). |

#### Sentetik veri sınırı (`[Doğrulanmış Kural]`)

- **[Doğrulanmış Kural]** `#4` ve `#35` kapsamında ekip tarafından üretilen, gerçek katılımcı verisi içermeyen sentetik formlar ve izinli boş şablonlar, geliştirme ve kıyaslama (`#3` bulut referansı dahil) için depo içinde veya test araçlarında kullanılabilir; yine de kurumun boş şablon paylaşım sınırlarına uyulur.

## Kurumun veri sorumlusuyla doğrulanacak noktalar

Pilotu gerçek verilere geçirmeden önce kurumun veri sorumlusu ve bilgi işlem birimiyle aşağıdaki 6 madde yazılı olarak netleştirilmelidir (`#14` ile hizalı):

1. **Hukuki işleme şartı ve aydınlatma (`KVKK m. 5, m. 6, m. 10`):** Anketin mevcut basılı veya dijital duyurusunda katılımcılara sunulan bir aydınlatma metni var mı? Yeni baskılarda (`#16`) açık uçlu alanlara ad, soyad, öğrenci numarası veya sağlık/engel gibi özel nitelikli veri yazılmaması uyarısı eklenecek mi?
2. **Yetkili ortam mimarisi ve ağ izolasyonu:** Gerçek formlar adanmış tekil bir kurum iş istasyonunda mı (Aday Y1) yoksa kurum veri merkezindeki bir sunucuda mı (Aday Y2) işlenecek? Tam disk şifrelemesi, ağ güvenlik duvarı ve yetkili kullanıcı hesaplarını hangi birim yönetecek?
3. **Tarayıcı aktarım yolu ve cihaz temizliği (`#14`):** Tarama cihazından yetkili ortama dosya aktarımı kablolu doğrudan bağlantıyla mı yoksa kimlik doğrulamalı kurum içi ağ klasörüyle mi yapılacak? Çok işlevli yazıcı kullanılıyorsa cihaz diskindeki geçici tarama önbelleği nasıl temizlenecek?
4. **Operatör yetkilendirmesi ve çıkar çatışması kuralı (`#18`):** İnsan incelemesi kuyruğunda görev alacak personel kimlerden seçilecek; ders/not veren öğretim elemanlarının ham el yazısı görüntülerini görmemesi ilkesi ve gizlilik taahhütnameleri (`KVKK m. 12/4`) nasıl uygulanacak?
5. **Kesin saklama ve imha süreleri (`KVKK m. 7`):** Kurumun Kişisel Veri Saklama ve İmha Politikası uyarınca fiziksel kâğıt formlar, tam sayfa taramalar (`kaynak_goruntu`), kırpımlar (`kirpim_referansi`), Katman A denetim tabloları ve Katman B analiz dosyaları ne kadar süre saklanacak ve imha tutanağı nasıl düzenlenecek?
6. **Raporlama anonimleştirme eşiği:** Katman B analiz tablosu ilgili birimlerle paylaşılırken düşük mevcutlu `Bölümü + Programı + Uyruk + Cinsiyet` grupları için minimum grup büyüklüğü (`k` eşiği) kaç kabul edilecek ve açık uçlu yanıtlardaki kişisel ifadelerin maskelenmesini kim onaylayacak?

## Karara etkisi

- **[#14](https://github.com/yusufduman78/anket-tarama/issues/14) (Pilot öncesi kurum bilgileri):** Kurumdan yanıt beklenen teknik/idari gizlilik ve saklama soruları yukarıdaki 6 maddelik veri sorumlusu kontrol listesiyle tamamlanmıştır.
- **[#16](https://github.com/yusufduman78/anket-tarama/issues/16) (Yeni baskı ve kimlik önerisi):** Basılı nüsha kimliğinin (`form_id`) öğrenci numarası veya kişisel veri taşımaması kuralını pekiştirir; ayrıca form yönergesine katılımcıların açık uçlu alanlara kimlik bilgisi veya özel nitelikli veri yazmamasını hatırlatan kısa bir not eklenmesini destekler.
- **[#17](https://github.com/yusufduman78/anket-tarama/issues/17) (Çıktı biçimi) ve [#18](https://github.com/yusufduman78/anket-tarama/issues/18) (İnsan incelemesi):** Katman A (kısıtlı erişimli, geçici denetim kaydı) ile Katman B (anonimleştirme kontrolü sonrası analiz teslimatı) ayrımının gerekçesini, operatörün varsayılan olarak yalnızca kırpım görmesi kuralını ve `Label Studio` için `COLLECT_ANALYTICS=False` zorunluluğunu tanımlar.
- **[#34](https://github.com/yusufduman78/anket-tarama/issues/34) ve [#35](https://github.com/yusufduman78/anket-tarama/issues/35) (Prototip ve sentetik pilot):** Prototipin çevrimdışı çalışma ayarlarını (`OLLAMA_NO_CLOUD=1`, `HF_HUB_OFFLINE=1`), haricî CDN/telemetri yasağını, gerçek veri dizinlerinin depo dışında konumlandırılmasını ve `.gitignore` korumasını uygulama gereksinimi olarak belirler.
