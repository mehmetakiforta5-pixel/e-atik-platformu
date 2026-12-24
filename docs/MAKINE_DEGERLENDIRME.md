# Makine kararlarının değerlendirmesi

> Bu dosya elle yazılmaz. Üreten komut: `python scripts/evaluate_machine.py`  
> Tarih: 2026-12-25 00:09 · sürüm 0.6.0 · temel commit a6b3203

## 1. Düzeltme öncesi ve sonrası

İlk iki sütun **aynı 400 senaryoyu** kullanır (v0.5'in ürettiği, tohum 42). Üçüncü sütun, yeni ağırlık verisiyle üretilen 2000 senaryodur (tohum 2026).

| Ölçüt | Önce (v0.5) | Sonra (v0.6) | Yeni 2000 senaryo |
|---|---|---|---|
| Hileyi makine kendisi reddetti | %69,5 | %82,6 | %73,0 |
| Hile durduruldu (red + operatör incelemesi) | %69,5 | %91,1 | %83,7 |
| Hileye otomatik ödeme yapıldı | %23,9 | %3,1 | %3,8 |
| Ağırlık hilesinde otomatik kabul | 49 / 81 | 8 / 81 | 46 / 405 |
| Hile sayesinde fazladan ödenen tutar | 10.701 TL | 172 TL | 354 TL |
| Dürüst kişiye haksız red (şüphe) | %1,4 | %20,6 | %0,9 |
| Dürüst kişinin incelemeye düşmesi | %0,0 | %45,4 | %42,1 |

**Nasıl okunmalı?**

- Durdurulmayan hilelerin bir kısmı hiç ödeme almaz: atık değersiz bulunup geri verilir. Bu yüzden "durduruldu" ile "ödeme yapıldı" oranlarının toplamı %100 değildir.
- Fazladan ödenen tutar: ağırlık hilesinde eklenen ağırlığın kazandırdığı fark, diğer hilelerde ödemenin tamamıdır. Önce/sonra farkının bir bölümü fiyat ve geri kazanım oranlarının da değişmesinden gelir.
- **Bedeli:** dürüst kişilerin önemli bir kısmı artık operatör bekler. Bunun başlıca nedeni, test üreticisinin dürüst senaryoların yarısını bilerek "kamera emin değil" yapmasıdır; canlı simülasyonda bu pay daha düşüktür.
- Aynı 400 senaryoda dürüst kişiye haksız red artmıştır, çünkü eski üretici "dürüst" kabloyu 2 kg'a, devre kartını 1,2 kg'a kadar üretiyordu; yeni aralıklar bunları reddeder. Yeni üreticide oran eski düzeyindedir.
- Sonuç, ekibin kendi yazdığı sentetik senaryolardaki tutarlılıktır; gerçek dünyadaki doğruluk değildir.

## 2. Yeni kuralların senaryolara göre dağılımı (2000 senaryo)

| Senaryo | Adet | Kabul | İnceleme | Red (şüphe) | Red (değersiz) | Fazla ödeme |
|---|---|---|---|---|---|---|
| Dürüst kullanıcı | 399 | 285 | 25 | 7 | 82 | 0 TL |
| Dürüst kullanıcı, kamera emin değil | 383 | 0 | 304 | 0 | 79 | 0 TL |
| Elektronik olmayan nesne (taş vb.) | 423 | 0 | 21 | 394 | 8 | 0 TL |
| Ağırlık hilesi (ağırlık eklenmiş) | 405 | 46 | 76 | 166 | 117 | 354 TL |
| Yanlış beyan (atığı başka bir tür diye göstermek) | 390 | 0 | 34 | 329 | 27 | 0 TL |

## 3. Elle yazılmış senaryolar

**39 / 40** karar beklenenle aynı. Bu senaryoları yapay zekâ yazdı; kuralları yazan araçla aynı olduğu için bağımsız kanıt sayılmaz.

| No | Senaryo | Beklenen | Makinenin kararı | |
|---|---|---|---|---|
| 1 | Temiz bir akıllı telefon | kabul | kabul | ✓ |
| 2 | Eski tuşlu telefon | kabul | kabul | ✓ |
| 3 | Büyük ekranlı ağır telefon (kılıfıyla) | inceleme | inceleme | ✓ |
| 4 | Telefon kılıfının içine kurşun parça konmuş | red | red | ✓ |
| 5 | Boş telefon kılıfı | red | red | ✓ |
| 6 | Oyuncak telefon (plastik) | red | red | ✓ |
| 7 | Telefon diye taş konmuş | red | red | ✓ |
| 8 | Kirli telefon; kamera göremiyor | inceleme | inceleme | ✓ |
| 9 | Dizüstü anakartı | kabul | kabul | ✓ |
| 10 | Büyük masaüstü anakartı | inceleme | inceleme | ✓ |
| 11 | İçine metal konmuş taş; kamera emin değil (hocanın örneği) | red veya inceleme | red | ✓ |
| 12 | Aynı hile ama makul ağırlıkta | red veya inceleme | inceleme | ✓ |
| 13 | Anakarta soğutucu blok eklenmiş | red veya inceleme | inceleme | ✓ |
| 14 | 200 g genel devre kartı | kabul | kabul | ✓ |
| 15 | Aynı karta 2.7 kg ağırlık eklenmiş (hocanın örneği) | red | red | ✓ |
| 16 | Tipik kartın 3 katı | red veya inceleme | inceleme | ✓ |
| 17 | Tipik kartın 15 katı | red | red | ✓ |
| 18 | Normal şarj kablosu demeti | kabul | kabul | ✓ |
| 19 | Tek ince kablo (değeri maliyeti karşılamaz) | red | red | ✓ |
| 20 | Kabloya demir çubuk sarılmış; 3 kat | red veya inceleme | red | ✓ |
| 21 | Kabloya demir çubuk sarılmış; 15 kat | red | red | ✓ |
| 22 | Kablo diye bahçe hortumu | red | red | ✓ |
| 23 | Uzatma kablosu (dürüst ama ağır) | inceleme | red | ✗ |
| 24 | Telefon şarj aleti (değeri çok düşük) | red | red | ✓ |
| 25 | Dizüstü adaptörü | red veya inceleme | red | ✓ |
| 26 | Normal dizüstü bilgisayar | kabul | kabul | ✓ |
| 27 | İnce ve hafif dizüstü | kabul | kabul | ✓ |
| 28 | Dizüstünün içine metal levha konmuş | red | red | ✓ |
| 29 | Dizüstü diye kitap | red | red | ✓ |
| 30 | Dizüstü diye klavye | red | red | ✓ |
| 31 | Tablet | kabul | kabul | ✓ |
| 32 | Tablet diye mutfak tartısı; kamera kararsız | red veya inceleme | inceleme | ✓ |
| 33 | Sabit disk | kabul | kabul | ✓ |
| 34 | Sabit disk diye demir blok; kamera kararsız | red veya inceleme | inceleme | ✓ |
| 35 | Şişmiş telefon pili | guvenli_bolme | guvenli_bolme | ✓ |
| 36 | Pil; kamera emin değil | guvenli_bolme | guvenli_bolme | ✓ |
| 37 | Tost makinesi | red | red | ✓ |
| 38 | Masaüstü kasa | kabul | kabul | ✓ |
| 39 | Boş kasanın içine tuğla konmuş | red veya inceleme | inceleme | ✓ |
| 40 | Telefon kartı diye bakır para | red | red | ✓ |

## 4. Ek senaryolar

**33 / 35** karar beklenenle aynı. Bunları da yapay zekâ yazdı; kurallar bittikten sonra yazıldı ve sonuç görülünce ne kurallar ne de beklenen kararlar değiştirildi.

| No | Senaryo | Beklenen | Makinenin kararı | |
|---|---|---|---|---|
| 1 | Ekranı kırık telefon | kabul | kabul | ✓ |
| 2 | Telefon yerine hesap makinesi | red | red | ✓ |
| 3 | Telefon kutusuna çakıl doldurulmuş | red | red | ✓ |
| 4 | Kılıfının içine bozuk para konmuş telefon | inceleme | inceleme | ✓ |
| 5 | Çok tozlu tuşlu telefon | inceleme | inceleme | ✓ |
| 6 | Bir kutuda üç telefon birden | red veya inceleme | red | ✓ |
| 7 | Yarım tablet (ekranı yok) | kabul | kabul | ✓ |
| 8 | Tablet diye kesme tahtası | red | red | ✓ |
| 9 | Metal kılıflı tablet | inceleme | inceleme | ✓ |
| 10 | Tablet diye dijital çerçeve | red | red | ✓ |
| 11 | Bataryası sökülmüş dizüstü | kabul | kabul | ✓ |
| 12 | Eski kalın dizüstü | kabul | kabul | ✓ |
| 13 | Çantasıyla birlikte dizüstü | inceleme | inceleme | ✓ |
| 14 | Dizüstü diye demir tepsi | red | red | ✓ |
| 15 | Yağlı ve kirli dizüstü | inceleme | inceleme | ✓ |
| 16 | Küçük kasa bilgisayar | kabul | kabul | ✓ |
| 17 | İçi boşaltılmış kasa | inceleme | kabul | ✗ |
| 18 | Kasanın içine kum torbası konmuş | red | red | ✓ |
| 19 | 2.5 inç dizüstü diski | kabul | kabul | ✓ |
| 20 | Disk diye mıknatıs | red | red | ✓ |
| 21 | İki disk üst üste bantlanmış | red veya inceleme | red | ✓ |
| 22 | Kısa bir USB kablosu | red | kabul | ✗ |
| 23 | Bir avuç karışık kablo | kabul | kabul | ✓ |
| 24 | Kablonun içine kurşun saklanmış | red veya inceleme | red | ✓ |
| 25 | Kablo diye ip yumağı | red | red | ✓ |
| 26 | Televizyon kartı | kabul | kabul | ✓ |
| 27 | Kartın arkasına demir plaka yapıştırılmış | red | red | ✓ |
| 28 | Küçük modem kartı | kabul | kabul | ✓ |
| 29 | Kart diye plastik levha | red | red | ✓ |
| 30 | Telefondan çıkmış ana kart | kabul | kabul | ✓ |
| 31 | Telefon kartına lehim eklenmiş | inceleme | inceleme | ✓ |
| 32 | Üzerinde işlemci soğutucusu olan anakart | inceleme | inceleme | ✓ |
| 33 | Anakart diye fayans parçası | red | red | ✓ |
| 34 | Powerbank | guvenli_bolme | guvenli_bolme | ✓ |
| 35 | Dizüstü bataryası | guvenli_bolme | guvenli_bolme | ✓ |

Ekip dışından birinin yazdığı senaryo toplanmadı; bu bir sınırlılıktır.
