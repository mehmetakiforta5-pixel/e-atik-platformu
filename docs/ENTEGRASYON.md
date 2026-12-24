# İkinci proje ile entegrasyon sözleşmesi

**İkinci proje:** Akıllı materyal girdi ve işleme sistemi (doğal dil ile "100 gram bakır girişi yap" gibi komutlar).

**Durum:** Bu proje şu an geliştirilmiyor. Ana proje ona **bağımlı değildir**. Burada yalnızca ileride nasıl bağlanacağı tanımlanmıştır.

## Sorumluluk ayrımı

| İş | Kimin görevi? |
|---|---|
| Metni anlamak (niyet, materyal adı, miktar, birim, tarih aralığı) | **2. proje** (NLP) |
| Materyal adını veritabanındaki kayda eşlemek | Ana proje: `GET /api/v1/materials/resolve` |
| Birim dönüşümü ve doğrulama | Ana proje: `ewaste/units.py`, `POST /api/v1/units/convert` |
| Kayıt altına alma | Ana proje: `POST /api/v1/transactions` |
| Hesaplama ve raporlama | Ana proje |

NLP sistemi sayı hesaplamaz ve veritabanına doğrudan yazmaz. Yalnızca API'yi çağırır. Böylece hesaplamalar tek yerde kalır ve test edilebilir.

## Komut → API eşlemesi

| Doğal dil komutu | Çağrılacak uç nokta |
|---|---|
| "100 gram bakır girişi yap" | `POST /api/v1/transactions` → `{"material":"bakır","quantity":100,"unit":"gram","channel":"nlp","raw_text":"100 gram bakır girişi yap"}` |
| "250 gram alüminyum ekle" | aynı uç nokta, `material: "alüminyum"` |
| "1 kilogram demir girişi yap" | aynı uç nokta, `quantity: 1, unit: "kilogram"` (sistem 1000 g olarak saklar) |
| "50 gram bakırın ekonomik değerini hesapla" | `POST /api/v1/value/calculate` → `{"items":[{"material":"bakır","quantity":50,"unit":"g"}]}` |
| "Son bir ayda girilen toplam bakır miktarını göster" | `GET /api/v1/transactions/summary?material=bakır&start=2026-11-12` |
| "Bakır ve alüminyum miktarlarını karşılaştır" | `GET /api/v1/transactions/compare?materials=bakır,alüminyum` |

## Kurallar

- `channel` alanı `"nlp"` olmalıdır. Böylece raporlarda hangi kayıtların doğal dil ile girildiği ayrılabilir.
- `raw_text` alanına kullanıcının **ham komutu** yazılmalıdır. Bu alan NLP sisteminin doğruluğunu sonradan ölçmek için gereklidir.
- NLP emin değilse (örn. birim yoksa) **kayıt yapmamalı**, kullanıcıya sormalıdır. Ana proje birimsiz veya bilinmeyen birimli isteği zaten `400` hatasıyla reddeder.
- Yazma isteklerinde `X-API-Key` başlığı zorunludur. Sunucuda `EWASTE_API_KEY` tanımlı değilse yazma uç noktaları kapalıdır (403).

## Hazır yardımcılar

```python
from ewaste.units import parse_quantity      # "1,5 kg" -> (1.5, "kg")
from ewaste.services.materials import resolve_material  # "bakir" / "Cu" / "copper" -> Bakır
```

Bu iki fonksiyon NLP sisteminin işini kolaylaştırmak için ana projede hazır tutulmuştur ve testleri `tests/test_units.py` ile `tests/test_core.py` içindedir.
