# Ödeme kuralları
kaynak: Platformun kendi kuralları (ewaste/services/machine.py, ayarlar)

## Ödeme nasıl hesaplanır
anahtar: tutar neye göre belirleniyor ne kadar para verir formül ödenen para hesaplama
Önce atıktaki metallerin değeri, bileşimin alt sınırı ve alış fiyatlarıyla bulunur. Bu değer geri kazanım oranıyla çarpılır ve kilogram başına {{islem_maliyeti_kg_tl}} TL işleme maliyeti düşülür. İşletmenin kâr payı %{{kar_payi|yuzde}} olduğundan net değerin bu kadarı işletmede kalır, gerisi kullanıcıya ödenir. Ödeme gerçek para değil, sanal bakiyedir.

## Ödeme üst sınırı
anahtar: en fazla ne kadar ödenir anakart telefon tavan limit
Her atık türünün tek teslimde ödenebilecek en yüksek tutarı vardır. Örneğin genel devre kartında 60 TL, kabloda 12 TL, bilgisayar anakartında 350 TL'dir. Tipik ağırlığı kaynaklı olmayan türlerde (kablo ve genel devre kartı) sınır bilerek düşük tutulmuştur.

## Ağırlık eklemek kazandırır mı
anahtar: taş koymak ağırlaştırmak daha çok para almak hile
Hayır. Ödeme en fazla tipik ağırlığın {{odeme_agirlik_payi}} katı üzerinden hesaplanır. Atık bundan ağırsa fazlası ödemeye yansımaz, üstelik işleme maliyeti gerçek ağırlıktan düşüldüğü için ödeme azalabilir.

## Günlük ödeme sınırı
anahtar: bir günde en fazla ne kadar kazanabilirim
Bir kişinin son 24 saatteki ödemesi {{gunluk_odeme_siniri_tl}} TL'yi aşacaksa yeni atık otomatik ödenmez, operatör incelemesine alınır.

## Değersiz sayılan atık
anahtar: neden değersiz para vermedi geri verdi tost makinesi ütü
Ödenebilecek tutar {{min_odeme_tl}} TL'nin altında kalıyorsa atığın değeri işleme maliyetini karşılamıyor demektir ve atık geri verilir. Bu bir hile şüphesi değildir. Küçük ev aletlerinde sık görülür, çünkü içlerinde değerli metal azdır.

## Fiyatların kaynağı
anahtar: altın gümüş bakır hangi fiyat kullanılıyor kuyumcu borsa
Altın ve gümüşte kuyumcunun satış fiyatı değil alış fiyatı, platin ve paladyumda banka alış fiyatı kullanılır. Bakır, alüminyum ve demirde hurda alış fiyatı kullanılır. Fiyatlar tarihiyle saklanır; 120 günden eski fiyat için uyarı verilir.
