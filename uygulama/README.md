# Yerel Web Uygulaması (`uygulama/`)

Anket Tarama'nın ana ürünü: operatörün pilotta kullanacağı yerel web uygulaması. Çekirdek #75 ve #76 ile kuruldu, arayüz #103 ile yeniden tasarlandı.

**Ekranlar:** Tara (PDF yükleme ve okuma), İncele (bakılacak alanlar ve taranmış sayfa yan yana), Sonuçlar (tablo, özet grafikleri, Excel), Formlar (numaralı form basma ve form tasarımı), Ayarlar.

## Kurulum Paketi (Python gerektirmez, `#163`)

- **macOS** (Apple Silicon, macOS 15+): `.dmg`'yi açın, uygulamayı **Applications**'a sürükleyin ve oradan açın. "Apple doğrulayamadı" uyarısını **Bitti** ile kapatın; **Sistem Ayarları → Gizlilik ve Güvenlik → Yine de Aç** deyin.
- **Windows** (64 bit): Kurulum `.exe`'sini çalıştırın; yönetici izni gerekmez. SmartScreen çıkarsa **Ek bilgi → Yine de çalıştır** deyin.

Paketler imzasızdır; yalnız bu deponun Releases bölümünden indirin. Uygulama tarayıcıda açılır, küçük pencere kapatılınca kapanır. Sorun olursa oturum klasörünün yanındaki `gunluk.txt` dosyasına bakın.

Dağıtılan bileşenlerin lisansları pakete derlemede girer: Python tarafı `UCUNCU-TARAF.md` envanterinde, web arayüzü `uygulama/web/dist/lisanslar.txt` dosyasında (ZIP'te de var). Lisans metni bulunamayan bileşen derlemeyi durdurur.

Derleme: `python -m pip install -r requirements-derleme.txt`, ardından `python -m uygulama.uygulama_derle v0.2` (Node.js, Windows'ta ayrıca Inno Setup 6 gerekir). Yayımlanacak dosyaları "Masaüstü uygulaması" CI işi derler, kurar ve gerçek tarayıcıda (Windows'ta Chrome ve Edge, macOS'ta Chrome) dener; yerel macOS derlemesi yalnız kendi macOS sürümünüzde çalışabilir.

## Hızlı Başlatma (Tek Komut / Çift Tık, `#98`)

Web arayüzü eksik veya eskiyse otomatik derler, yalnızca bu bilgisayardan erişilebilen boş yerel portu seçer ve sunucu hazır olunca tarayıcıyı açar:

- **macOS (çift tık):** Finder'dan [uygulamayi_baslat.command](uygulamayi_baslat.command) dosyasına çift tıklayın (ilk seferde Gatekeeper uyarırsa sağ tık → *Aç*), veya terminalden `./.venv/bin/python -m uygulama.baslat` çalıştırın.
- **Windows (çift tık):** [uygulamayi_baslat.bat](uygulamayi_baslat.bat) dosyasına çift tıklayın veya PowerShell'den `.\.venv\Scripts\python.exe -m uygulama.baslat` çalıştırın.

---

- **Backend (`uygulama/api/`):** Yalnızca `127.0.0.1` üzerinde çalışan `FastAPI + Uvicorn` sunucusu. Mevcut `prototip/sozlesme/`, `prototip/elyazisi/` (opsiyonel yerel Ollama / hibrit el yazısı), `prototip/birlesik/` (`sozlesme_form_oku`, `disa_aktar`) ve `prototip/inceleme/` (`IncelemeDeposu`) modüllerini doğrudan çağırır.
- **Frontend (`uygulama/web/`):** Çevrimdışı çalışan (`http/https` haricî CDN yok) `React + TypeScript + Vite + Tailwind CSS` arayüzü.
- **Gizlilik (#19):** Sunucu yalnızca loopback (`127.0.0.1`, `localhost`, `::1`) arayüzünü ve `TrustedHostMiddleware` üzerinden yalnızca bu `Host` başlıklarını kabul eder. Tarama oturumları bulut eşitlemesinden (OneDrive/iCloud) kaçınmak için depo dışında yerel uygulama verisi klasöründe (Windows: `%LOCALAPPDATA%\anket-tarama\oturumlar`, macOS: `~/Library/Application Support/anket-tarama/oturumlar`; `--oturum-klasoru` ile değiştirilebilir) tutulur ve kurum dışına gönderilmez. Ollama'ya ve uygulamanın kendi sunucusuna giden istekler sistemin vekil sunucu (proxy) ayarını kullanmaz.

## Gereksinimler

- **Python 3.12+** (depo kökündeki `requirements.txt`)
- **Node.js 20+** ve **npm**

---

## Kurulum ve Çalıştırma (Windows — PowerShell)

```powershell
# 1. Python sanal ortamı ve bağımlılıklar
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Frontend bağımlılıkları ve üretim derlemesi
cd uygulama\web
npm install
npm run build
cd ..\..

# 3. Tek sunucu ile yerel çalıştırma (http://127.0.0.1:8000)
.\.venv\Scripts\python.exe -m uygulama.api.sunucu
```

Geliştirme modunda (hot reload) iki ayrı terminal açabilirsiniz:

```powershell
# Terminal 1 (API: 127.0.0.1:8000)
.\.venv\Scripts\python.exe -m uygulama.api.sunucu

# Terminal 2 (Vite: http://127.0.0.1:5173 -> /api proxy)
cd uygulama\web
npm run dev
```

---

## Kurulum ve Çalıştırma (macOS — Terminal)

```bash
# 1. Python sanal ortamı ve bağımlılıklar
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt

# 2. Frontend bağımlılıkları ve üretim derlemesi
cd uygulama/web
npm install
npm run build
cd ../..

# 3. Tek sunucu ile yerel çalıştırma (http://127.0.0.1:8000)
./.venv/bin/python -m uygulama.api.sunucu
```

Geliştirme modunda:

```bash
# Terminal 1
./.venv/bin/python -m uygulama.api.sunucu

# Terminal 2
cd uygulama/web && npm run dev
```

---

## API

- **`GET /api/saglik`:** Sunucu durumu ve ekran listesi.
- **`GET /api/elyazisi/durum`:** Yerel `127.0.0.1:11434` Ollama erişilebilirliğini, kurulu modelleri ve varsayılan kısa/açık-uçlu modelleri döndürür.
- **`GET /api/sablonlar`:** Depodaki yerleşik `geometri.json` + boş şablon PDF çiftleri (`aday-v1`, `turler-ornek-v1`).
- **`POST /api/oturumlar/oku` & `DELETE /api/oturumlar/{id}`:** PDF + sözleşme yükleyip `sozlesme_form_oku` (isteğe bağlı `el_yazisi_motoru=kapali|hibrit|ollama|kirpma|tesseract`, `el_yazisi_model`, `el_yazisi_acik_model`, `el_yazisi_son_duzeltme`) ve `disa_aktar` çalıştırır (varsayılan `sayfa_gruplamasi=None`); yerel oturumu diskten siler.
- **Arka planda okuma (#106):** `POST /api/oturumlar/oku` isteğine `arka_planda=true` verilirse girdi ve şablon hemen doğrulanır, oturum `okuma_durumu="okunuyor"` ile döner ve okuma ayrı bir iş parçacığında sürer (arayüz her zaman bu yolu kullanır; alan verilmezse eski eşzamanlı davranış korunur). **`GET /api/oturumlar/{id}/durum`** aşamayı (`hizalama` → `el_yazisi` n/m alan → `kaydetme`), bitince inceleme özetini döndürür. Okuma sürerken veya başarısız olduysa (`hata`, sunucu okuma sırasında kapandıysa `yarida_kaldi`) kuyruk, karar, sonuç ve önizleme uçları `409` döner; okuma sürerken oturum silinemez.
- **Bir oturumda birden çok form (#106):** `POST /api/oturumlar/oku` aynı `pdf` alanıyla birden çok dosya alır; her dosya ayrı bir form olarak sırayla okunur ve form kimliği dosya adından türetilir (tek dosyada `form_id` kullanılır). `oturum.json`'daki `formlar` listesi form başına okuma sonucunu tutar; eski oturumlarda bu alan yoktur ve tek form üst alanlardan okunur. Durum ucu `form_tamamlanan/form_toplam` verir; `GET .../onizleme?form_id=` formun önizlemesini, `GET .../sonuclar` `form_ozetleri` ile form bazlı kabul/bekleyen sayılarını döndürür. Aynı adlı dosyalar (büyük/küçük harf farkı dahil, ör. `SCAN0001.pdf` / `scan0001.pdf`) `-2`, `-3` ekiyle ayrı tutulur. Bozuk bir dosya tüm yüklemeyi reddeder; okuma sırasında bir formda hata çıkarsa o form `okuma_durumu="hata"` ve `okuma_hatasi` ile işaretlenir, diğer formlar okunup dışa aktarılır (`hatali_form_sayisi`; hiçbir form okunamazsa oturum `hata` olur). Okunamayan form kuyrukta, dışa aktarımda ve önizlemede yer almaz, sonuçlarda hata gerekçesiyle listelenir. Tek kişi olarak yeniden okuma yalnız tek formlu oturumda çalışır.
- **Nüsha kodlu karışık tarama (#106, #113):** Şablon nüsha kodu sözleşmesi taşıyorsa (`aday-v2`) yüklenen bütün dosyaların sayfaları sırayla birleştirilir ve `toplu_oku` ile nüsha koduna göre formlara bölünür; form kimliği `N-000037` biçimindedir ve her formun sayfaları `girdi/formlar/<form_id>.pdf` olarak saklanır. İsteğe bağlı `beklenen_nusha_araligi` (`"1-200, 205"`) verilirse eksik nüshalar raporlanır; aralık yalnız nüsha kodlu şablonla kabul edilir. Kodu okunamayan sayfalar `ESLESMEYEN-NNN` sözde formu olarak `FORM_ESLESME` satırıyla kuyruğun başına düşer. `oturum.json`'daki `nusha_ozeti` eksik, aralık dışı, tekrarlanan nüshaları ve eşleşmeyen sayfaların kaynak dosya/sayfasını tutar. Bellek (#143): web akışı okuyucuya PDF yollarını verir; okuyucu sayfaları gerektiğinde açar ve her nüshanın hizalı görüntülerini işledikten sonra bırakır, bütün deste aynı anda belleğe alınmaz.
- **İnceleme ekranı ve el yazısı önerisi:** `kisa_yazi` / `acik_uclu` alanlarında `ham_deger` korunur; varsa 2. katman önerisi (`norm_deger`) tek tıkla **"Öneriyi Onayla"** düğmesiyle onaylanabilir.
- **`POST /api/oturumlar/{id}/tek-kisi-olarak-oku`:** Yalnız sayfa onayı eksik olduğu için okunmamış oturumu, kullanıcının onayıyla yeniden okur; yeni oturum eskisinin yerini alır.
- **`GET /api/oturumlar/{id}/kuyruk` & `POST /api/oturumlar/{id}/karar`:** İnceleme kuyruğu ve `IncelemeDeposu.karar_kaydet`.
- **`POST /api/oturumlar/{id}/karar/toplu-el-yazisi`:** Aynı nüshada topluca kaydedilen alanların günlük satırları `toplu_islem_id` değerini paylaşır. Pencerenin toplam `sure_sn` değeri yalnız ilk satırda bulunur. Diğer satırlarda `sure_sn` boştur. Her karar ayrı ayrı geri alınabilir (#183).
- **`POST /api/oturumlar/{id}/karar/geri-al`:** Alanın son kararını geri alır (`IncelemeDeposu.karar_geri_al`). Her karar, kartın açılış ve kapanış zamanı ve karar süresiyle (`sure_sn`) birlikte oturumun `cikti/inceleme_gunlugu.jsonl` dosyasına yazılır; Katman A/B sütunları değişmez (#103, #50).
- **`GET /api/oturumlar/{id}/sonuclar` & `GET /api/oturumlar/{id}/indir/{dosya}`:** `Katman B` tablosu ve `katman_a.csv`, `katman_b.csv`, `katman_a.jsonl`, `inceleme_kuyrugu.csv` indirme; arayüzde Sonuçlar ekranındaki **Diğer biçimler** altındadır.
- **`GET /api/oturumlar/{id}/excel`:** Sonuçlar ekranındaki ana indirme düğmesi; soru adlı sütunlarla Excel dosyası.
- **`GET /api/oturumlar/{id}/onizleme` & `/onizleme/sayfa-N.png`:** İncele ekranında gösterilen sayfa görüntüleri ve alan konumları. İlk istekte üretilir, oturum klasöründe tutulur; operatörün güncel kararları her istekte üstüne işlenir.
- **`GET /api/studyo`:** Soru türleri, hazır tanımlar, kayıtlı şablonlar ve boş şablon kodu.
- **`POST /api/studyo/onizle`:** Tanımdan form önizlemesi ve sorun listesi. Görüntüler yanıtın içindedir, diske yazılmaz.
- **`POST /api/studyo/kaydet`:** Formu kaydeder (`201`) ya da sorunları döndürür (`422`).
- **`GET /api/studyo/sablonlar/{ad}/{sablon.pdf|geometri.json|tanim.json}`:** Kayıtlı formun dosyaları.

## Sayfa görünümü ve form tasarımı (#76, #103)

- **Sayfa görünümü:** Ayrı Okuma Önizleme ekranı kaldırıldı; İncele ekranında formun sayfaları alt alta gösterilir, bakılacak alanlar sayfa üzerinde vurgulanır ve tıklanınca seçilir.
- **Form tasarımı (Şablon Stüdyosu):** Formlar ekranının içindedir. Form yazılır, basılacak hali yazdıkça yanda görünür. Basılamayan yazı, boş soru gibi sorunlar düzelmeden kayıt açılmaz; kaydederken form okuyucuyla sınanır. Kaydedilen form Tara ekranında okunabilir.
- **Kayıt yeri:** Formlar oturum klasörünün yanındaki `sablonlar` klasöründe (Windows: `%LOCALAPPDATA%\anket-tarama\sablonlar`). Yarım kalan taslak yalnız tarayıcının yerel deposundadır.
- **Kod:** Uçlar `uygulama/api/gorsel.py`, ekranlar `uygulama/web/src/components/inceleme/SayfaGorunumu.tsx` ve `SablonStudyosu.tsx`. İş kuralları `prototip/birlesik/onizleme.py` ve `prototip/sablon/studyo.py`'dedir.
- **PDF kilidi:** PyMuPDF eş zamanlı kullanıma uygun değildir; PDF açan yeni bir uç `PDF_KILIDI`'ni almalıdır.
