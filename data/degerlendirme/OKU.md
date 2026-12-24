# Değerlendirme verileri

| Dosya | Nedir? | Kim hazırladı? |
|---|---|---|
| `toplu_test_v05_400.csv` | Eski sürümün (v0.5) 400 senaryosu ve eski kararları. Düzeltme öncesi/sonrası karşılaştırması aynı senaryolarla yapılır. | Eski senaryo üreticisi (tohum 42) |
| `makine_senaryolari.csv` | Elle yazılmış 40 makine senaryosu ve beklenen kararlar. | Yapay zekâ (Claude) yazdı. **Bağımsız değildir**: kuralları yazan araçla aynı araçtır. |
| `ek_senaryolar.csv` | Kurallar bittikten sonra yazılan 35 ek senaryo. | Yapay zekâ (Claude) yazdı. |
| `ara_test_seti.csv` | Eğitim verisinden ayrı, 132 cihaz adı. | Yapay zekâ (Claude) yazdı. Gerçek kullanıcı verisi **değildir**. |
| `rag_gelistirme.csv` | Arama ayarları yapılırken bakılan 40 + 16 soru. | Yapay zekâ (Claude) yazdı. |
| `rag_sorulari.csv` | Son test: 20 belge sorusu + 8 konu dışı soru. Ayarlar dondurulduktan sonra yazıldı. | Yapay zekâ (Claude) yazdı; belgeleri yazan araçla aynıdır. |

Gerçek kişilerden toplanmış veri yoktur; bu, raporda sınırlılık olarak yazılıdır.

## Gerçek veri toplanırsa
- **Cihaz adları:** `ad,kategori` sütunlu `kilitli_test_seti.csv` oluşturun ve `python scripts/evaluate_testset.py --dosya kilitli_test_seti.csv` çalıştırın. Eğitim verisine çok benzeyen adlar otomatik ayıklanır.
- **Senaryolar:** `makine_senaryolari.csv` ile aynı sütunlarla `bagimsiz_senaryolar.csv` oluşturun ve `python scripts/evaluate_machine.py` çalıştırın.
