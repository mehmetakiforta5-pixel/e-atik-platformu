# ♻️ Yapay Zekâ Destekli E-Atık Yönetim ve Geri Kazanım Analiz Platformu

Elektronik atıkların dijital olarak kaydedildiği, **kaynaklı literatür verisiyle** materyal bileşiminin tahmin edildiği, geri kazanılabilir materyallerin ekonomik değerinin hesaplandığı ve sonuçların panelde raporlandığı, tamamen Python ile yazılmış bir platform.

| Ekip üyesi | Okul no | E-posta |
|---|---|---|
| Mehmet Akif Orta | 2526006011 | mehmetakiforta5@gmail.com |
| Ahmet Metehan Emir | 2526006022 | a.metehanemir@gmail.com |

Bilişim Sistemleri ve Teknolojileri, 2. sınıf · BST207-209

## 📄 Final raporu

- **[Final raporunu oku](docs/FINAL_RAPORU.md)** (GitHub'da doğrudan açılır) · [Word olarak indir](docs/FINAL_RAPORU.docx)
- **[Kontrol listesi](docs/KONTROL_LISTESI.md):** değerlendirmede istenen her madde, nerede yapıldığı ve nasıl deneneceği

Raporda kapsam değişikliğinin gerekçesi, mimari, ölçüm sonuçları, sınırlılıklar, ekibin katkısı ve yapay zekâ kullanım beyanı yer alır.

> Bu depo bir üniversite öğrenci projesidir (v0.6). Tüm tutarlar **Türk lirası (TL)** cinsindendir.

## Temel ilkeler

| İlke | Sistemde nasıl uygulanıyor? |
|---|---|
| **Tahmin ≠ ölçüm** | Her materyal satırı `tahmin` veya `olcum` olarak işaretlenir. Ölçüm girilirse o materyalin tahmini kaldırılır. Ağırlık için de "tartıldı / tartılmadı / kategori ortalaması" ayrımı yapılır. |
| **Kaynaksız veri yok** | Her bileşim, ağırlık ve fiyat verisi `data/sources.csv` içindeki bir kaynağa bağlıdır. Kaynak bulunamayan yerde değer "VARSAYIM" kaynağıyla ve **Düşük güven** etiketiyle gösterilir; hiç verisi olmayan türde sistem sayı üretmez. |
| **Belirsizlik gösterilir** | Kaynak aralık veriyorsa (ortalama ± standart sapma, min–max) sonuç aralıkla birlikte gösterilir. Her tahmin bir güven düzeyi taşır. |
| **Brüt değer ≠ kâr** | Ekonomik değer, miktar × birim fiyat olarak hesaplanan **brüt materyal değeridir**. Toplama, taşıma, işleme ve enerji maliyetleri ayrıca girilip düşülür. |
| **Eski fiyat uyarısı** | Fiyatlar tarihleriyle saklanır, geçmiş korunur. 120 günden eski fiyatlar için uyarı verilir. Değerli metallerde satış değil **alış** fiyatı kullanılır. |
| **Ajan önerir, insan karar verir** | Ajanlar yalnızca okur ve öneri yazar. Ödeme kural tabanlı çekirdekte hesaplanır; inceleme ve sevkiyat kararını yönetici verir. |
| **Simüle veri işaretlidir** | Makine simülasyonunun kayıtları `is_simulated` alanıyla ayrılır; analiz ve raporlarda çıkarılabilir, içeren raporda kırmızı uyarı yazar. |

## v0.6'da neler değişti?

- **Ödeme kuralları sıkılaştı:** her türe kaynaklı tipik ağırlık, dar kabul aralığı ve ödeme üst sınırı; kamera emin değilse veya ağırlık yüksekse ödeme yok, **operatör incelemesi** var. Önce/sonra karşılaştırması: [docs/MAKINE_DEGERLENDIRME.md](docs/MAKINE_DEGERLENDIRME.md)
- **RAG asistanı:** kabul, ödeme, pil güvenliği ve AEEE Yönetmeliği sorularını `bilgi/` klasöründeki belgelerden **kaynak göstererek** cevaplar.
- **Ajanlar:** doğrulama ajanı kararları açıklar, planlama ajanı sevkiyat sırası önerir, fabrika ajanı fire raporunu özetler. Ölçümler: [docs/RAG_AJAN_DEGERLENDIRME.md](docs/RAG_AJAN_DEGERLENDIRME.md)
- **Sevkiyat ve fabrika süreci (simülasyon):** yönetici onayı, kabul tartımı, işleme adımları, fire ve geri kazanım raporu, kütle dengesi.
- **Kaynaklı geri kazanım oranları:** sabit %50 yerine atığın geçtiği yola göre değişen oranlar (`data/recovery_rates.csv`).
- **API:** anahtar tanımlı değilse yazma uç noktaları kapalıdır.

## Özellikler

- **Ana ekran:** menü kutucukları en üstte (sol menü yok, hızlı ekleme de bir kutucuk); altında özet göstergeler, solda toplama noktalarından **canlı akış** (yeni gelen "YENİ" etiketiyle), sağda materyal grafiği ve "dikkat gerektirenler", en altta asistan
- **Açık / koyu tema:** her kullanıcı Ayarlar'dan seçer, seçimi hesabına kaydedilir
- **Ekle:** üç tür giriş: **cihaz** (telefon, laptop…), **parça** (kablo, devre kartı, batarya…) veya doğrudan **materyal** (örn. 500 g bakır). Marka ve model sorulmaz
- **Akıllı Toplama Noktaları (simülasyon) · Keşan / Edirne:** sayfa **gerçek Keşan haritasıyla** açılır (OpenStreetMap / Esri; sürüklenir, yakınlaştırılır; Klasik, OpenStreetMap, Açık sade, Koyu ve Uydu görünümleri). Şehrin işlek noktalarında **4 makine** vardır: KN-01 Kipa AVM, KN-02 Bendis AVM, KN-03 Topaloğlu Köftecisi, KN-04 Yusuf Çapraz kampüsü. Bir makineye tıklayınca o makinenin canlı görünümü açılır. Konumlar yaklaşıktır ve `data/machines.csv` dosyasından değiştirilebilir. Harita kütüphanesi (Leaflet) projenin içindedir; harita görüntüleri için internet gerekir.
  - Sistem **kendi kendine yaşar**: uygulama açıkken makinelere **durmadan** yeni ve farklı isimli ziyaretçiler gelir (1x hızda 5–20 saniyede bir, rastgele). Sistemin istatistikleri bu "dışarıdan gelen" atıklardan oluşur (elle giriş de yapılabilir).
  - Geçmiş günlerde **her gün farklı sayıda ziyaretçi** gelmiştir (ortalama 20; bir gün 10, başka gün 40 olabilir, hafta sonu daha kalabalık). Ortalama, Yönetim › Toplama noktası bölümünden değiştirilir.
  - İlk açılışta **son 4 haftanın verisi** üretilir; sistem önceden beri çalışıyormuş gibi görünür. Uygulama günlerce kapalı kalırsa aradaki günler de doldurulur.
  - **Çalışan makine şeması** (mavi baskı teknik çizim): son işlenen atık giriş kapağından bölmelere kadar canlandırılır; sensörlerden kontrol kartına (yapay zekâ modeli) akan veri, metal sinyali, kameranın tanıma çerçevesi ve canlı parça listesi gösterilir. Altında **"Atık makinenin içinde ne yaşıyor?"** bölümü vardır.
  - Makine kötüye kullanımı (taş koyma, ağırlık hilesi, yanlış beyan, kısa sürede tekrar atık) yakalamaya çalışır, pili ödemesiz güvenli bölmeye alır, emin olmadığını operatöre bırakır, kabul ettiği atık için tahminin **alt sınırı** üzerinden, işletme kâr payı düşülerek **sanal bakiye (TL)** öder.
  - **Simülasyon hızı** (1x, 5x, 20x), her makinenin kendi **bölme doluluk seviyesi** ve %80 üzerinde sevkiyat önerisi. Yük fabrikada işlenince geri kazanılan tahmini materyaller Materyal hareketlerine "makine" kanalıyla yazılır.
- **Ana ekranda canlı akış:** "Az önce Ayşe K. 0,8 kg kablo bıraktı, 12,40 TL aldı" gibi satırlar
- **Toplama noktası istatistikleri** (tüm makineler veya tek makine): kâr-zarar (bugün / 7 gün / 30 gün), hile ve güvenlik (red nedenleri, önlenen yersiz ödeme), bölmeler, **çevresel etki** (kaçınılan CO₂, kaynak: Nuss & Eckelman 2014), **gelecek hafta tahmini** (hareketli ortalama + haftalık desen) ve gün × saat **yoğunluk haritası**
- **Asistan:** sistem verisini sorgular ("En değerli materyal hangisi?") ve kuralları kaynağıyla açıklar ("Pili çöpe atabilir miyim?"). Anahtar gerektirmez, **kayıt yapmaz**. Belgede olmayan soruda "bulamadım" der
- **Onay merkezi (yönetici):** incelemedeki atıklar ve sevkiyat önerileri, ajanın gerekçesi ve önerisiyle birlikte
- **Sevkiyat ve fabrika:** onaylanan yükün adım adım izlenmesi, fire ve geri kazanım raporu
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

> **Gemini'ye hangi veri gider?** Anahtar tanımlı olsa bile Gemini kapalı gelir; ana ekrandaki **Gemini kullan** düğmesiyle açılır. Açıkken yazdığınız soru, ilgili belge parçaları ve sistemin özet sayıları Google'a gönderilir. Kullanıcı adı, şifre, bakiye ve ziyaretçi adları **gönderilmez**. Cevap yazarken kaynak göstermeyen veya sistemde olmayan sayı yazan Gemini metni kullanılmaz.

## Örnek veri

Gösterim için son aylara yayılmış örnek kayıtlar ve toplama noktası işlemleri üretmek isterseniz:

```bash
python scripts/demo_data.py          # giriş: demo / demo12345
```

## Elle kurulum

Python 3.10 veya üstü gerekir.

```bash
git clone https://github.com/mehmetakiforta5-pixel/e-atik-platformu.git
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

> **Güvenlik:** `EWASTE_API_KEY` tanımlı değilse yazma uç noktaları **kapalıdır** (403). Açmak için bir anahtar belirleyip her yazma isteğinde `X-API-Key` başlığıyla gönderin. Okuma uç noktaları anahtarsızdır; bu yüzden API'yi internete açık bir sunucuda çalıştırmayın.
>
> ```bash
> # Windows (PowerShell):  $env:EWASTE_API_KEY = "uzun-bir-anahtar"
> # macOS / Linux:         export EWASTE_API_KEY="uzun-bir-anahtar"
> ```

**Testler:**

```bash
pytest
```

## Belgelerdeki sayılar nasıl üretildi?

Betikler geçici bir veritabanı kurar; sizin veritabanınıza dokunmaz.

| Komut | Ürettiği belge |
|---|---|
| `python scripts/evaluate_classifier.py` | docs/siniflandirici_degerlendirme.md (çapraz doğrulama) |
| `python scripts/evaluate_testset.py` | docs/SINIFLANDIRICI_ARA_TEST.md |
| `python scripts/evaluate_machine.py` | docs/MAKINE_DEGERLENDIRME.md |
| `python scripts/evaluate_agents.py` | docs/RAG_AJAN_DEGERLENDIRME.md |

## Proje yapısı

```
e-atik-platformu/
├── ewaste/                 # ÇEKİRDEK: tüm iş kuralları (arayüzden ve API'den bağımsız)
│   ├── models.py           # veritabanı tabloları
│   ├── units.py            # birim dönüşümü ve miktar ayrıştırma ("1,5 kg" → 1500 g)
│   ├── seed.py             # data/*.csv dosyalarını veritabanına yükler
│   ├── services/           # kayıt, tahmin, değer, istatistik, rapor, hareketler, kullanıcı
│   └── ai/                 # sınıflandırıcı, RAG (rag.py), ajanlar (agents.py), sayı denetimi (guard.py), Gemini (llm.py)
├── bilgi/                  # RAG belge havuzu (kabul, ödeme, pil, mevzuat, fabrika, gizlilik)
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
- [docs/KONTROL_LISTESI.md](docs/KONTROL_LISTESI.md): değerlendirmede istenenler, nerede yapıldıkları ve nasıl denenecekleri
- [docs/MAKINE_DEGERLENDIRME.md](docs/MAKINE_DEGERLENDIRME.md): ödeme kurallarının düzeltme öncesi ve sonrası
- [docs/RAG_AJAN_DEGERLENDIRME.md](docs/RAG_AJAN_DEGERLENDIRME.md): asistan ve ajan ölçümleri
- [docs/siniflandirici_degerlendirme.md](docs/siniflandirici_degerlendirme.md) ve [docs/SINIFLANDIRICI_ARA_TEST.md](docs/SINIFLANDIRICI_ARA_TEST.md): sınıflandırıcı ölçümleri
- [data/degerlendirme/OKU.md](data/degerlendirme/OKU.md): test verilerini kim hazırladı, eksikler nasıl doldurulur

## Bilinen sınırlılıklar

- Kaynaklı bileşim verisi yalnızca **cep telefonu, telefon devre kartı, bilgisayar anakartı, Li-iyon batarya ve kablo** için var. Diğer kategoriler (şarj cihazı, dizüstü, tablet, küçük ev aleti…) için **"proje varsayımı"** olarak işaretlenmiş yaklaşık değerler kullanılır; bu tahminler her ekranda **"Düşük" güven** ile gösterilir.
- Hesaplar **TL alış fiyatlarını** kullanır: altın, gümüş, platin ve paladyum 24 Aralık 2026; bakır, alüminyum ve demir hurda fiyatları 2 Eylül 2026. Yönetim › Fiyatlar bölümünden güncellenmelidir. Veritabanındaki 2014 tarihli euro fiyatları yalnızca geçmiş kaydıdır, hesaba girmez.
- Geri kazanım oranlarının bir bölümü kaynaklı, bir bölümü proje varsayımıdır; hangisi olduğu Materyal veritabanı sayfasında yazar. Cihaz oranları tek bir tesis ölçümüne (Chancerel vd., 2009) dayanır.
- Genel devre kartı ve kablo için kaynaklı tipik ağırlık bulunamadı; bu türlerde ödeme üst sınırı bilerek düşüktür. Bu yüzden ağır ama gerçek bir uzatma kablosu değersiz bulunup geri verilebilir.
- Kamera emin olmadığında dürüst kullanıcı da operatörü bekler.
- Çevresel etki değerleri birincil üretim emisyonudur ve geri dönüşümün kendi emisyonu düşülmediği için **üst sınırdır**. Tahmin sekmesi basit bir istatistiksel yöntemdir.
- Toplama noktası bir **simülasyondur**: ziyaretçiler ve isimler uydurmadır, sensör değerleri gerçek ölçüm değildir; kabul aralıkları, işlem maliyeti ve kâr payı işletme varsayımlarıdır (Yönetim › Toplama noktası). Toplu test sonuçları kendi ürettiğimiz sentetik senaryolardaki başarıyı gösterir.
- Sınıflandırıcı, ekibin hazırladığı 167 örnekle eğitilmiştir. Ayrı test setini yapay zekâ hazırladı; gerçek kullanıcılardan ad toplanmadı.
- RAG ve ajan ölçümlerindeki soruları yapay zekâ yazdı; bağımsız kullanıcı sorularıyla denenmedi. Gemini modu gerçek anahtarla ölçülmedi, yalnızca sahte cevaplarla test edildi.
- Güven skoru sezgiseldir ve deneysel olarak kalibre edilmelidir (bkz. TÜBİTAK planı).

## Lisans

MIT. Bkz. [LICENSE](LICENSE).
