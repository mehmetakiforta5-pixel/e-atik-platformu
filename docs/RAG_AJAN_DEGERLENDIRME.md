# RAG ve ajan değerlendirmesi

> Bu dosya elle yazılmaz. Üreten komut: `python scripts/evaluate_agents.py`  
> Tarih: 2026-12-24 23:03 · sürüm 0.6.0 · temel commit a6b3203

Mod: **kural (LLM kapalı)**.

## 1. RAG: 20 soru + 8 konu dışı soru

Arama ayarları **geliştirme** sorularına bakılarak yapıldı, sonra donduruldu. **Son test** soruları bundan sonra yazıldı ve ayar için kullanılmadı; raporda bu sütun esas alınmalıdır.

Açık not: son testin ilk çalıştırmasında beklenen bilgi 12 / 20 cevapta vardı. Bunun ardından tek bir değişiklik yapıldı: iki bölümün puanı yakınsa ikisi de gösteriliyor. Arama sıralaması ve eşikler değişmedi. Tam bağımsız bir sonuç için ekip dışından birinin yazacağı yeni sorular gerekir.

| Ölçüt | Son test | Geliştirme |
|---|---|---|
| Doğru belge parçası ilk sırada geldi | 13 / 20 | 36 / 40 |
| Doğru belge parçası ilk üçte geldi | 18 / 20 | 40 / 40 |
| Asistan kaynak göstererek cevap verdi | 16 / 20 | 38 / 40 |
| Cevapta beklenen bilgi var | 15 / 20 | 38 / 40 |
| Konu dışı soruda belge göstermedi | 6 / 8 | 15 / 16 |

| No | Soru | İlk gelen parça | Benzerlik | İlk sıra | İlk üç | Kaynak | Bilgi |
|---|---|---|---|---|---|---|---|
| 1 | Kullanılmış pilleri evdeki çöp kutusuna atmak zararlı mı? | 03_pil_guvenligi#1 | 0.40 | ✓ | ✓ | ✓ | ✓ |
| 2 | Pillerin uçlarını neyle kapatmalıyım? | 03_pil_guvenligi#2 | 0.44 | ✓ | ✓ | ✓ | ✓ |
| 3 | Tabletimin pili içinde kalsın mı yoksa çıkarayım mı? | 03_pil_guvenligi#3 | 0.27 | ✓ | ✓ | ✓ | ✓ |
| 4 | Pil getirene niçin para verilmiyor? | 03_pil_guvenligi#4 | 0.36 | ✓ | ✓ | ✓ | ✓ |
| 5 | Teknoloji mağazası bozuk telefonumu almayı reddedebilir mi? | 04_aeee_yonetmeligi#3 | 0.26 | ✓ | ✓ | ✓ | ✓ |
| 6 | Elektronik eşyamı kime teslim etmem gerekiyor? | 03_pil_guvenligi#2 | 0.20 | ✗ | ✗ | ✗ | ✗ |
| 7 | Bu yönetmelik kaç yılında yayımlandı? | 04_aeee_yonetmeligi#1 | 0.45 | ✓ | ✓ | ✓ | ✓ |
| 8 | Geri dönüşüm tesisinin lisansı olmak zorunda mı? | 03_pil_guvenligi#1 | 0.21 | ✗ | ✓ | ✗ | ✗ |
| 9 | 2025 yılı için belirlenen toplama hedefi nedir? | 04_aeee_yonetmeligi#7 | 0.60 | ✓ | ✓ | ✓ | ✓ |
| 10 | Dizüstü bilgisayarın ağırlığı neden kontrol ediliyor? | 01_kabul_kurallari#1 | 0.30 | ✗ | ✓ | ✓ | ✓ |
| 11 | Kamera yanlış ürün görürse ne yapar? | 01_kabul_kurallari#2 | 0.35 | ✓ | ✓ | ✓ | ✓ |
| 12 | Arka arkaya iki atık atarsam ne olur? | 01_kabul_kurallari#5 | 0.21 | ✓ | ✓ | ✗ | ✗ |
| 13 | Operatör reddederse atığım ne olur? | 01_kabul_kurallari#2 | 0.57 | ✗ | ✓ | ✓ | ✓ |
| 14 | Ütü getirdim niye değersiz bulundu? | 02_odeme_kurallari#5 | 0.39 | ✓ | ✓ | ✓ | ✓ |
| 15 | Gümüşün fiyatını nereden alıyorsunuz? | 05_sevkiyat_ve_fabrika#4 | 0.33 | ✗ | ✓ | ✓ | ✓ |
| 16 | Telefonun içine demir koyarsam ödeme artar mı? | 03_pil_guvenligi#3 | 0.25 | ✗ | ✗ | ✓ | ✗ |
| 17 | Sevkiyatı kim onaylıyor? | 05_sevkiyat_ve_fabrika#1 | 0.63 | ✓ | ✓ | ✓ | ✓ |
| 18 | Fire ne demek? | 05_sevkiyat_ve_fabrika#4 | 0.37 | ✓ | ✓ | ✓ | ✓ |
| 19 | Mıknatıs fabrikada ne işe yarıyor? | 05_sevkiyat_ve_fabrika#2 | 0.19 | ✗ | ✓ | ✗ | ✗ |
| 20 | Raporlardaki veriler simülasyon mu? | 06_veri_ve_gizlilik#1 | 0.69 | ✓ | ✓ | ✓ | ✓ |

**Konu dışı sorular** (cevap verilmemeli):

| No | Soru | En yüksek benzerlik | Belge göstermedi |
|---|---|---|---|
| 21 | Galatasaray kaç kupa kazandı? | 0.16 | ✓ |
| 22 | Kek kaç derecede pişer? | 0.03 | ✓ |
| 23 | Euro yükselir mi? | 0.22 | ✗ |
| 24 | Vize sınavı ne zaman? | 0.21 | ✓ |
| 25 | Eski kıyafetleri nereye verebilirim? | 0.16 | ✓ |
| 26 | Wifi şifremi unuttum ne yapmalıyım? | 0.14 | ✓ |
| 27 | Edirne'de gezilecek yerler nereler? | 0.03 | ✓ |
| 28 | Hangi laptop oyun için daha iyi? | 0.24 | ✗ |

## 2. Doğrulama ajanı: 20 karar açıklaması

| Ölçüt | Sonuç |
|---|---|
| Açıklamalardaki sayılar | 37 |
| Sistemde karşılığı olmayan sayı | 0 |
| Karar doğru aktarıldı | 20 / 20 |
| Dayandığı kural belgesi gösterildi | 20 / 20 |
| Ajan karar veya tutarı değiştirmedi | 20 / 20 |

| Durum | Açıklama | Gösterilen kural |
|---|---|---|
| agirlik | Terazi 114,7 g ölçtü; tablet için kabul aralığı 200–1.000 g. Atık geri verildi, ödeme yapılmadı.   | Kabul kuralları › Ağırlık kontrolü |
| degersiz | Atığın değeri işleme maliyetini karşılamadı; ödenebilecek tutar 1,00 TL'nin altında. Bu bir hile şüphesi değildir. Atık geri verildi, ödeme yapılmadı.   | Ödeme kuralları › Değersiz sayılan atık |
| degersiz | Atığın değeri işleme maliyetini karşılamadı; ödenebilecek tutar 1,00 TL'nin altında. Bu bir hile şüphesi değildir. Atık geri verildi, ödeme yapılmadı.   | Ödeme kuralları › Değersiz sayılan atık |
| kabul | Atık tablet olarak kabul edildi. Terazi 589,4 g ölçtü; bu tür için kabul aralığı 200–1.000 g. Kamera güveni %72. 21,51 TL ödendi.   | Ödeme kuralları › Ödeme nasıl hesaplanır |
| kabul | Atık dizüstü bilgisayar olarak kabul edildi. Terazi 1.886,4 g ölçtü; bu tür için kabul aralığı 800–4.500 g. Kamera güveni %85. 53,03 TL ödendi.   | Ödeme kuralları › Ödeme nasıl hesaplanır |
| degersiz | Atığın değeri işleme maliyetini karşılamadı; ödenebilecek tutar 1,00 TL'nin altında. Bu bir hile şüphesi değildir. Atık geri verildi, ödeme yapılmadı.   | Ödeme kuralları › Değersiz sayılan atık |
| kabul | Atık dizüstü bilgisayar olarak kabul edildi. Terazi 3.091,1 g ölçtü; bu tür için kabul aralığı 800–4.500 g. Kamera güveni %90. 65,85 TL ödendi.   | Ödeme kuralları › Ödeme nasıl hesaplanır |
| guvenli_bolme | 309,1 g ağırlığındaki pil güvenli bölmeye alındı. Yangın riski nedeniyle pil için ödeme yapılmaz.   | Li-iyon pil güvenliği › Pil için neden ödeme yapılmaz |
| yanlis_beyan | Beyan küçük ev aleti, ama kamera %93 güvenle cep telefonu gördü. Atık geri verildi, ödeme yapılmadı.   | Kabul kuralları › Kamera kontrolü |
| yanlis_beyan | Beyan küçük ev aleti, ama kamera %92 güvenle elektronik devre kartı (genel) gördü. Atık geri verildi, ödeme yapılmadı.   | Kabul kuralları › Kamera kontrolü |
| yanlis_beyan | Beyan tablet, ama kamera %66 güvenle telefon devre kartı gördü. Atık geri verildi, ödeme yapılmadı.   | Kabul kuralları › Kamera kontrolü |
| metal_yok | Metal sensörü hiç metal algılamadı; elektronik atıkta metal beklenir. Atık geri verildi, ödeme yapılmadı.   | Kabul kuralları › Metal sensörü kontrolü |
| inceleme | Atık operatör incelemesinde: kamera yalnızca %53 emin (eşik %60). Henüz ödeme yapılmadı. Onaylanırsa 4,48 TL ödenecek.  **Operatöre öneri:** Karar vermeden önce atığa gözle bakılmalı: kamera (emin olmasa da) dizüstü bilgisayar gördü. Karar operatörün.   | Kabul kuralları › Operatör incelemesi |
| inceleme | Atık operatör incelemesinde: ağırlık 4.032,1 g, inceleme sınırı 3.200 g. Henüz ödeme yapılmadı. Onaylanırsa 46,09 TL ödenecek.  **Operatöre öneri:** Karar vermeden önce atığa gözle bakılmalı: ağırlık tipik değerin belirgin üstünde. Karar operatörün.   | Kabul kuralları › Operatör incelemesi |
| inceleme | Atık operatör incelemesinde: kamera yalnızca %27 emin (eşik %60). Henüz ödeme yapılmadı. Onaylanırsa 106,26 TL ödenecek.  **Operatöre öneri:** Karar vermeden önce atığa gözle bakılmalı: kamera (emin olmasa da) küçük ev aleti gördü. Karar operatörün.   | Kabul kuralları › Operatör incelemesi |
| guvenli_bolme | 291,5 g ağırlığındaki pil güvenli bölmeye alındı. Yangın riski nedeniyle pil için ödeme yapılmaz.   | Li-iyon pil güvenliği › Pil için neden ödeme yapılmaz |
| metal_yok | Metal sensörü hiç metal algılamadı; elektronik atıkta metal beklenir. Atık geri verildi, ödeme yapılmadı.   | Kabul kuralları › Metal sensörü kontrolü |
| guvenli_bolme | 537,8 g ağırlığındaki pil güvenli bölmeye alındı. Yangın riski nedeniyle pil için ödeme yapılmaz.   | Li-iyon pil güvenliği › Pil için neden ödeme yapılmaz |
| metal_yok | Metal sensörü hiç metal algılamadı; elektronik atıkta metal beklenir. Atık geri verildi, ödeme yapılmadı.   | Kabul kuralları › Metal sensörü kontrolü |
| kamera_yok | Kamera %62 güvenle elektronik olmayan bir nesne gördü, beyan ise elektronik kablo. Atık geri verildi, ödeme yapılmadı.   | Kabul kuralları › Kamera kontrolü |

## Sınırlılıklar

- Soruları ve belgeleri aynı araç (yapay zekâ) yazdı; gerçek kullanıcı soruları daha farklı ve zor olabilir.
- Kural modunda açıklamalar şablondan üretilir, bu yüzden sayıların doğru çıkması beklenen sonuçtur. Bu ölçüm asıl Gemini modunda anlamlıdır; Gemini'nin denetimden geçmeyen cevapları zaten kullanılmaz.
- Benzerlik eşiği (0,13) sezgiseldir.
