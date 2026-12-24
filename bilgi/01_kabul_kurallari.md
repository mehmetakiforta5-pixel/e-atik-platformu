# Kabul kuralları
kaynak: Platformun kendi kuralları (ewaste/services/machine.py)

## Hangi atıklar kabul edilir
anahtar: hangi cihazları alıyorsunuz ne atabilirim kabul edilen atıklar listesi
Makine telefon, tablet, dizüstü ve masaüstü bilgisayar, devre kartı, anakart, sabit disk, kablo, şarj cihazı ve küçük ev aleti gibi elektronik atıkları kabul eder. Li-iyon piller de alınır ama ayrı bir güvenli bölmeye gider. Elektronik olmayan nesneler geri verilir.

## Kamera kontrolü
anahtar: kamera emin olamazsa göremezse tanımazsa yanlış beyan
Kamera, atığın beyan edilen türle uyuşup uyuşmadığına bakar. Kameranın güveni %{{kamera_esigi|yuzde}} ve üstündeyse ve başka bir şey gördüyse atık reddedilir. Güven bu eşiğin altındaysa beyan tek başına yeterli sayılmaz: atık incelemeye alınır ve operatör karar verene kadar ödeme yapılmaz.

## Metal sensörü kontrolü
anahtar: metal yoksa plastik oyuncak
Elektronik atıklarda metal bulunması beklenir. Metal sensörü hiç metal algılamazsa atık reddedilir ve geri verilir.

## Ağırlık kontrolü
anahtar: ağır gelirse hafif gelirse gram aralığı en fazla kaç gram
Her atık türünün kabul edilen en düşük ve en yüksek ağırlığı vardır. Ağırlık bu aralığın dışındaysa atık reddedilir. Aralığın içinde ama türün inceleme sınırının üstündeyse atık operatör incelemesine gider. Örneğin cep telefonunda 300 gramın üstü reddedilir, 220 ile 300 gram arası incelenir.

## Sık atık ve saatlik sınır
anahtar: bir saatte kaç tane atabilirim art arda tekrar atmak limit
Aynı kişi {{bekleme_dk}} dakika dolmadan tekrar atık atarsa atık reddedilir. Bir kişi bir saatte en fazla {{saatlik_limit}} atık atabilir. Bu sınırlar makinenin kötüye kullanılmasını önler.

## Dolu bölme
anahtar: makine doldu dolunca ne olur
Makinenin bölmesi dolduysa yeni atık kabul edilmez ve geri verilir. Doluluk %80'i geçince sevkiyat önerilir; yönetici onaylayınca bölme boşalır ve makine yeniden atık alır.

## Operatör incelemesi
anahtar: inceleme ne demek bekliyor operatör kim onaylar beklemede
Kamera emin değilse, ağırlık inceleme sınırının üstündeyse veya kişinin günlük ödeme sınırı aşılıyorsa atık "incelemede" durumuna alınır. Bu sırada ödeme yapılmaz. Kararı yalnızca yönetici rolündeki operatör verir: onaylarsa hesaplanan tutar ödenir, reddederse atık iade edilir. Doğrulama ajanı operatöre öneri sunar ama karar veremez.
