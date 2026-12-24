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
        M["machine<br/>kabul ve ödeme KARARI"]
        F["factory<br/>sevkiyat, fire, kütle dengesi"]
        AI["ai/classifier<br/>ai/forecast"]
        AG["ai/agents + ai/rag<br/>okur ve ÖNERİR"]
        U["units<br/>birim dönüşümü"]
    end

    DB[("Veritabanı<br/>SQLite → PostgreSQL")]
    CSV["data/*.csv<br/>kaynaklı başlangıç verisi"]
    KB["bilgi/*.md<br/>RAG belge havuzu"]

    UI --> Cekirdek
    API --> Cekirdek
    NLP -. "HTTP ile" .-> API
    Cekirdek --> DB
    CSV -- "seed.py" --> DB
    KB --> AG
    AG -- "salt okunur araçlar" --> M
    AG -- "öneri (onay bekliyor)" --> F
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

Bilinçli olarak **kullanılmayanlar:** PyTorch ve TensorFlow (görüntü verisi yok; metin sınıflandırma için gereksiz ağırlık), vektör veritabanı (33 parçalık belge havuzu için TF-IDF yeterli ve tekrarlanabilir), React (ikinci bir dil ve derleme zinciri gerektirir).

## Ajanlar ve RAG

| Ajan | Girdi (salt okunur araçlar) | Çıktı | Kararı veren |
|---|---|---|---|
| Tanıma (`classifier.py`) | Atık adı | Tür önerisi ve olasılık | Kullanıcı |
| Doğrulama (`explain_deposit`) | İşlem, kurallar, belgeler | Karar açıklaması, operatöre öneri | Operatör |
| Planlama (`plan_shipments`) | Doluluk, 14 günlük dolma hızı | Öncelikli sevkiyat önerisi | Yönetici |
| Fabrika (`explain_shipment`) | Kütle dengesi raporu | Fire ve geri kazanım özeti | Yönetici |
| Politika (`rag.answer`) | `bilgi/` belgeleri | Kaynaklı cevap | (karar yok) |

**Sınır:** Ajanların araç listesinde ödeme, kabul, inceleme veya sevkiyat onayı fonksiyonu yoktur; Gemini de yalnızca bu listeden seçebilir. Bu, `tests/test_v06_ajanlar.py` içinde denetlenir.

**İki beyin:** Varsayılan beyin denetlenebilir kurallardır ve anahtarsız çalışır. Kullanıcı Gemini'yi açarsa model araçları kendisi seçip çağırır. Metni `guard.py` denetler: sistemde karşılığı olmayan sayı, olmayan bölme veya kaynaksız cevap varsa metin atılır, kural cevabı kullanılır.

**RAG akışı:** belge → `##` başlığına göre parça → `{{ayar}}` yerlerine güncel ayar değeri → kelime ve harf TF-IDF + kelime kapsama puanı → eşik → kaynaklı cevap ya da "bulamadım".

## Atığın yolu

```mermaid
flowchart LR
    A[Atık] --> B{Kamera, metal, ağırlık, sıklık}
    B -- hile şüphesi --> R[Red]
    B -- pil --> P[Güvenli bölme, ödemesiz]
    B -- emin değil --> I[İnceleme] --> O{Operatör}
    O -- reddet --> R
    O -- onayla --> K
    B -- uygun --> K[Kabul + ödeme]
    K --> S[Planlama ajanı sevkiyat önerir] --> Y{Yönetici}
    P --> S
    Y -- onayla --> T{Fabrika tartımı ±%2} -- uygun --> F[İşleme adımları] --> G[Fire ve geri kazanım raporu]
    T -- fark var --> Y
```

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
        bool is_simulated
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
    SHIPMENTS ||--o{ MACHINE_DEPOSITS : "taşır"
    SHIPMENTS ||--o{ SHIPMENT_OUTPUTS : "geri kazanım"
    MACHINE_DEPOSITS |o--o| WASTE_RECORDS : "kabul edilince"
    MACHINE_DEPOSITS {
        string decision "kabul / guvenli_bolme / inceleme / red"
        string review_code
        float payout
        float proposed_payout
        bool is_simulated
    }
    SHIPMENTS {
        string status "onerildi / yolda / tartim_farki / isleniyor / tamamlandi / reddedildi"
        string reason
        float sent_kg
        float received_kg
        string decided_by_name
    }
    AGENT_RUNS {
        string agent
        string brain "kural / gemini"
        text steps "araç günlüğü"
    }
    MATERIAL_TRANSACTIONS {
        float quantity_g
        float original_quantity
        string original_unit
        string channel "web / api / nlp / makine"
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
| Kural ve mevzuat soruları | RAG: TF-IDF getirme + kaynaklı alıntı (isteğe bağlı Gemini) | İlk 1 / ilk 3 isabet, cevapta beklenen bilgi, konu dışını reddetme |
| Karar ve rapor açıklaması | Ajan + sayı denetimi | Sistemde karşılığı olmayan sayı adedi, kararın değişmemesi |

Sonraki sürüm için öneri: gerçek fotoğraflarla görüntüden tür tanıma ve bağımsız kullanıcı sorularıyla RAG ölçümü.
