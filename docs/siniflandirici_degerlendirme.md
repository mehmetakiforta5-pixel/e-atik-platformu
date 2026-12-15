# Sınıflandırıcı değerlendirmesi (2026-12-12 22:49)

- Örnek sayısı: 155
- Yöntem: tabakalı 5-katlı çapraz doğrulama
- Doğruluk (accuracy): 0.787
- Makro F1: 0.794
- Basit karşılaştırma modeli (hep en sık sınıf): 0.116

> Değerlendirme ekibin hazırladığı başlangıç verisiyle yapıldı (155 örnek). Bu veri gerçek kullanıcı girdilerini tam temsil etmez; bilimsel raporda gerçek kullanıcı kayıtlarından oluşan AYRI bir test seti kullanılmalıdır.

```
                        precision    recall  f1-score   support

        batarya_li_ion       1.00      0.75      0.86        12
   bilgisayar_anakarti       0.79      0.92      0.85        12
          cep_telefonu       0.69      0.61      0.65        18
                 diger       0.55      0.55      0.55        11
    dizustu_bilgisayar       0.62      0.83      0.71        12
elektronik_devre_karti       0.82      0.75      0.78        12
                 kablo       0.92      1.00      0.96        12
        kucuk_ev_aleti       0.91      0.77      0.83        13
   masaustu_bilgisayar       0.89      0.80      0.84        10
            sabit_disk       1.00      1.00      1.00        10
           sarj_cihazi       0.90      0.82      0.86        11
                tablet       0.70      0.70      0.70        10
   telefon_devre_karti       0.67      0.83      0.74        12

              accuracy                           0.79       155
             macro avg       0.80      0.79      0.79       155
          weighted avg       0.80      0.79      0.79       155

```
