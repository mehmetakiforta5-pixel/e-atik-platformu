# ♻️ Yapay Zekâ Destekli E-Atık Yönetim ve Geri Kazanım Analiz Platformu

Elektronik atıkların dijital olarak kaydedildiği, **kaynaklı literatür verisiyle** materyal bileşiminin tahmin edildiği, geri kazanılabilir materyallerin ekonomik değerinin hesaplandığı ve sonuçların panelde raporlandığı, tamamen Python ile yazılmış bir platform.

> Bu depo bir üniversite öğrenci projesinin (TÜBİTAK 2242 hedefli) ilk çalışan sürümüdür (v0.1).

## Temel ilkeler

| İlke | Sistemde nasıl uygulanıyor? |
|---|---|
| **Tahmin ≠ ölçüm** | Her materyal satırı `tahmin` veya `olcum` olarak işaretlenir. Ölçüm girilirse o materyalin tahmini kaldırılır. Ağırlık için de "tartıldı / tartılmadı / kategori ortalaması" ayrımı yapılır. |
| **Kaynaksız veri yok** | Her bileşim, ağırlık ve fiyat verisi `data/sources.csv` içindeki bir kaynağa bağlıdır. Kaynaklı verisi olmayan kategoride (örn. şarj cihazı) sistem **sayı uydurmaz**, uyarı verir. |
| **Belirsizlik gösterilir** | Kaynak aralık veriyorsa (ortalama ± standart sapma, min–max) sonuç aralıkla birlikte gösterilir. Her tahmin bir güven düzeyi taşır. |
| **Brüt değer ≠ kâr** | Ekonomik değer, miktar × birim fiyat olarak hesaplanan **brüt materyal değeridir**. Toplama, taşıma, işleme ve enerji maliyetleri ayrıca girilip düşülür. |
| **Eski fiyat uyarısı** | Fiyatlar tarihleriyle saklanır, geçmiş korunur. 90 günden eski fiyatlar için uyarı verilir. |

## Özellikler

- **E-atık kaydı:** ad, kategori, marka/model, adet, ağırlık (tartıldı mı?), durum, tarih
- **Yapay zekâ ile kategori önerisi:** TF-IDF + lojistik regresyon (scikit-learn). Emin olmadığında kullanıcıdan onay ister. Kullanıcı onayları yeni eğitim verisi olur.
- **Materyal bileşimi tahmini:** `ağırlık × kaynaktaki g/kg`, belirsizlik aralığı ve güven düzeyiyle
- **Gerçek ölçüm girişi:** ölçüm yöntemi zorunludur ve aynı materyalin tahmininin yerini alır
- **Ekonomik değer:** kayıt bazında veya serbest hesaplayıcıyla (örn. 100 g bakır + 20 g alüminyum + 5 g demir), maliyet düşümüyle birlikte
- **Karar destek önerileri:** batarya güvenliği, tehlikeli madde, devre kartlarının ayrı akışı, tartım önerisi ve benzeri; her öneri gerekçesiyle verilir
- **Analiz paneli:** kategori dağılımı, materyal miktarları (tahmin ve ölçüm ayrı), brüt değer, zaman serisi, eğilim tahmini ve **veri kalitesi göstergeleri**
- **Excel ve PDF rapor**
- **Kullanıcı / yönetici rolleri:** yönetici fiyat, geri kazanım oranı, kullanıcı ve model yönetimini yapar
- **REST API:** ikinci proje (doğal dil ile materyal girişi) için hazır uç noktalar

## En kolay yol: çift tıkla başlat

1. [python.org/downloads](https://www.python.org/downloads/) adresinden **Python 3.11 veya 3.12** kurun. Windows'ta kurulumun ilk ekranındaki **"Add python.exe to PATH"** kutusunu işaretleyin.
2. Projeyi indirip zip'ten çıkarın. Zip'in içinden çalıştırmayın, önce klasöre çıkarın.
3. **Windows:** `baslat.bat` dosyasına çift tıklayın.
   **macOS:** `baslat.command` dosyasına sağ tıklayıp **Aç** seçin. Linux'ta terminalden `./baslat.command` çalıştırın.
4. İlk açılışta paketler yüklenir (internet gerekir, birkaç dakika sürebilir). Sonraki açılışlar hızlıdır.
5. Tarayıcıda `http://localhost:8501` açılır. İlk ekranda yönetici hesabınızı oluşturun.

## Elle kurulum

Python 3.10 veya üstü gerekir.

```bash
git clone https://github.com/KULLANICI_ADI/e-atik-platformu.git
cd e-atik-platformu

# Sanal ortam (önerilir)
python -m venv .venv
# Windows:  .venv\Scripts\activate
# macOS / Linux:  source .venv/bin/activate

pip install -r requirements.txt

# Veritabanını kur, kaynaklı verileri yükle, yapay zekâ modelini eğit
python scripts/init_db.py
```

## Çalıştırma

**Web arayüzü:**

```bash
streamlit run app/streamlit_app.py
```

Tarayıcıda `http://localhost:8501` açılır. İlk girişte sistem sizden **ilk yönetici hesabını** oluşturmanızı ister. Varsayılan şifre yoktur.

**REST API** (ikinci proje ve diğer yazılımlar için):

```bash
uvicorn api.main:app --reload
```

Otomatik belgeler: `http://127.0.0.1:8000/docs`

**Testler:**

```bash
pytest
```

**Yapay zekâ modelinin başarısını ölçmek için:**

```bash
python scripts/evaluate_classifier.py
```

## Proje yapısı

```
e-atik-platformu/
├── ewaste/                 # ÇEKİRDEK: tüm iş kuralları (arayüzden ve API'den bağımsız)
│   ├── models.py           # veritabanı tabloları
│   ├── units.py            # birim dönüşümü ve miktar ayrıştırma ("1,5 kg" → 1500 g)
│   ├── seed.py             # data/*.csv dosyalarını veritabanına yükler
│   ├── services/           # kayıt, tahmin, değer, istatistik, rapor, hareketler, kullanıcı
│   └── ai/                 # sınıflandırıcı ve zaman serisi eğilim tahmini
├── app/streamlit_app.py    # web arayüzü
├── api/main.py             # REST API (FastAPI)
├── data/                   # KAYNAKLI başlangıç verileri (CSV, GitHub'da izlenebilir)
├── scripts/                # kurulum, eğitim ve değerlendirme betikleri
├── tests/                  # otomatik testler (pytest)
└── docs/                   # mimari, veri kaynakları, entegrasyon, TÜBİTAK planı
```

## Belgeler

- [docs/MIMARI.md](docs/MIMARI.md): sistem mimarisi ve veritabanı şeması
- [docs/VERI_KAYNAKLARI.md](docs/VERI_KAYNAKLARI.md): kullanılan veriler, kaynakları, sınırlılıkları ve yeni veri ekleme
- [docs/ENTEGRASYON.md](docs/ENTEGRASYON.md): ikinci proje (doğal dil girişi) ile entegrasyon sözleşmesi
- [docs/TUBITAK_PLANI.md](docs/TUBITAK_PLANI.md): araştırma problemi, hipotezler, performans ölçütleri, test planı ve takvim
- [docs/siniflandirici_degerlendirme.md](docs/siniflandirici_degerlendirme.md): son model değerlendirme çıktısı

## Bilinen sınırlılıklar (v0.1)

- Bileşim verisi yalnızca **cep telefonu, telefon devre kartı, bilgisayar anakartı ve Li-iyon batarya** için var. Diğer kategoriler için kaynaklı veri eklenmesi gerekiyor.
- Başlangıç fiyatları **2014 ortalamalarıdır** (Cucchiella vd., 2015). Kullanmadan önce Yönetim > Fiyatlar bölümünden güncel fiyat girin.
- Geri kazanım oranları kaynaklı bir değer girilene kadar **boştur**. Bu durumda "geri kazanılabilir miktar" yerine "teorik içerik" gösterilir.
- Sınıflandırıcı, ekibin hazırladığı 155 örnekle eğitilmiştir. Bilimsel değerlendirme için gerçek kullanıcı kayıtlarından ayrı bir test seti gerekir.
- Güven skoru sezgiseldir ve deneysel olarak kalibre edilmelidir (bkz. TÜBİTAK planı).

## Lisans

MIT. Bkz. [LICENSE](LICENSE).
