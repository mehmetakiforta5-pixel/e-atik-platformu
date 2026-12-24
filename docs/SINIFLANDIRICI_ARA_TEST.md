# Sınıflandırıcı: ara test seti

> Bu dosya elle yazılmaz. Üreten komut: `python scripts/evaluate_testset.py --dosya ara_test_seti.csv`  
> Tarih: 2026-12-25 00:09 · sürüm 0.6.0 · temel commit a6b3203

**Bu gerçek kullanıcı verisi değildir.** Adları yapay zekâ (Claude) yazdı. Eğitimde kullanılmaz; parmak izi dosyanın değişmediğini gösterir.

| Ölçüt | Sonuç |
|---|---|
| Dosyadaki ad | 132 |
| Eğitim verisine çok benzediği için ayıklanan | 7 |
| Ölçülen ad | 125 |
| Doğruluk | 0.840 |
| Makro F1 (hedef 0,80) | 0.842 |
| Modelin emin olduğu adlar | 92 (74%) |
| Emin olduğunda doğruluk | 0.946 |
| Dosya parmak izi (SHA-256) | `2c3e103059e8ba6e` |

**Ayıklanan adlar:** asansör kumanda kartı ≈ kumanda (0.81); laptop adaptörü 19v ≈ laptop şarj adaptörü (0.90); hoparlör kablosu ≈ hoparlör (0.84); el blenderi ≈ blender (0.81); türk kahvesi makinesi ≈ kahve makinesi (0.83); mekanik klavye ≈ klavye (0.82); usb flash bellek ≈ USB bellek flash (1.00)

**Yanlış sınıflandırılanlar**

| Ad | Doğrusu | Tahmin |
|---|---|---|
| LG G4 bozuk | cep_telefonu | sabit_disk |
| samsung a50 anakart | telefon_devre_karti | bilgisayar_anakarti |
| telefonun elektronik kartı | telefon_devre_karti | elektronik_devre_karti |
| acer laptop ana kartı | bilgisayar_anakarti | dizustu_bilgisayar |
| raspberry pi | elektronik_devre_karti | batarya_li_ion |
| bulaşık makinesi kartı | elektronik_devre_karti | kucuk_ev_aleti |
| led tv anakartı | elektronik_devre_karti | bilgisayar_anakarti |
| Lenovo IdeaPad 3 | dizustu_bilgisayar | tablet |
| ekranı kırık notebook | dizustu_bilgisayar | cep_telefonu |
| Samsung netbook | dizustu_bilgisayar | cep_telefonu |
| iMac 2011 | masaustu_bilgisayar | cep_telefonu |
| mini pc | masaustu_bilgisayar | tablet |
| General Mobile e-tab | tablet | cep_telefonu |
| WD Green 2TB | sabit_disk | cep_telefonu |
| samsung telefon pili | batarya_li_ion | cep_telefonu |
| ipad pili | batarya_li_ion | tablet |
| mutfak robotu | kucuk_ev_aleti | diger |
| saç maşası | kucuk_ev_aleti | masaustu_bilgisayar |
| vantilatör | kucuk_ev_aleti | diger |
| apple watch | diger | cep_telefonu |

```
                        precision    recall  f1-score   support

        batarya_li_ion       0.89      0.80      0.84        10
   bilgisayar_anakarti       0.82      0.90      0.86        10
          cep_telefonu       0.61      0.92      0.73        12
                 diger       0.78      0.88      0.82         8
    dizustu_bilgisayar       0.88      0.70      0.78        10
elektronik_devre_karti       0.86      0.67      0.75         9
                 kablo       1.00      1.00      1.00         9
        kucuk_ev_aleti       0.83      0.62      0.71         8
   masaustu_bilgisayar       0.89      0.80      0.84        10
            sabit_disk       0.90      0.90      0.90        10
           sarj_cihazi       1.00      1.00      1.00         9
                tablet       0.75      0.90      0.82        10
   telefon_devre_karti       1.00      0.80      0.89        10

              accuracy                           0.84       125
             macro avg       0.86      0.84      0.84       125
          weighted avg       0.86      0.84      0.84       125

```
