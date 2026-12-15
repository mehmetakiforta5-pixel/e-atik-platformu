- ekip üyesi = Mehmet Akif Orta
- sınıf = bilişm sistemleri ve teknolojileri 2.sınıf
- okul no = 2526006011
- e-posta = mehmetakiforta5@gmail.com
- tel = 05365746152


- 
- 
- ekip üyesi = Ahmet Metehan Emir
- sınıf = bilişm sistemleri ve teknolojileri 2.sınıf
- okul no = 2526006022
- e-posta = a.metehanemir@gmail.com
- tel = 05551951469
- 





# ♻️ Yapay Zekâ Destekli E-Atık Yönetim ve Geri Kazanım Analiz Platformu

Elektronik atıkların dijital olarak kaydedildiği, **kaynaklı literatür verisiyle** materyal bileşiminin tahmin edildiği, geri kazanılabilir materyallerin ekonomik değerinin hesaplandığı ve sonuçların panelde raporlandığı, tamamen Python ile yazılmış bir platform.

> Bu depo bir üniversite öğrenci projesidir (v0.5). Tüm tutarlar **Türk lirası (TL)** cinsindendir.

## Temel ilkeler

| İlke | Sistemde nasıl uygulanıyor? |
|---|---|
| **Tahmin ≠ ölçüm** | Her materyal satırı `tahmin` veya `olcum` olarak işaretlenir. Ölçüm girilirse o materyalin tahmini kaldırılır. Ağırlık için de "tartıldı / tartılmadı / kategori ortalaması" ayrımı yapılır. |
| **Kaynaksız veri yok** | Her bileşim, ağırlık ve fiyat verisi `data/sources.csv` içindeki bir kaynağa bağlıdır. Kaynaklı verisi olmayan kategoride (örn. şarj cihazı) sistem **sayı uydurmaz**, uyarı verir. |
| **Belirsizlik gösterilir** | Kaynak aralık veriyorsa (ortalama ± standart sapma, min–max) sonuç aralıkla birlikte gösterilir. Her tahmin bir güven düzeyi taşır. |
| **Brüt değer ≠ kâr** | Ekonomik değer, miktar × birim fiyat olarak hesaplanan **brüt materyal değeridir**. Toplama, taşıma, işleme ve enerji maliyetleri ayrıca girilip düşülür. |
| **Eski fiyat uyarısı** | Fiyatlar tarihleriyle saklanır, geçmiş korunur. 90 günden eski fiyatlar için uyarı verilir. |

## Özellikler

- **Ana ekran:** menü kutucukları en üstte (sol menü yok, hızlı ekleme de bir kutucuk); altında özet göstergeler, solda toplama noktalarından **canlı akış** (yeni gelen "YENİ" etiketiyle), sağda materyal grafiği ve "dikkat gerektirenler", en altta asistan
- **Açık / koyu tema:** her kullanıcı Ayarlar'dan seçer, seçimi hesabına kaydedilir
- **Ekle:** üç tür giriş: **cihaz** (telefon, laptop…), **parça** (kablo, devre kartı, batarya…) veya doğrudan **materyal** (örn. 500 g bakır). Marka ve model sorulmaz
- **Akıllı Toplama Noktaları (simülasyon) · Keşan / Edirne:** sayfa **gerçek Keşan haritasıyla** açılır (OpenStreetMap / Esri; sürüklenir, yakınlaştırılır; Klasik, OpenStreetMap, Açık sade, Koyu ve Uydu görünümleri). Şehrin işlek noktalarında **4 makine** vardır: KN-01 Kipa AVM, KN-02 Bendis AVM, KN-03 Topaloğlu Köftecisi, KN-04 Yusuf Çapraz kampüsü. Bir makineye tıklayınca o makinenin canlı görünümü açılır. Konumlar yaklaşıktır ve `data/machines.csv` dosyasından değiştirilebilir. Harita kütüphanesi (Leaflet) projenin içindedir; harita görüntüleri için internet gerekir.
  - Sistem **kendi kendine yaşar**: uygulama açıkken makinelere **durmadan** yeni ve farklı isimli ziyaretçiler gelir (1x hızda 5–20 saniyede bir, rastgele). Sistemin istatistikleri bu "dışarıdan gelen" atıklardan oluşur (elle giriş de yapılabilir).
  - Geçmiş günlerde **her gün farklı sayıda ziyaretçi** gelmiştir (ortalama 20; bir gün 10, başka gün 40 olabilir, hafta sonu daha kalabalık). Ortalama, Yönetim › Toplama noktası bölümünden değiştirilir.
  - İlk açılışta **son 4 haftanın verisi** üretilir; sistem önceden beri çalışıyormuş gibi görünür. Uygulama günlerce kapalı kalırsa aradaki günler de doldurulur.
  - **Çalışan makine şeması** (mavi baskı teknik çizim): son işlenen atık giriş kapağından bölmelere kadar canlandırılır; sensörlerden kontrol kartına (yapay zekâ modeli) akan veri, metal sinyali, kameranın tanıma çerçevesi ve canlı parça listesi gösterilir. Altında **"Atık makinenin içinde ne yaşıyor?"** bölümü vardır.
  - Makine kötüye kullanımı (taş koyma, ağırlık hilesi, yanlış beyan, kısa sürede tekrar atık) yakalamaya çalışır, pili ödemesiz güvenli bölmeye alır, kabul ettiği atık için tahminin **alt sınırı** üzerinden, işletme kâr payı düşülerek **sanal bakiye (TL)** öder.
  - **Simülasyon hızı** (1x, 5x, 20x), her makinenin kendi **bölme doluluk seviyesi** ve %80 üzerinde boşaltma uyarısı. Boşaltılan atıkların tahmini materyalleri Materyal hareketlerine "makine" kanalıyla işlenir.
- **Ana ekranda canlı akış:** "Az önce Ayşe K. 0,8 kg kablo bıraktı, 12,40 TL aldı" gibi satırlar
- **Toplama noktası istatistikleri** (tüm makineler veya tek makine): kâr-zarar (bugün / 7 gün / 30 gün), hile ve güvenlik (red nedenleri, önlenen yersiz ödeme), bölmeler, **çevresel etki** (kaçınılan CO₂, kaynak: Nuss & Eckelman 2014), **gelecek hafta tahmini** (hareketli ortalama + haftalık desen) ve gün × saat **yoğunluk haritası**
- **Asistan:** "En değerli materyal hangisi?", "Bakır fiyatı ne?", "Atığım neden reddedildi?" gibi soruları sistemin kendi verisinden cevaplar; anahtar gerektirmez. İsteğe bağlı Gemini bağlantısıyla serbest sorular da cevaplanır. Asistan **kayıt yapmaz** (bu, ayrı geliştirilecek doğal dil projesinin konusudur)
- **E-atık kaydı:** ad, kategori, adet, ağırlık (tartıldı mı?), durum, tarih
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

## Asistan için Gemini anahtarı (isteğe bağlı)

Anahtar olmadan asistan yerleşik modda çalışır. Serbest sorular için proje klasöründe `.streamlit/secrets.toml` dosyası oluşturup şunu yazın (bu dosya GitHub'a **yüklenmez**):

```toml
GEMINI_API_KEY = "anahtarınız"
```

## Örnek veri

Gösterim için son aylara yayılmış örnek kayıtlar ve toplama noktası işlemleri üretmek isterseniz:

```bash
python scripts/demo_data.py          # giriş: demo / demo12345
```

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
├── app/                    # web arayüzü: streamlit_app.py (giriş), ui.py (tema), ekranlar/ (sayfalar)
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

## Bilinen sınırlılıklar

- Kaynaklı bileşim verisi yalnızca **cep telefonu, telefon devre kartı, bilgisayar anakartı, Li-iyon batarya ve kablo** için var. Diğer kategoriler (şarj cihazı, dizüstü, tablet, küçük ev aleti…) için **"proje varsayımı"** olarak işaretlenmiş yaklaşık değerler kullanılır; bu tahminler her ekranda **"Düşük" güven** ile gösterilir.
- TL fiyatları Aralık 2026 civarı yaklaşık piyasa değerleridir (altın/gümüş/paladyum/platin gram fiyatları, bakır/alüminyum/demir hurda fiyatları); Yönetim › Fiyatlar bölümünden güncellenmelidir.
- Çevresel etki değerleri birincil üretim emisyonudur ve geri dönüşümün kendi emisyonu düşülmediği için **üst sınırdır**. Tahmin sekmesi basit bir istatistiksel yöntemdir.
- Toplama noktası bir **simülasyondur**: ziyaretçiler ve isimler uydurmadır, sensör değerleri gerçek ölçüm değildir; kabul aralıkları, işlem maliyeti ve kâr payı işletme varsayımlarıdır (Yönetim › Toplama noktası). Toplu test sonuçları kendi ürettiğimiz sentetik senaryolardaki başarıyı gösterir.
- Başlangıç fiyatları **2014 ortalamalarıdır** (Cucchiella vd., 2015). Kullanmadan önce Yönetim > Fiyatlar bölümünden güncel fiyat girin.
- Geri kazanım oranları kaynaklı bir değer girilene kadar **boştur**. Bu durumda "geri kazanılabilir miktar" yerine "teorik içerik" gösterilir.
- Sınıflandırıcı, ekibin hazırladığı 155 örnekle eğitilmiştir. Bilimsel değerlendirme için gerçek kullanıcı kayıtlarından ayrı bir test seti gerekir.
- Güven skoru sezgiseldir ve deneysel olarak kalibre edilmelidir (bkz. TÜBİTAK planı).

## Lisans

MIT. Bkz. [LICENSE](LICENSE).
