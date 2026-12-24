<!-- docs/FINAL_RAPORU.docx dosyasından üretilmiştir; ikisi aynı metindir. -->

# Yapay Zekâ Destekli E-Atık Yönetim ve Geri Kazanım Analiz Platformu

Final raporu · BST207-209 · Bilişim Sistemleri ve Teknolojileri, 2. sınıf

**Hazırlayanlar:** Mehmet Akif Orta (2526006011), Ahmet Metehan Emir (2526006022)

**Sürüm:** v0.6 · **Tarih:** 25 Aralık 2026 · **Depo:** github.com/mehmetakiforta5-pixel/e-atik-platformu

## Özet

Bu proje, elektronik atıkların kabulünden geri kazanım raporuna kadar olan yolu dijital olarak modelleyen bir Python platformudur. Sistem atığın materyal içeriğini kaynaklı literatür verisiyle tahmin eder, simüle bir toplama makinesinde hile kontrolü ve ödeme kararı verir, dolan bölmeler için sevkiyat önerir ve fabrikadaki geri kazanım ile fireyi hesaplar.

Değerlendirmeden sonra üç ana iş yapıldı. Ödeme kuralları sıkılaştırıldı: aynı 400 senaryoda hile sayesinde fazladan ödenen tutar 10.701 TL’den 172 TL’ye indi. Dersin konusu olan RAG ve ajan katmanı eklendi. Simüle veri işaretlenip analiz ve raporlardan ayrılabilir hâle getirildi.

Makine, ziyaretçiler, sensörler ve fabrika simülasyondur. Rapordaki makine sonuçları gerçek dünyadaki başarıyı göstermez.

## 1. Amaç ve araştırma sorusu

Bir e-atığın içindeki metal miktarı laboratuvar analizi yapılmadan kesin bilinemez, literatürdeki veriler de dağınıktır. Araştırma sorumuz şudur: Kaynaklı literatür verisi, ürün ağırlığı ve atığın türü birleştirilerek materyal içeriği ve değer, belirsizliği açıkça göstererek ne kadar doğru tahmin edilebilir?

Sistem dört ilkeye dayanır: tahmin ile ölçüm karışmaz, her sayının kaynağı gösterilir, belirsizlik saklanmaz, ajan önerir ama kararı insan verir.

## 2. Kapsam değişikliği ve gerekçesi

Öneri raporunun başlığı “Agentic AI, RAG ve LLM Destekli Yaklaşım” idi ve akıllı geri dönüşümü genel olarak ele alıyordu. Uygulamada kapsam elektronik atığa daraltıldı ve proje adı buna göre değişti. Değişikliklerin gerekçeleri aşağıdadır.

| **Öneride**                           | **Durum**      | **Açıklama**                                                                                                                                                                  |
|---------------------------------------|----------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Tüm geri dönüşüm                      | Daraltıldı     | E-atıkta materyal başına değer yüksek ve kaynaklı bileşim verisi var. Plastik ve cam gibi akışlar ayrı veri isterdi.                                                          |
| Görüntüden atık tanıma (OpenCV, YOLO) | Kapsam dışı    | Etiketli e-atık fotoğrafı veri setimiz yok. Az veriyle eğitilen bir modelin sonucu yanıltıcı olurdu. Kamera simüle edilir; tanıma metin adından yapılır. İleride eklenebilir. |
| RAG ile tarife ve kurallar            | Yapıldı (v0.6) | 33 parçalık belge havuzu, kaynaklı cevap.                                                                                                                                     |
| Beş ajan                              | Yapıldı (v0.6) | Tanıma, doğrulama, planlama, fabrika ve politika görevleri. Hepsi salt okunur.                                                                                                |
| LLM ile açıklama                      | İsteğe bağlı   | Varsayılan metin kurallardan üretilir. Gemini açılırsa cevabı sayı ve kaynak denetiminden geçer.                                                                              |
| Sevkiyat ve yönetici onayı            | Yapıldı (v0.6) | Ajan önerir, yönetici onaylar.                                                                                                                                                |
| Fabrika kabulü, işleme, fire          | Yapıldı (v0.6) | Simülasyon; kütle dengesi testle denetlenir.                                                                                                                                  |

Öneride olmayan ama eklenenler: kaynaklı bileşim tahmini, ekonomik değer hesabı, çevresel etki, eğilim tahmini, Excel ve PDF raporu, REST API.

## 3. Mimari

Bütün iş kuralları ewaste/ paketindedir. Web arayüzü (Streamlit) ve REST API (FastAPI) yalnızca bu paketi çağırır. Veriler SQLite’ta tutulur, SQLAlchemy sayesinde PostgreSQL’e geçilebilir. Ayrıntılı şema docs/MIMARI.md dosyasındadır.

### 3.1 Makinenin karar kuralları

![Toplama makinesinin çalışma şeması](gorseller/makine_semasi.png)

*Şekil 1. Simüle toplama makinesi. Kamera %47 emin olduğu için atık ödeme almadan operatörü bekliyor.*

- **Red:** kamera elektronik olmayan veya beyandan farklı bir şey gördü, metal yok, ağırlık kabul aralığının dışında, çok sık atık.

- **İnceleme:** kamera emin değil, ağırlık inceleme sınırının üstünde veya kişinin günlük ödeme sınırı aşılıyor. Ödeme yapılmaz, operatör karar verir.

- **Güvenli bölme:** Li-iyon pil ödemesiz ve ayrı toplanır.

- **Kabul:** ödeme, bileşimin alt sınırı ve alış fiyatıyla hesaplanır; en fazla tipik ağırlığın 1,25 katı sayılır ve türün üst sınırı uygulanır.

### 3.2 RAG asistanı

bilgi/ klasöründeki altı belge (kabul, ödeme, pil güvenliği, AEEE Yönetmeliği özeti, fabrika, gizlilik) başlıklarına göre 33 parçaya bölünür. Soruya en yakın parça TF-IDF benzerliği ve kelime kapsama puanıyla bulunur ve kaynağıyla gösterilir. Belgelerdeki sınırlar ayarlardan okunur, bu yüzden yönetici ayarı değiştirince cevap da değişir. Puan düşükse asistan “bulamadım” der.

### 3.3 Ajanlar ve insan onayı

![Onay merkezi](gorseller/onay_merkezi.png)

*Şekil 2. Planlama ajanının önerisi ve yöneticinin onay düğmeleri.*

Ajanların kullanabildiği beş araç yalnızca okur. Ödeme, kabul ve onay fonksiyonları araç listesinde yoktur, bu yüzden LLM de bunları çağıramaz. Her çalışma, okuduğu araçlarla birlikte günlüğe yazılır.

### 3.4 Sevkiyat ve fabrika

Onaylanan yük fabrikada yeniden tartılır. Fark %2’yi aşarsa işlem durur. Ardından söküm, parçalama, manyetik ayırma, girdap akımı ve izabe adımları hesaplanır. Oranlar yola göre değişir: altının bütün cihazdan yaklaşık %24’ü, sökülmüş karttan %95’i geri kazanılır.

![Fabrika geri kazanım raporu](gorseller/fabrika_raporu.png)

*Şekil 3. Bir sevkiyatın kütle dengesi ve adım adım firesi (tahmin).*

## 4. Veri

| **Veri**           | **Kaynak**                                                                                                                              |
|--------------------|-----------------------------------------------------------------------------------------------------------------------------------------|
| Bileşim (g/kg)     | Sahan vd. 2019; UNEP/Hagelüken derlemesi; Celep vd. 2023; Cesaro vd. 2019. Kalan türler proje varsayımıdır ve “Düşük güven” gösterilir. |
| Tipik ağırlık      | Forti vd. 2018 (UNU); Cucchiella vd. 2015; Buchert vd. 2012; AB Komisyonu SWD(2021) 245. Kablo ve genel devre kartı varsayımdır.        |
| Geri kazanım oranı | Chancerel vd. 2009; Buchert vd. 2012; AB Pil Tüzüğü 2023/1542 hedefleri; bir bölümü varsayımdır.                                        |
| Fiyat              | Altın, gümüş, platin, paladyum alış fiyatları (24.12.2026); bakır, alüminyum, demir hurda alış fiyatları (2.9.2026).                    |
| Mevzuat            | AEEE Yönetmeliği, Resmî Gazete 26.12.2022, sayı 32055.                                                                                  |

Senaryo oranlarını, sensör hatalarını ve operatörün yanılma payını ekip belirledi. Bunlar varsayımdır ve docs/VERI_KAYNAKLARI.md dosyasında listelenir. Bütün makine kayıtları veritabanında simüle olarak işaretlidir. Raporlar varsayılan olarak yalnızca elle girilen kayıtları içerir, simüle veri eklenirse dosyaya kırmızı uyarı yazılır.

## 5. Sonuçlar

### 5.1 Ödeme kuralları: önce ve sonra

| **Ölçüt**                         | **v0.5 (aynı 400)** | **v0.6 (aynı 400)** | **v0.6 (yeni 2000)** |
|-----------------------------------|---------------------|---------------------|----------------------|
| Hile durduruldu (red + inceleme)  | %69,5               | %91,1               | %83,7                |
| Hileye otomatik ödeme yapıldı     | %23,9               | %3,1                | %3,8                 |
| Ağırlık hilesinde otomatik kabul  | 49 / 81             | 8 / 81              | 46 / 405             |
| Hileyle fazladan ödenen tutar     | 10.701 TL           | 172 TL              | 354 TL               |
| Dürüst kişiye haksız red          | %1,4                | %20,6               | %0,9                 |
| Dürüst kişinin incelemeye düşmesi | %0                  | %45,4               | %42,1                |

*Komut: python scripts/evaluate_machine.py*

Değerlendirmede verilen iki örnek artık ödeme almaz: 2.900 g’lık devre kartı (önce 908,42 TL) ve 1,5 kg’lık taş (önce 804,12 TL) reddedilir. Bunun bir bedeli var. Kamera emin olmadığında dürüst kişi de operatörü bekler. Testteki yüksek oranın başlıca nedeni, dürüst senaryoların yarısının bilerek “kamera emin değil” üretilmesidir. Aynı 400 senaryoda haksız redin artması ise eski üreticinin 2 kg’a varan “dürüst” kablolar üretmesinden gelir.

Elle yazılmış 40 senaryonun 39’unda karar beklenenle aynıdır. Uymayan örnek, ağır ama gerçek bir uzatma kablosudur: ödeme düşük ağırlık üzerinden sayıldığı için değersiz bulunmuştur. Kurallar bittikten sonra yazılan 35 ek senaryonun 33’ünde de karar beklenenle aynıdır. Uymayan ikisi, içi boşaltılmış bir kasanın ve çok kısa bir kablonun kabul edilmesidir; makine kasanın içinin boş olduğunu anlayamaz. Senaryoların tamamını yapay zekâ yazdı, bağımsız kanıt sayılmaz.

### 5.2 RAG asistanı

| **Ölçüt**                         | **Son test (20 + 8 soru)** | **Geliştirme (40 + 16 soru)** |
|-----------------------------------|----------------------------|-------------------------------|
| Doğru parça ilk sırada            | 13 / 20                    | 36 / 40                       |
| Doğru parça ilk üçte              | 18 / 20                    | 40 / 40                       |
| Cevapta beklenen bilgi var        | 15 / 20                    | 38 / 40                       |
| Konu dışı soruda belge göstermedi | 6 / 8                      | 15 / 16                       |

*Komut: python scripts/evaluate_agents.py*

Son test soruları arama ayarları dondurulduktan sonra yazıldı, bu yüzden esas alınacak sütun odur. İki sütun arasındaki fark, sistemin görülmemiş ifadelerde zorlandığını gösterir. Son testin ilk çalıştırmasında bilgi 12 cevapta vardı. Ardından yalnızca yakın puanlı ikinci bölümün de gösterilmesi eklendi.

### 5.3 Karar açıklamaları

Doğrulama ajanının 20 açıklamasındaki 37 sayının tamamı sistem verisiyle uyuştu ve ajan hiçbir kararı değiştirmedi. Açıklamalar şablondan üretildiği için bu beklenen bir sonuçtur. Ölçüm asıl Gemini modunda anlamlıdır, ancak **Gemini modu gerçek bir anahtarla henüz ölçülmedi**; yalnızca sahte cevaplarla test edildi.

### 5.4 Sınıflandırıcı

| **Ölçüm**                                             | **Ad sayısı** | **Doğruluk** | **Makro F1** |
|-------------------------------------------------------|---------------|--------------|--------------|
| 5 katlı çapraz doğrulama                              | 167           | 0,760        | 0,765        |
| Ayrı ve tekrarsız test seti (adları yapay zekâ yazdı) | 125           | 0,840        | 0,842        |

*Komutlar: evaluate_classifier.py ve evaluate_testset.py. En sık sınıfı tahmin eden basit modelin doğruluğu 0,180.*

Eğitim verisine çok benzeyen 7 ad ayıklandı. Hedefimiz olan 0,80 makro F1 bu sette aşıldı, ama adlar gerçek kullanıcılardan toplanmadı. Bu yüzden H1 hipotezi kesin doğrulanmış sayılmaz.

### 5.5 Yazılım testleri

Depoda 145 otomatik test var ve hepsi geçiyor (komut: pytest). Testler hile senaryolarını, yetkileri, kütle dengesini, ajan sınırlarını, simüle veri ayrımını ve API güvenliğini kapsar.

## 6. Sınırlılıklar

- Makine, kamera, terazi, ziyaretçiler ve fabrika simülasyondur. Kurallar, aynı ekibin yazdığı senaryolarla sınandı.

- Az miktarda eklenen ağırlık hâlâ fark edilmeyebilir. Ödeme sınırı zararı küçültür ama hileyi yakalamaz.

- Geri kazanım oranları az sayıda çalışmaya dayanır ve tesise göre değişir. Bir bölümü varsayımdır.

- H2, H3 ve H4 hipotezleri henüz sınanmadı; bunlar için gerçek kullanıcı onayları ve bağımsız ölçüm verisi gerekir.

- Test senaryolarını ve test setindeki cihaz adlarını yapay zekâ hazırladı. Ekip dışından kişilerden veri toplanmadı.

- Yönetmelik özeti ekibin özetidir, hukuki metin yerine geçmez.

## 7. Ekibin katkısı ve görev dağılımı

Projenin ne yapacağına, nasıl görüneceğine ve neyin dışarıda kalacağına ekip karar verdi. Başlıca kararlarımız:

- **Yön değişikliği:** İlk fikrimiz atıkları ayıran fiziksel bir makineydi. Bundan vazgeçip tamamen dijital bir platforma geçtik.

- **Toplama makinesi fikri:** Depozito makinelerinden yola çıkarak atığı tartan, değerini tahmin eden, değersiz veya hileli atığı geri veren ve işletmeye de kâr bırakan bir makine tasarladık.

- **Keşan senaryosu:** Dört makinenin yerini Keşan’ın işlek noktalarından seçtik: Kipa AVM, Bendis AVM, Topaloğlu Köftecisi çevresi ve Yusuf Çapraz kampüsü. Sayfanın haritayla açılmasını istedik.

- **Simülasyonun işleyişi:** Ziyaretçilerin kendiliğinden ve sürekli gelmesini, günlük sayının değişmesini ve sistemin geçmiş veriyle açılmasını biz belirledik.

- **Arayüz:** İki farklı tasarımı birleştirdik: kutucuklu ana ekran ile veri odaklı grafikler. Sol menüyü kaldırdık, açık ve koyu tema seçimini kullanıcıya bıraktık.

- **Makine şeması:** Seçenekler arasından teknik çizim görünümlü, çalışan şemayı seçtik. Atığın makine içindeki yolculuğunun adım adım anlatılmasını istedik.

- **Veri girişi:** Marka ve model sorularını gereksiz bulup kaldırdık. Cihazın yanında parça ve doğrudan materyal girişini ekledik.

- **Değerlendirme sonrası:** Fabrika sürecinin eklenmesine ve görüntüden tanımanın sonraya bırakılmasına karar verdik.

Bu kararların yanında ekip olarak şu işleri yürüttük:

- Projenin gereksinimlerini belirledik ve her sürümde hangi özelliklerin ekleneceğini seçtik.

- Tasarım seçeneklerini karşılaştırdık, ara sürümleri inceleyip değiştirilecek yerleri belirledik.

- Projeyi GitHub’a yükledik, hocamızla iletişimi yürüttük ve geri bildirime göre yapılacakları kararlaştırdık.

**Görev dağılımı:** Mehmet Akif Orta ve Ahmet Metehan Emir bu işleri ekip olarak birlikte yürüttü.

## 8. Yapay zekâ kullanımı

Kodlama, test, kaynak tarama ve belgelerin taslağında yapay zekâ aracı olarak Anthropic’in Claude’u kullanıldı. Kodun ve bu rapor taslağının büyük bölümü Claude ile üretildi. RAG soruları, test setindeki cihaz adları ve 75 makine senaryosu da Claude tarafından hazırlandı. Fikir, kapsam, özellik ve tasarım kararları 7. bölümde anlatıldığı gibi ekibe aittir.

Uygulamanın içinde ayrıca isteğe bağlı bir Gemini bağlantısı vardır; kapalı gelir.

## 9. Sonuç ve gelecek

Proje, kaynaklı veri çekirdeğini bozmadan RAG, ajan ve insan onayı katmanlarıyla genişletildi. En önemli sonuç, ödeme kararının kurallarda, önerinin ajanda, son sözün insanda kalmasıdır. Sıradaki adımlar gerçek kullanıcılardan cihaz adı ve bağımsız senaryo toplanması, tahminlerin bağımsız ölçüm verisiyle karşılaştırılması ve etiketli fotoğraf bulunursa görüntüden tanımanın eklenmesidir.

## Kaynaklar

- Buchert, M., Manhart, A., Bleher, D., & Pingel, D. (2012). Recycling critical raw materials from waste electronic equipment. Öko-Institut.

- Celep, O., Yazici, E. Y., Deveci, H., & Dorfling, C. (2023). Lityum-iyon pillerden lityum, kobalt ve diğer metallerin kazanımı. PAJES, 29(4), 384-400.

- Cesaro, A. vd. (2019). A relative risk assessment of the open burning of WEEE. ESPR, 26(11), 11042-11052.

- Chancerel, P., Meskers, C. E. M., Hagelüken, C., & Rotter, V. S. (2009). Assessment of precious metal flows during preprocessing of WEEE. Journal of Industrial Ecology, 13(5), 791-810.

- Cucchiella, F. vd. (2015). Recycling of WEEEs: An economic assessment. RSER, 51, 263-272.

- European Commission (2021). Impact Assessment Report, SWD(2021) 245 final.

- Forti, V., Baldé, C. P., & Kuehr, R. (2018). E-waste Statistics: Guidelines, 2. baskı. United Nations University.

- Nuss, P., & Eckelman, M. J. (2014). Life Cycle Assessment of Metals. PLoS ONE, 9(7), e101298.

- Regulation (EU) 2023/1542 concerning batteries and waste batteries, Annex XII.

- Sahan, M. vd. (2019). Determination of Metal Content of Waste Mobile Phones. IJERPH, 16(5), 887.

- Atık Elektrikli ve Elektronik Eşyaların Yönetimi Hakkında Yönetmelik. Resmî Gazete, 26.12.2022, 32055.

- U.S. EPA. Used Lithium-Ion Batteries. epa.gov/recycle/used-lithium-ion-batteries

Tam künyeler, bağlantılar ve notlar data/sources.csv dosyasındadır.
