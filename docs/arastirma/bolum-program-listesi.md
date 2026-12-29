# Bölüm ve program okumasını kurum listesiyle eşleştirme

29 Aralık 2026 · [#184](https://github.com/yusufduman78/anket-tarama/issues/184) · [Karar 0004](../kararlar/0004-el-yazisi-yerel-model-secimi.md) · [Ölçüm kümesi](el-yazisi-olcum-kumesi.md)

## Araştırma sorusu

Yeni eğitim verisi toplamadan ve formu değiştirmeden `Bölümü` ve `Programı` önerileri düzelir mi?

## Yöntem

Uyrukta kullanılan liste eşleştirmesi (`sozluk_eslestir`) bu iki alana da açıldı. Ham okuma korunur, öneri yine operatör onayına gider. Listede yakın ad yoksa öneri verilmez.

Birbirine benzeyen adlarda operatör tek öneri yerine en çok dört adı birlikte görür (`yakin_adaylar`). Bu adlar kayda yazılmaz, kart açılırken hesaplanır. Çıktı biçimi değişmez.

## Liste ve kaynaklar

- **Kapsam (ekip bildirimi, Yusuf):** Bilişim ve Sağlık Bilimleri enstitüleri. Fen Bilimleri dışarıda.
- **[Doğrulanmış]** [Bilişim Enstitüsü](https://be.gazi.edu.tr/) menüsünde altı bölüm var. [Adli Bilişim](https://be.gazi.edu.tr/view/page/293692/adli-bilisim), Bilgisayar Bilimleri, Bilişim Sistemleri ve Yönetim Bilişim Sistemleri sayfalarında tezli, örgün tezsiz, uzaktan tezsiz yüksek lisans ve doktora yazıyor.
- **[Doğrulanmış]** Bölümler ve ayrı adlı programlar [Sağlık Bilimleri Enstitüsü sayfasından](https://saglikb.gazi.edu.tr/view/page/290433/anabilimbilim-dallari) alındı (11 Aralık 2026 güncellemesi).
- **[Varsayım]** Kısaltmalar (`YBS`, `Tezsiz YL`, `tezsiz online`) öğrencilerin yazabileceği biçimler düşünülerek elle eklendi.

## Ölçüm

30 Kasım ve 1 Aralık taramalarındaki 16 dolu Bölümü/Programı kutusu, MoganOCR-TR-1.5 Q8_0 okuması, Windows, Ollama 0.40.8.

| Gerçek değer | Kutu | Ham doğru | Öneri |
| --- | ---: | ---: | --- |
| Listede | 2 | 0 | 2 doğru |
| Listede değil | 14 | 9 | 14 kutuda da öneri yok |

Fen Bilimleri ve `Lisans` da listedeyken listedeki 7 kutuda doğru sayısı 3'ten 7'ye çıkmıştı. Bir kutuda `Bilgisayar Mühendisi` için `Bilgisayar Mühendisliği` önerildi.

Yapay denemede 52 bölüm adına harf başına %11,5 rastgele hata eklendi (1.560 örnek). Liste yaklaşık %94'ünde doğru adı önerdi, kalanında öneri vermedi. Hata %25 olunca doğru öneri %53'e indi.

## Sınırlar

- Listede yalnız iki gerçek kutu kaldı, ikisi de `Adli Bilişim`. Doğruluk için kanıt sayılmaz.
- Formlar rastgele değerlerle doldurulmuştu (ekip bildirimi). Kümeler daha önce incelendi, kör test değil.
- Gerçek okuma hataları rastgele dağılmaz. Model bir kelimeyi atlarsa (`Yönetim Bilişim Sistemleri` → `Bilişim Sistemleri`) yanlış ad önerilir. Benzer adların birlikte gösterilmesi bunun için.

## Sıradaki doğrulama

Bu iki enstitünün gerçek bölüm ve program adlarıyla, 5–10 farklı kişinin doldurduğu yeni formlar. Benzer adlar ve kısaltmalar da yazılsın. Ham doğru, doğru öneri, yanlış öneri ve operatörün benzer adlardan seçimi ayrı sayılsın.

YZ katkısı: Claude Code / Claude Opus 5.6 listeyi derledi, kodu ve ölçümü yaptı.
