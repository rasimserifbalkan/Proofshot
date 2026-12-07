# Yenilikler

## 1.0.1

- Lisans penceresi açıkken arka planda biten bir lisans denemesinden sonra "çalışıyor" iletisi ekranda kalmıyor.
- Hakkında penceresindeki gizlilik ve lisanslar bağlantıları sayfayı doğrudan açıyor.
- Program paketi küçüldü: kullanılmayan Qt ve Windows bileşenleri çıkarıldı.
- Üçüncü taraf lisanslar dosyası tamamlandı: Python'un OpenSSL'i, Qt ve Qt Multimedia (FFmpeg) bildirimleri.

## 1.0.0 — ilk yayın

- Yakalama: tam sayfa görüntü (çok uzun sayfa birkaç dosyada), ağ kaydı ve her dosyanın SHA-256 özeti tek bir vaka
  klasöründe; sayfa ayrı bir tarayıcı profilinde açılır, kendi tarayıcınıza dokunulmaz.
- Doğrulama: her dosyayı ve zaman damgalarını yeniden denetler; tek bayt değişse görünür.
- Pro: iki bağımsız kuruluştan RFC 3161 zaman damgası, rapor PDF'i, HTML ve WARC arşivi, video kaydı, kaydırarak
  yakalama, toplu yakalama. Soldaki **Pro** sayfası karşılaştırmayı ve fiyatı gösterir.
- Türkçe ve İngilizce arayüz, açık/koyu tema, tam klavye kullanımı, yerleşik yardım (F1).
