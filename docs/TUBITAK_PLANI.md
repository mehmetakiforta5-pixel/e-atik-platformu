# TÜBİTAK 2242 için araştırma planı (taslak)

> Başvuru takvimi, kategori ve belge şartları her yıl değişir. Başvurudan önce güncel çağrı metnini tubitak.gov.tr üzerinden kontrol edin.

## Araştırma problemi

E-atıkların materyal içeriği ve ekonomik değeri, tek tek ürün düzeyinde laboratuvar analizi yapılmadan bilinemez. Bu analizler pahalıdır. Literatürdeki bileşim verileri ise dağınıktır, farklı birimlerde verilir ve belirsizlikleri genellikle raporlanmaz.

**Soru:** Kaynaklı literatür verisi, ürün ağırlığı ve makine öğrenmesiyle yapılan kategori tahmini birleştirilerek, bir e-atığın materyal içeriği ve brüt değeri **belirsizliği açıkça raporlanarak** ne kadar doğru tahmin edilebilir?

## Özgün değer (dürüst değerlendirme)

| Özellik | Yeni mi? |
|---|---|
| Atık kayıt sistemi, panel, Excel/PDF | Hayır; standart yazılım özellikleri |
| Metin tabanlı kategori sınıflandırma | Yöntem yeni değil; Türkçe e-atık adları için uygulanması yeni bir veri katkısıdır |
| Her tahminde kaynak, aralık ve güven düzeyi gösterilmesi; tahmin ile ölçümün veri modelinde ayrılması | Mevcut hesaplayıcılarda nadir; **ana katkı adayı** |
| Brüt değer ile maliyet düşülmüş değerin ayrılması | Literatürde var (Cucchiella vd., 2015); öğrenci platformunda uygulanması |
| İnsan onayıyla kendini geliştiren sınıflandırıcı | Yöntem bilinen; e-atık kayıt bağlamında uygulanması |
| Doğal dil ile materyal girişine hazır API | Altyapı katkısı (2. proje) |

## Hipotezler

- **H1:** Karakter n-gram tabanlı sınıflandırıcı, Türkçe e-atık adlarında en sık sınıf tahmini yapan basit modele göre anlamlı ölçüde daha yüksek doğruluk sağlar. Hedef: ayrı test setinde makro F1 ≥ 0,80.
- **H2:** Kullanıcı onaylarıyla yeniden eğitim, sabit modele göre doğruluğu artırır. Ölçüm: onay sayısına göre öğrenme eğrisi.
- **H3:** Tartılmış ağırlıkla yapılan bileşim tahminleri, kategori ortalaması kullanılan tahminlere göre ölçüm değerlerine daha yakındır. Ölçüm: MAPE.
- **H4:** Sistemin verdiği belirsizlik aralıkları, ölçülen değerlerin önceden belirlenen bir oranını (örn. %68) kapsar. Ölçüm: aralık kapsama oranı.

## Performans ölçütleri

| Alan | Ölçüt | Nasıl? |
|---|---|---|
| Sınıflandırma | Doğruluk, makro F1, karışıklık matrisi | `scripts/evaluate_classifier.py`, `scripts/evaluate_testset.py` + gerçek kullanıcı kayıtlarından **ayrı** test seti |
| Bileşim tahmini | MAPE, aralık kapsama oranı | Literatürde ölçüm verisi olan **farklı** çalışmalarla veya laboratuvar ölçümüyle karşılaştırma |
| Hesaplama tutarlılığı | Birim testleri (%100 geçme) | `pytest` (güncel sayı komutun çıktısındadır) |
| Veri kalitesi | Analiz edilen kayıt, tartılmış ağırlık, onaylı kategori ve ölçüm satırı oranları | Panelde otomatik |
| Kullanılabilirlik | SUS (System Usability Scale) puanı | 10–20 kullanıcıyla anket |

## Deneysel test planı

1. **Veri toplama:** Gönüllülerden gerçek e-atık adları toplanır (hedef ≥ 300). Ad, kategori ve tartılmış ağırlık kaydedilir.
2. **Bölme:** Toplanan verinin %30'u kilitlenir (test seti) ve eğitimde hiç kullanılmaz.
3. **Sınıflandırıcı:** Başlangıç modeli, kullanıcı onaylı model ve basit karşılaştırma modeli test setinde karşılaştırılır (H1, H2).
4. **Bileşim:** Literatürde cihaz bazında ölçüm veren çalışmalardan (S1 dışındaki) örnekler alınır ve sistemin tahmini ile karşılaştırılır (H3, H4). Olanak varsa üniversite laboratuvarında birkaç PCB'nin XRF veya ICP analizi yapılır.
5. **Kullanılabilirlik:** SUS anketi uygulanır.
6. **Raporlama:** Tüm sonuçlar güven aralıklarıyla raporlanır. Başarısız hipotezler de raporlanır.

## 8 haftalık takvim (2 kişi)

İş bölümü, verilen öneriden biraz farklıdır: iki kişinin de hem kod hem veri tarafında çalışması, bir kişi eksik kaldığında projenin durmasını engeller.

| Hafta | Kişi A (çekirdek + yapay zekâ) | Kişi B (veri + arayüz + test) | Teslim edilebilir çıktı |
|---|---|---|---|
| 1 | Kurulum, kodu okuma, `pytest` çalıştırma | Kurulum, arayüzü uçtan uca deneme, hata listesi | Herkesin bilgisayarında çalışan sistem + GitHub reposu |
| 2 | Orijinal UNEP tablosunu bulup S2'yi doğrulama | Yeni bileşim kaynakları: dizüstü, şarj cihazı, kablo | `data/` içinde ≥ 3 yeni kaynaklı kategori |
| 3 | Güncel fiyat kaynağı belirleme ve fiyat girişi | Gerçek e-atık adı toplama formu | Güncel fiyatlar + toplama başlangıcı |
| 4 | Sınıflandırıcıyı yeni veriyle yeniden eğitme | Veri toplama (hedef 300 ad) | Kilitli test seti |
| 5 | H1–H2 deneyleri, öğrenme eğrisi | Arayüz iyileştirmeleri, kullanıcı geri bildirimi | Sınıflandırma sonuç tablosu |
| 6 | H3–H4: bileşim doğrulama analizi | Geri kazanım oranı kaynakları | Bileşim doğrulama tablosu |
| 7 | API ve dokümantasyon | SUS anketi | Kullanılabilirlik sonuçları |
| 8 | Akademik rapor: yöntem ve bulgular | Akademik rapor: literatür ve sunum | Rapor + sunum + etiketli sürüm (v1.0) |

## Riskler

| Risk | Etki | Önlem |
|---|---|---|
| Bileşim verisinin az ve eski olması | Tahmin doğruluğu düşük kalır | Kaynak türü ve tarihi gösterilir; yeni kaynak ekleme 2. haftada başlar |
| Ölçüm verisi bulunamaması | H3–H4 test edilemez | Literatürdeki bağımsız ölçüm çalışmaları kullanılır; sınırlılık olarak raporlanır |
| Başlangıç eğitim verisinin ekip tarafından yazılmış olması | Doğruluk olduğundan yüksek görünür | Gerçek kullanıcı verisinden ayrı test seti |
| Fiyatların eskimesi | Değerler yanıltıcı olur | Tarih saklanır, 120 gün uyarısı verilir, brüt ≠ kâr vurgulanır |
| "Yapay zekâ yeterince güçlü değil" eleştirisi | Jüri değerlendirmesi | Ölçülebilir ML (H1–H2) + belirsizlik yönetimi katkısı öne çıkarılır |
