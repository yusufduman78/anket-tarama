# El yazısı ölçüm çıktıları

Bu klasörde `prototip.elyazisi.kiyasla --kaydet` ile alınan ölçümlerin ham sonuçları durur. Her dosyada iki bölüm var:

- **`ortam`:** ölçüm tarihi, işletim sistemi, Python sürümü, kaynak commit, Ollama sürümü ve kullanılan modellerin SHA-256 özetleri.
- **`sonuclar`:** hedef ve motor başına özet metrikler (CER, WER, kısa alan eşleşmesi, boş kutu halüsinasyonu, süre). Form başına `alan_ciktilari` listesinde her el yazısı alanı için cevap anahtarı, modelin ham çıktısı (`ham_deger`) ve öneri metni (`norm_deger`) yer alır.

Neden saklıyoruz: bir sonucun nedenini (ör. bir alandaki tek grafem hatası) modeli yeniden çalıştırmadan görebilmek; farklı makine, Ollama sürümü veya model arasındaki farkı alan alan karşılaştırabilmek; karar kayıtlarındaki (ör. [Karar 0004](../../kararlar/0004-el-yazisi-yerel-model-secimi.md)) sayıları kanıta bağlamak.

## Kullanım

```bash
python -m prototip.elyazisi.kiyasla --hedef hepsi --motor kirpma --motor ollama:qwen3.5:4b --motor "hibrit:ollama:qwen3.5:4b+ollama:hf.co/moganai/MoganOCR-TR-1.5-GGUF:Q8_0" --son-duzeltme --kaydet
```

Dosya adı `YYYYMMDDTHHMMSSZ-<hedef>.json` biçimindedir. Ölçümü yapan, dosyayı ilgili PR'a ekler ve PR açıklamasında makineyi (GPU, VRAM) belirtir.

## Kural

- Yalnız depoda zaten bulunan pilot ve sentetik örnekler (`docs/arastirma/pilot-ornekleri/`) ölçülür. Kurumun gerçek formlarından alınan çıktılar bu klasöre ve depoya girmez (#19).
- Kırpım görüntüleri (`--kirpim-klasoru`) saklanmaz; metin çıktısı ve cevap anahtarı yeterlidir.
- Kör test kümesine (`tarama-2026-12-01`) bakılarak ayar değiştirilmez; çıktılar yalnız sonucu açıklamak için kullanılır.
