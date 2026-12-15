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

## TL fiyat kaynakları (yaklaşık)

| Kod | Kaynak | Kullanılan değer |
|---|---|---|
| P1 | Uzmanpara / Milliyet | Gram altın ~6.175 TL (kuyumcu satış fiyatı) |
| P2 | Halk TV gümüş sayfası | Gram gümüş ~78,9 TL (14.11.2026) |
| P3 | Döviz.com | Gram paladyum ~2.119 TL, gram platin ~2.768 TL |
| P4 | karekod.org hurda fiyatları | Soyma bakır 586,75 TL/kg, tel alüminyum 140,75 TL/kg, DKP demir 15,75 TL/kg (2 Eylül 2026) |
| VARSAYIM | Proje varsayımı | Karışık plastik 10 TL/kg |

Kuyumcu fiyatı, bir geri dönüşüm tesisinin değerli metal için ödeyeceğinden yüksektir. Bu yüzden toplama noktası ödemeyi **alt sınır × geri kazanım oranı − işlem maliyeti − kâr payı** ile hesaplar.

## Proje varsayımları

Kaynaklı verisi bulunamayan kategoriler (şarj cihazı, dizüstü, masaüstü, tablet, sabit disk, küçük ev aleti, genel devre kartı, diğer) için `VARSAYIM` kaynaklı **yaklaşık** bileşimler eklendi (`data/composition_profiles.csv`, `data_type = varsayim`). Bu değerler bilimsel ölçüm değildir, her zaman **"Düşük" güven** ile gösterilir ve kaynaklı veri bulununca değiştirilmelidir.

## Hangi kategoride veri var?

| Kategori | Bileşim verisi | Ortalama ağırlık |
|---|---|---|
| Cep telefonu | S2 (7 materyal, aralıksız) | 0,12 kg (S4, akıllı telefon) |
| Telefon devre kartı | S1 (12 materyal, aralıklı) | yok, kullanıcı girmeli |
| Bilgisayar anakartı | S2 (7 materyal, aralıksız) | yok |
| Li-iyon batarya | S3 (7 materyal, aralıklı) | yok |
| Kablo | S8 (bakır + plastik, aralıklı) | yok |
| Dizüstü, tablet, sabit disk | proje varsayımı | S4 |
| Şarj cihazı, küçük ev aleti, genel devre kartı, masaüstü, diğer | proje varsayımı | yok |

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

Fiyat ve geri kazanım oranları arayüzden (Yönetim) girilir. Kaynak notu zorunludur.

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

## Toplama noktası simülasyonu varsayımları (v0.4)

Ziyaretçi sayısı, senaryo karışımı (yaklaşık %62 dürüst) ve atık türlerinin sıklığı (`ewaste/services/autosim.py`)
ekibin belirlediği **varsayımlardır**; gerçek bir makineden toplanmış veri değildir.
