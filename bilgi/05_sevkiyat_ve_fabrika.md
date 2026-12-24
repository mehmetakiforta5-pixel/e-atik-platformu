# Sevkiyat ve fabrika süreci
kaynak: Platformun kendi kuralları (ewaste/services/factory.py) ve data/recovery_rates.csv

## Sevkiyata kim karar verir
anahtar: boşaltma kararı yapay zekâ mı insan mı onay
Planlama ajanı doluluk ve dolma hızına bakarak hangi bölmenin önce boşaltılacağını önerir. Öneri tek başına hiçbir şeyi başlatmaz. Sevkiyatı yalnızca yönetici onaylar ya da reddeder.

## Fabrika kabulünde tartım farkı
anahtar: kantar eksik çıkarsa kayıp yük
Yük fabrikada yeniden tartılır. Fark %2'yi aşarsa işleme başlamaz. Yönetici farkı kabul eder ya da yeniden tartım ister.

## İşleme adımları
anahtar: fabrikada neler yapılıyor aşamalar
Yük sırasıyla kabul tartımından, söküm ve arındırmadan, parçalamadan, manyetik ayırmadan (demir), girdap akımından (alüminyum) ve izabe ile rafinasyondan geçer. Devre kartları ve kablolar parçalanmadan son adıma gönderilir.

## Fire nedir ve nerede olur
anahtar: altın nerede kaybolur kayıp zayiat
Fire, atıkta bulunup geri kazanılamayan malzemedir. En büyük kayıp parçalama ve ayırmada olur: ölçüm yapılan bir tesiste altının yalnızca %25,6'sı, gümüşün %11,5'i, bakırın %60'ı doğru fraksiyona ulaşmıştır (Chancerel vd., 2009).

## Devre kartı neden ayrı işlenir
anahtar: devre kartını parçalamadan göndermek anakart sökmek
Kart parçalanırsa altının büyük bölümü toza ve yanlış fraksiyonlara karışır. Kart sökülüp doğrudan izabeye giderse altın, gümüş, paladyum ve bakırın yaklaşık %95'i geri kazanılabilir (Buchert vd., 2012).
