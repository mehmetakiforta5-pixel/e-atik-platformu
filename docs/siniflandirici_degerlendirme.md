# Sınıflandırıcı değerlendirmesi (çapraz doğrulama)

> Bu dosya elle yazılmaz. Üreten komut: `python scripts/evaluate_classifier.py`  
> Tarih: 2026-12-24 23:03 · sürüm 0.6.0 · temel commit a6b3203

- Örnek sayısı: 167
- Yöntem: tabakalı 5-katlı çapraz doğrulama
- Doğruluk (accuracy): 0.760
- Makro F1: 0.765
- Basit karşılaştırma modeli (hep en sık sınıf): 0.180

> Değerlendirme ekibin hazırladığı başlangıç verisiyle yapıldı (167 örnek). Bu veri gerçek kullanıcı girdilerini tam temsil etmez; bilimsel raporda gerçek kullanıcı kayıtlarından oluşan AYRI bir test seti kullanılmalıdır.

```
                        precision    recall  f1-score   support

        batarya_li_ion       0.90      0.75      0.82        12
   bilgisayar_anakarti       0.65      0.92      0.76        12
          cep_telefonu       0.70      0.77      0.73        30
                 diger       0.83      0.45      0.59        11
    dizustu_bilgisayar       0.57      0.67      0.62        12
elektronik_devre_karti       0.71      0.83      0.77        12
                 kablo       0.92      1.00      0.96        12
        kucuk_ev_aleti       0.91      0.77      0.83        13
   masaustu_bilgisayar       0.88      0.70      0.78        10
            sabit_disk       1.00      1.00      1.00        10
           sarj_cihazi       0.90      0.82      0.86        11
                tablet       0.78      0.70      0.74        10
   telefon_devre_karti       0.50      0.50      0.50        12

              accuracy                           0.76       167
             macro avg       0.79      0.76      0.76       167
          weighted avg       0.77      0.76      0.76       167

```
