Kartlık Studio — 1–4 renk güncellemesi

Mevcut ThreeDee-Kartlik-Studio deposunu bilgisayarınıza indirin veya klonlayın.
Bu paketin üç dosyasını (apply_fix.py, palette.js, test_palette.js) ayrı bir klasöre çıkarın.
Çalıştırma:
  python apply_fix.py /mevcut/ThreeDee-Kartlik-Studio
Windows örneği:
  py apply_fix.py "C:\Users\Kullanici\ThreeDee-Kartlik-Studio"
Test (Node.js varsa):
  node test_palette.js

app.py ve static/index.html dosyaları değişir; eski dosyalar .palette-backup olarak saklanır.
GitHub'a yalnızca değişen app.py ve static/index.html dosyalarını yükleyin.
Render otomatik dağıtımı etkinse yeni sürüm otomatik dağıtılır.

Renk seçimi düz renk alanlarını dikkate alır; ince kenar ara tonlarını mümkün olduğunca yok sayar.
Çok küçük gerçek detay renkleri otomatik tespitte atlanabilir; Renk ekle ile elle eklenebilir.
Gövde rengi birinci sırada kalır. Bir renk kaldırılınca resim kalan renklere yeniden eşlenir.
Bu güncelleme mevcut 3MF geometrisini ve kart ölçülerini değiştirmez; yalnızca renk bölüşümünü değiştirir.
Sentetik renk tespit testleri çalıştırılmıştır. Mevcut şablonla gerçek 3MF dışa aktarma ve Creality Print baskı önizlemesi henüz doğrulanmamıştır.
