# ThreeDee Kartlık Studio

60 × 90 mm kartlık için görselden çok renkli 3MF üreten mobil uyumlu web uygulaması. Şablon: kullanıcının açıldığını doğruladığı `Kurban_Oldugum_Kartlik_Duzeltilmis.3mf`. Orijinal tasarımın lisans ve atıf bilgileri şablonda korunur; ticari kullanımı lisansına göre kontrol edin.

## Render (GitHub üzerinden)
1. ZIP'i açın. İçindeki tüm dosyaları (template.3mf, app.py, static klasörü ve diğerleri) **yeni** bir GitHub deposunun köküne yükleyin.
2. Render'da New → Web Service → bu GitHub deposunu seçin. Runtime Python, Free plan, bölge Frankfurt.
3. Build Command: `pip install -r requirements.txt`
4. Start Command: `uvicorn app:APP --host 0.0.0.0 --port $PORT`
5. Deploy sonrası Render'ın verdiği URL'yi telefonda açın. Ücretsiz hizmet uykuya geçebilir. Alternatif: render.yaml ile Blueprint oluşturun.

## Yerel kullanım
Python 3.11+ ile `pip install -r requirements.txt` ve `uvicorn app:APP --host 0.0.0.0 --port 8000`. Tarayıcıda http://localhost:8000. Aynı Wi-Fi'daki telefondan bilgisayarın IP'si ile de açılabilir.

## Kullanım
Görseli yükle; boyut, konum, döndürme, kenar boşluğu, ayna, 4 filament rengi ve detay seviyesini ayarla. 2D renk haritası dışa aktarımın temelidir. 3D ve iki parça modları temsili görünümdür. 3MF oluştur düğmesi gerçek renk bölgelerini 0,4 mm kalınlığında kapalı mesh'lere dönüştürür. Alt/arka orijinal parçalar, Bambu parça eşleştirmeleri ve baskı profili korunur. Kullanılmayan renklerin mesh bileşeni kaldırılır. Dosya sunucuda kalıcı olarak saklanmaz; ancak dışa aktarma için renk haritası sunucuya gönderilir. Girdi 60 × 90 mm sabit kartlık şablonuna özeldir; diğer 3MF modelleri bu sürümde desteklenmez. Bambu Studio'da açılış ve dilimleme kontrolü yapın. Fotoğraf gibi çok karmaşık girdilerde hızlı detay seçin; 4 renge uygun çizimler daha iyi sonuç verir.
