# Paklitaksel–SN-38 için ileriye dönük dış test protokolü

Bu protokol yeni bir tarama incelenmeden önce yazıldı. Önceki GDSC2, CTRPv2 ve
PRISM sonuçları görüldü. Bu dosya bir çalışma siciline yapılmış ön kayıt
yerine geçmez.

## Soru ve birincil ölçüt

Sabit Ridge RNA-seq skoru, SN-38'in daha düşük AUC verdiği hatları
paklitakselin daha düşük AUC verdiği hatlardan ayırabiliyor mu? Birincil
ölçüt, tahmin edilen paklitaksel AUC eksi SN-38 AUC skorunun donör bazında
AUROC değeridir. Sabit ilaç ortalaması 0,50 referansı sağlar. Birincil
hipotez, bağımsız taramadaki AUROC'nin 0,50'den yüksek olmasıdır. MLP,
dengeli doğruluk ve iki sınıfın yakalama oranı ikincil sonuçlardır.
Eşikli sonuçlarda mevcut CTRPv2 düzeltmesi sabit tutulur ve sıfır eşiği
kullanılır. Ham ve kalibre edilmiş eşikli sonuçlar birlikte raporlanır.
Model ve düzeltme dosyaları SHA-256 ile tanımlıdır. Yeni tarama etiketleriyle
ayar, eşik veya model seçimi yapılmaz.

## Kohort

İki bileşiği aynı deney serisinde ölçen, kimliği doğrulanmış, DepMap 24Q2
RNA-seq ile eşleşen ve bilinen donör kimliği olan hatlar değerlendirilir.
Önceki GDSC2 eğitim, CTRPv2 ve PRISM değerlendirme kohortlarındaki donörler
çıkarılır. Her bağımsız donörden, uygunluk ölçütlerini karşılayan hatlar
arasından ModelID alfabetik sırasına göre ilk hat alınır. Bu seçim
ilaç yanıtına ve model skoruna bağlı değildir. Kullanılacak deney serisi
veri sözlüğü ve doz kapsamıyla tanımlanır. 0,002–0,010 µM penceresinin iki
sınırı ölçülen dozlarla çevrelenmeli ve her iki eğride pencere içinde en az
iki ölçülmüş doz bulunmalıdır. Doz penceresi dışına ekstrapolasyon yapılmaz.
Tam AUC eşitlikleri ayrıca raporlanır ve ikili karşılaştırmadan çıkarılır.
Dahil ve hariç tutulan donör sayıları ve gerekçeleri kaydedilir.

## Kesinlik ve raporlama

Her sınıfın yakalama oranı için en kötü durumda %95 Wilson aralığının
yarı genişliğini en çok 10 yüzde puanda tutmak üzere en az 93 bağımsız
donör/sınıf planlanır. Bu AUROC için güç analizi değildir. Sınıf oranı ve
bağımsız donör varsayımlarına göre, iki sınıf hedefinin birlikte sağlanma
olasılığı en az %90 olan uygun donör sayıları CSV dosyasındadır. Ön elemede
elenecek örnekler bu sayılara dahil değildir. Sınıf oranları senaryodur.
AUROC için donör bootstrap aralığı, sınıf yakalama oranları için Wilson
aralıkları, ham sınıf sayıları ve eksikler raporlanır. Hedefin altındaki
tarama keşifsel olarak raporlanır.
