# Sistem mimarisi

## Katmanlar

```mermaid
flowchart TB
    subgraph Giris["Giriş kanalları"]
        UI["Web arayüzü<br/>(Streamlit)"]
        API["REST API<br/>(FastAPI)"]
        NLP["2. proje: Doğal dil girişi<br/>(gelecekte, ayrı)"]
    end

    subgraph Cekirdek["Çekirdek paket: ewaste/"]
        S1["records<br/>kayıt"]
        S2["estimation<br/>bileşim tahmini"]
        S3["valuation<br/>ekonomik değer"]
        S4["transactions<br/>materyal hareketleri"]
        S5["stats + export<br/>panel ve rapor"]
        S6["recommendations<br/>karar destek"]
        AI["ai/classifier<br/>ai/forecast"]
        U["units<br/>birim dönüşümü"]
    end

    DB[("Veritabanı<br/>SQLite → PostgreSQL")]
    CSV["data/*.csv<br/>kaynaklı başlangıç verisi"]

    UI --> Cekirdek
    API --> Cekirdek
    NLP -. "HTTP ile" .-> API
    Cekirdek --> DB
    CSV -- "seed.py" --> DB
```

**Neden bu yapı?**

- Arayüz ve API **hiç hesaplama yapmaz**; yalnızca `ewaste/services` fonksiyonlarını çağırır. Arayüzü ileride React ile değiştirseniz bile çekirdek aynı kalır.
- İkinci proje (doğal dil) ana projenin içine gömülmez. API üzerinden bağlanır. Ana proje NLP olmadan tamamen çalışır.
- Veritabanı adresi tek bir ortam değişkeninden (`EWASTE_DATABASE_URL`) okunur. SQLite'tan PostgreSQL'e geçişte kod değişmez.

## Teknoloji seçimleri

| Katman | Seçim | Gerekçe |
|---|---|---|
| Dil | Python | Veri analizi, yapay zekâ ve web için tek dil; öğrenmesi kolay |
| Arayüz | Streamlit | Yalnızca Python; grafik, form ve tablo hazır; JavaScript gerekmez |
| API | FastAPI | Otomatik belge (`/docs`), tip denetimi, ikinci proje için standart REST |
| Veritabanı | SQLite + SQLAlchemy | Kurulum gerektirmez; ORM sayesinde PostgreSQL'e geçiş kolay |
| Yapay zekâ | scikit-learn | Küçük veriyle çalışan, yorumlanabilir modeller; GPU gerekmez |
| Grafik | Plotly | Etkileşimli grafikler |
| Rapor | openpyxl, fpdf2 | Ücretsiz, Excel ve PDF |

Bilinçli olarak **kullanılmayanlar:** PyTorch ve TensorFlow (görüntü verisi yok; metin sınıflandırma için gereksiz ağırlık), ücretli LLM API'leri (bütçe ve tekrarlanabilirlik), React (ikinci bir dil ve derleme zinciri gerektirir).

## Veritabanı şeması

```mermaid
erDiagram
    SOURCES ||--o{ COMPOSITION_PROFILES : "dayanak"
    SOURCES ||--o{ MATERIAL_PRICES : "dayanak"
    CATEGORIES ||--o{ COMPOSITION_PROFILES : "içerir"
    MATERIALS ||--o{ COMPOSITION_PROFILES : ""
    MATERIALS ||--o{ MATERIAL_PRICES : "fiyat geçmişi"
    USERS ||--o{ WASTE_RECORDS : "oluşturur"
    CATEGORIES ||--o{ WASTE_RECORDS : ""
    WASTE_RECORDS ||--o{ RECORD_MATERIALS : "tahmin / ölçüm"
    MATERIALS ||--o{ RECORD_MATERIALS : ""
    MATERIALS ||--o{ MATERIAL_TRANSACTIONS : "giriş / çıkış"
    CATEGORIES ||--o{ TRAINING_SAMPLES : "etiket"

    WASTE_RECORDS {
        int id
        string name
        string category_method "kullanici / yapay_zeka / yapay_zeka_onayli"
        float weight_kg
        bool weight_is_measured
        string status
    }
    RECORD_MATERIALS {
        string value_type "tahmin / olcum"
        float quantity_g
        float min_g
        float max_g
        float recoverable_g
        float confidence
    }
    COMPOSITION_PROFILES {
        float typical_g_per_kg
        float min_g_per_kg
        float max_g_per_kg
        string data_type
    }
    MATERIAL_TRANSACTIONS {
        float quantity_g
        float original_quantity
        string original_unit
        string channel "web / api / nlp"
        string raw_text
    }
```

## Yapay zekânın kullanıldığı yerler

| Nokta | Yöntem | Nasıl ölçülür? |
|---|---|---|
| Atık adından kategori önerisi | TF-IDF karakter n-gram + lojistik regresyon | Doğruluk, makro F1, karışıklık matrisi (çapraz doğrulama + ayrı test seti) |
| İnsan geri bildirimiyle öğrenme | Onaylanan kayıtlar eğitim verisine eklenir | Onay sayısı arttıkça doğruluk eğrisi |
| Aylık atık miktarı eğilimi | Doğrusal regresyon (en az 3 ay veri) | R², geriye dönük test (son ayları saklayıp tahmin etme) |
| Bileşim tahmini | Kaynaklı profil × ağırlık (istatistiksel, ML değil) | Laboratuvar/ölçüm verisiyle karşılaştırma (MAPE, aralık kapsama oranı) |

Sonraki sürümler için öneriler: ağırlık eksikken marka/modelden ağırlık tahmini (regresyon) ve yerel LLM (Ollama) ile rapor açıklaması üretme. İkincisi isteğe bağlı olmalı ve hesaplamaya karışmamalıdır.
