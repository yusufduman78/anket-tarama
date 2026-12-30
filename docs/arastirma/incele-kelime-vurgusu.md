# İncele ekranında şüpheli kelimeler

[#154](https://github.com/yusufduman78/anket-tarama/issues/154) kapsamında yerel pilot deneyi.

Açık uçlu cevabın kâğıt kırpımının altında ilk okuma gösterilir. MoganOCR'ın seçtiği parçalardan biri 0,70'in altında olasılık aldıysa o kelime vurgulanır. İlk metin düzenleme kutusuyla aynıyken vurgulu kelimeye tıklamak veya klavyeyle etkinleştirmek kelimeyi düzenleme kutusunda seçer. Metin değiştiğinde ilk okuma karşılaştırma için görünür kalır. Operatör cevabın tamamını kontrol eder ve mevcut Onayla veya Kaydet düğmesini kullanır.

Deney varsayılan olarak kapalıdır. Sunucu sürecini `ANKET_DENEYSEL_KELIME_VURGUSU=1` ile başlatın ve açık uçlu alanları `MoganOCR-TR-1.5` ile yerelde yeniden tarayın. İncele ekranında şüpheli kelime olan bir açık uçlu cevap seçin. İşaretler yeni oturumun JSONL kaydında sıfırdan başlayan kelime indisleri olarak tutulur. Eski oturumlar, işaretsiz cevaplar ve puanı alınamayan okumalar mevcut kartı kullanır. Dışa aktarım sütunları ve onay kararı aynı kalır.

Puan, modelin ürettiği parçanın olasılığıdır. Kâğıttaki kelimenin doğru veya yanlış olduğunu tek başına göstermez. Atlanan kelimelere puan verilemez. Vurgu metin üzerindedir, kâğıttaki kelimenin koordinatını göstermez. Önceki geliştirme ölçümünde 59 vurgu 55 hatalı konumun 41'ini buldu. Operatör süresi ve yeni yazanlarda eşik doğruluğu ölçülmeyi bekliyor.

YZ katkısı Codex ile yerel model bağlantısı, inceleme kartı ve doğrulama.
