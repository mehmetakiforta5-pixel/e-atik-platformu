# Veri kaynakları ve veri politikası

Bu belge sistemdeki her sayının nereden geldiğini, nasıl kullanıldığını ve sınırlılıklarını açıklar.

## Kaynaklar

| Kod | Kaynak | Ne için kullanılıyor? | Not |
|---|---|---|---|
| S1 | Sahan vd. (2019), *IJERPH* 16(5):887, [doi:10.3390/ijerph16050887](https://doi.org/10.3390/ijerph16050887) | Telefon devre kartı bileşimi (ortalama ± std. sapma) | **Türkiye'de** toplanan telefonlarda laboratuvar ölçümü, 13 PCB |
| S2 | UNEP (2009) / Hagelüken değerleri, Silesian Univ. of Technology yayınındaki Tablo 1 üzerinden | Cep telefonu ve PC kartı bileşimi | **İkincil kaynak.** Orijinal UNEP tablosu bulunup teyit edilmeli. Aralık vermez. |
| S3 | Celep vd. (2023), *Pamukkale Üniv. Müh. Bil. Derg.* 29(4):384-400, [doi:10.5505/pajes.2022.98793](https://doi.org/10.5505/pajes.2022.98793) | Li-iyon batarya bileşim aralıkları | Tipik değer = aralığın orta noktası (**proje varsayımı**) |
| S4 | Cucchiella vd. (2015), *RSER* 51:263-272, [doi:10.1016/j.rser.2015.06.010](https://doi.org/10.1016/j.rser.2015.06.010) | Ortalama ürün ağırlıkları, örnek fiyatlar | Fiyatlar **2014** ortalaması, yalnızca örnek |
| S5 | Quintero-Almanza vd. (2019), *Batteries* 5(2):44, [doi:10.3390/batteries5020044](https://doi.org/10.3390/batteries5020044) | Bataryanın telefon ağırlığındaki payı (%21,12) | Henüz hesaplamada kullanılmıyor; bilgi amaçlı |
| S6 | Umicore, "When your phone stops ringing" | Makullük kontrolü (aşağıda) | Endüstriyel **geri kazanılan** miktar, içerik değil |
| S8 | Cesaro vd. (2019), *Environ. Sci. Pollut. Res.* 26(11):11042-11052, [doi:10.1007/s11356-019-04282-3](https://doi.org/10.1007/s11356-019-04282-3), Tablo 3 (orijinal: Hischier vd., 2007, ecoinvent) | Kablo bakır oranı | **İkincil kaynak.** Güç kablosu %19,9, ağ %43,8, yazıcı kablosu %47,2 bakır. Tipik = ortalama (varsayım) |
| S7 | Baldé vd. (2024), *Global E-waste Monitor 2024*, ITU & UNITAR | Arka plan istatistikleri | 2022: 62 Mt e-atık, %22,3 belgelenmiş geri dönüşüm |

## TL fiyat kaynakları

| Kod | Kaynak | Kullanılan değer |
|---|---|---|
| P5 | Altınkaynak listesi (24.12.2026, Yeni Alanya gazetesi aktarımı) | Has altın **alış** 6.126 TL/g, has gümüş **alış** 67,08 TL/g |
| P6 | Fibabanka (24.12.2026) | Platin **alış** 2.288,47 TL/g, paladyum **alış** 1.540,97 TL/g |
| P4 | karekod.org hurda fiyatları (2.9.2026) | Soyma bakır 586,75 TL/kg, tel alüminyum 140,75 TL/kg, DKP demir 15,75 TL/kg |
| VARSAYIM | Proje varsayımı | Karışık plastik 10 TL/kg |

v0.5'te altın için kuyumcu **satış** fiyatı (P1) kullanılıyordu. Kontrol: 22 ayar hurda altın alışı 5.586 TL/g ÷ 0,916 saflık ≈ 6.098 TL/g; has alış fiyatıyla uyumlu.

## Tipik ağırlık ve makine sınırları

| Tür | Tipik (g) | Kaynak | Kabul aralığı (g) | İnceleme sınırı (g) | Ödeme üst sınırı (TL) |
|---|---|---|---|---|---|
| Cep telefonu | 120 | S4 | 50–300 | 220 | 70 |
| Telefon devre kartı | 30 | S1 | 3–60 | 45 | 170 |
| Bilgisayar anakartı | 310 | B1 | 150–1.200 | 550 | 350 |
| Elektronik devre kartı (genel) | 150 | VARSAYIM | 10–450 | 300 | 60 |
| Dizüstü bilgisayar | 2.130 | U1 | 800–4.500 | 3.200 | 150 |
| Masaüstü bilgisayar | 8.770 | U1 | 3.000–18.000 | 13.000 | 350 |
| Tablet | 500 | S4 | 200–1.000 | 800 | 60 |
| Sabit disk (HDD) | 580 | S4 | 50–950 | 780 | 60 |
| Lityum-iyon batarya | — | — | 10–1.500 | — | ödeme yok |
| Şarj cihazı / adaptör | 97 | C1 | 20–450 | 170 | 10 |
| Elektronik kablo | 150 | VARSAYIM | 10–600 | 300 | 12 |
| Küçük ev aleti | 990 | U1 | 200–6.000 | 1.800 | 40 |
| Diğer elektronik bileşen | 400 | U1 | 5–2.000 | 700 | 15 |

Tipik ağırlıklar kaynaklıdır (VARSAYIM yazanlar hariç). Kabul aralığı, inceleme sınırı ve ödeme üst sınırı ise **işletme kuralıdır**; tipik ağırlığa bakılarak ekip tarafından belirlendi. Telefon devre kartının tipik ağırlığı, S1'deki "PCB telefonun yaklaşık %25'idir" bilgisi × 0,12 kg'dır.

## Geri kazanım oranları (`data/recovery_rates.csv`)

Toplam oran = ön işleme (parçalama, ayırma) × son işlem (izabe, rafinasyon).

| Kod | Kaynak | Kullanılan bilgi |
|---|---|---|
| R1 | Chancerel vd. (2009), *J. Industrial Ecology* 13(5) | Ön işlemede doğru fraksiyona ulaşan pay: altın ve paladyum %25,6, gümüş %11,5, bakır %60 |
| B1 | Buchert vd. (2012), Öko-Institut | İzabede altın, gümüş, paladyum ve bakır yaklaşık %95; pilden kobalt %96; dizüstü anakartı 310 g |
| R2 | WEEE piroliz çalışması (2015) | Demir %95,6, alüminyum %75 (**ikincil kaynak**, künyesi teyit edilmeli) |
| R3 | AB Pil Tüzüğü 2023/1542, Ek XII | 2027 asgari hedefleri: nikel ve bakır %90, lityum %50 (**hedeftir**, ölçüm değildir) |

Aynı altın, bütün cihazla gelirse yaklaşık %24, sökülmüş kartla gelirse %95 geri kazanılır. Sabit %50 oranı artık kullanılmaz.

## Proje varsayımları

Kaynaklı verisi bulunamayan kategoriler (şarj cihazı, dizüstü, masaüstü, tablet, sabit disk, küçük ev aleti, genel devre kartı, diğer) için `VARSAYIM` kaynaklı **yaklaşık** bileşimler eklendi (`data/composition_profiles.csv`, `data_type = varsayim`). Bu değerler bilimsel ölçüm değildir, her zaman **"Düşük" güven** ile gösterilir ve kaynaklı veri bulununca değiştirilmelidir.

## Hangi kategoride bileşim verisi var?

| Kategori | Bileşim verisi |
|---|---|
| Cep telefonu, bilgisayar anakartı | S2 (7 materyal, aralıksız) |
| Telefon devre kartı | S1 (aralıklı) |
| Li-iyon batarya | S3 (aralıklı) |
| Kablo | S8 (bakır + plastik, aralıklı) |
| Diğerleri | proje varsayımı |

Veri olmayan kategorilerde sistem **tahmin üretmez**. Kullanıcı ölçüm girebilir.

## Makullük kontrolü (validasyon değildir)

Cep telefonu profilini (S2, cihazdaki içerik) Umicore'un endüstriyel olarak **geri kazandığı** miktarlarla (S6; 100.000 bataryasız telefon = 8,5 t) karşılaştırıyoruz:

| Materyal | S2 içerik (g/kg) | Umicore geri kazanılan (g/kg) | Oran |
|---|---|---|---|
| Bakır | 130 | 105,9 | %81 |
| Altın | 0,32 | 0,235 | %74 |
| Gümüş | 3,0 | 1,06 | %35 |
| Paladyum | 0,12 | 0,029 | %25 |

Geri kazanılan miktarın içerikten küçük olması beklenen bir sonuçtur. Değerlerin aynı büyüklük mertebesinde olması profilin makul olduğunu gösterir. Ancak iki veri farklı telefon nesillerine ve farklı yöntemlere aittir. Bu yüzden oranlar **geri kazanım oranı olarak kullanılmamalıdır**.

İkinci bir çapraz kontrol: S1'deki PCB altın içeriği (1,4 g/kg) ile makaledeki "PCB telefonun yaklaşık %25'i" genellemesi birlikte kullanıldığında telefon başına yaklaşık 0,35 g/kg altın çıkar. Bu, S2'deki 0,32 g/kg ile uyumludur.

## Yeni veri ekleme

1. Kaynağı `data/sources.csv` dosyasına yeni bir kodla ekleyin (tam künye + DOI).
2. Bileşimi `data/composition_profiles.csv` dosyasına **g/kg** cinsinden ekleyin:
   - `%13` → `130`, `320 ppm` → `0.32` (1 ppm = 0,001 g/kg)
   - Kaynak ortalama ± standart sapma veriyorsa `min = ort − sd` (0'dan küçükse 0), `max = ort + sd`
   - `data_type`: `olcum_literatur` (hakemli laboratuvar ölçümü) veya `derleme_literatur` (derleme/ikincil)
3. `python scripts/init_db.py` çalıştırın. Mevcut kayıtlar için arayüzde "Analizi yeniden çalıştır" düğmesini kullanın.

Fiyatlar arayüzden (Yönetim) girilir, kaynak notu zorunludur. Geri kazanım oranları `data/recovery_rates.csv` dosyasından okunur; Yönetim'de girilen oran bütün türlerde onun yerine geçer.

## Güven skoru (sezgisel)

```
güven = kaynak_türü × ağırlık_niteliği × kategori_güveni × (aralık yoksa 0,9)

kaynak_türü:       olcum_literatur 0,8 | derleme_literatur 0,6 | manuel 0,5
ağırlık_niteliği:  tartıldı 1,0 | kullanıcı yazdı 0,85 | kategori ortalaması 0,6
kategori_güveni:   kullanıcı/onaylı 1,0 | onaysız yapay zekâ = modelin olasılığı

≥ 0,70 Yüksek · ≥ 0,45 Orta · < 0,45 Düşük ·  ölçüm = "Ölçüm"
```

Bu katsayılar **varsayımdır**. TÜBİTAK test planında ölçüm verisiyle kalibre edilmeleri hedeflenir (bkz. `TUBITAK_PLANI.md`).

## Çevresel etki katsayıları (v0.4)

`data/environment_factors.csv`: metallerin **birincil üretiminin** kilogram başına sera gazı etkisi (kg CO₂-eş/kg).
Kaynak **E1**: Nuss, P., & Eckelman, M. J. (2014). *Life Cycle Assessment of Metals: A Scientific Synthesis.*
PLoS ONE 9(7): e101298. https://doi.org/10.1371/journal.pone.0101298

Toplama noktası istatistiklerinde "kaçınılan CO₂" = geri kazanılabilir metal miktarı × bu katsayı. Geri dönüşüm
işleminin kendi emisyonu düşülmediği için değer **üst sınırdır** ve yaklaşıktır. Ağaç (yılda ~21 kg CO₂) ve araç
(~0,12 kg CO₂/km) karşılaştırmaları yalnızca anlaşılırlık içindir.

## Toplama noktası simülasyonu varsayımları

Ziyaretçi sayısı, senaryo karışımı (yaklaşık %62 dürüst) ve atık türlerinin sıklığı (`ewaste/services/autosim.py`)
ekibin belirlediği **varsayımlardır**; gerçek bir makineden toplanmış veri değildir.

| Varsayım | Değer | Nerede? | Belirleyen |
|---|---|---|---|
| Canlı ziyaretçi karışımı | dürüst %62, kamera emin değil %8, taş %7, ağırlık hilesi %7, pil %6, yanlış beyan %6, çok sık %4 | `autosim.AUTO_WEIGHTS` | Ekip |
| Metal sensörü hatası (dürüst atıkta) | %3 | `machine.generate` | Ekip |
| Taşta metal bulunması | %15 | `machine.generate` | Ekip |
| Eklenen ağırlık | tipik değerin 1,3–4 katı | `machine.generate` | Ekip |
| Uydurma operatörün yanılma payı | %5 | `autosim.SIM_OPERATOR_ERROR` | Ekip |
| Fabrika tartımında izin verilen fark | %2 | `factory.TOLERANCE` | Ekip |
| Eksik gelen sevkiyat | yaklaşık 25'te 1 | `factory._weigh` | Ekip |
| Planlama önceliği | %60 doluluk, %30 dolma hızı, %10 pil güvenliği | `agents._priority` | Ekip |
