# Anket Tarama — sürüm {SURUM}

Taranmış anket formlarını yerel bilgisayarda okuyan uygulama. Veriler bilgisayardan çıkmaz.
Bu klasör `{COMMIT}` commit'inden hazırlandı.

## Gerekenler

| | |
| --- | --- |
| **Python 3.10+** (önerilen 3.12) | Şart. https://www.python.org/downloads/ — Windows'ta kurulumda **"Add python.exe to PATH"** kutusunu işaretleyin. |
| **Ollama** | El yazısını okumak için. https://ollama.com/download — Kurulu değilse uygulama yine çalışır; el yazısı alanları onay ekranına boş düşer. |
| İnternet | Yalnız ilk açılışta: Python paketleri ve el yazısı modelleri indirilir. Sonra çevrimdışı çalışır. |

## Açma

- **Windows:** `Anket Taramayi Baslat (Windows).bat` dosyasına çift tıklayın.
- **macOS:** `Anket Taramayi Baslat (Mac).command` dosyasına çift tıklayın. İlk seferde Mac, internetten inen imzasız dosya için "açılamadı" uyarısı verir:
  1. Uyarıyı **Bitti** ile kapatın.
  2. **Sistem Ayarları → Gizlilik ve Güvenlik**'e gidin, aşağıdaki "… engellendi" satırında **Yine de Aç**'a basın ve parolanızla onaylayın.
  3. Dosyaya yeniden çift tıklayıp **Aç** deyin. Sonraki açılışlarda çift tık yeter.

  Bunun yerine Terminal'de bir kez `xattr -dr com.apple.quarantine ` yazıp ZIP'ten çıkan klasörü pencereye sürükleyin ve Enter'a basın; sonra çift tık yeter. (macOS 15 ve sonrasında eski "sağ tık → Aç" yolu bu uyarıyı geçmez.)

İlk açılışta pencerede sırayla şunlar olur:

1. Python paketleri kurulur (birkaç dakika).
2. Ollama kapalıysa başlatılır; el yazısı modelleri eksikse indirilir (`qwen3.5:4b` ve `MoganOCR-TR`, toplam ~7,2 GB, diskte en az 10 GB boş yer bırakın; bağlantıya göre uzun sürebilir).
3. Uygulama tarayıcıda açılır.

Kapatmak için pencerede **Ctrl+C** yapın ya da pencereyi kapatın. Model indirmeyi atlamak isterseniz başlatıcıyı terminalden `--model-indirme` ile çalıştırın.

## Kullanım

1. **Formlar:** "Kaç kişi?" yazın, numaralı PDF'i indirip yazıcıdan basın. Fotokopi çekmeyin: her kâğıdın numarası farklıdır.
2. Formlar doldurulunca hepsini **istediğiniz sırayla tek PDF olarak** tarayın.
3. **Tara:** PDF'i seçip "Oku"ya basın. Uygulama şablonu taramadaki optik koddan tanır; el yazısı tercihleri Ayarlar'dadır. Sonuçlar ekranındaki "Kâğıt denetimi" bölümü tekrarlanan ve tanınmayan kâğıtları, eşleşen baskı kaydından da gelmeyen nüshaları listeler.
4. **İncele:** Bakılacak alanlar taranmış sayfada işaretli gelir; Enter ile onaylayın ya da doğru şıkkı seçin.
5. **Sonuçlar:** Yanıtları tabloda ve özet grafiklerinde görün, Excel olarak indirin.

Denemek için örnek taramalar: `docs/arastirma/pilot-ornekleri/tarama-2026-12-09/` (beşini birlikte yükleyin).

## Sorun çıkarsa

- **Mac "açılamadı" / "Apple doğrulayamadı" diyor:** Yukarıdaki "Açma" bölümündeki Gizlilik ve Güvenlik adımını yapın.
- **"Python bulunamadı":** Python'u kurup başlatıcıyı yeniden açın (Windows'ta PATH kutusu işaretli olmalı).
- **Paketler kurulamadı:** İnternet bağlantısını kontrol edip yeniden açın. Bozulduysa klasördeki `.venv` klasörünü silip tekrar deneyin.
- **El yazısı alanları boş geliyor:** Ollama kurulu ve açık mı bakın; uygulama açılırken pencerede "Ollama : Hazır" yazmalı.
