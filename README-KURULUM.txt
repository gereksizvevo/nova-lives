NOVA LIVE - GÜNCELLEME

1) ZIP içindeki dosyaları GitHub deposunun kök dizinine yükleyin; app/index.html dosyası app klasörünün içinde kalmalı.
2) Render -> nova-live -> Manual Deploy -> Deploy latest commit.
3) Environment alanında TELEGRAM_BOT_TOKEN ve TELEGRAM_CHAT_ID değerlerinin mevcut olduğunu kontrol edin.
4) DB_PATH, ADMIN_PASSWORD, EVENT_SECRET değişkenlerini silmeyin.
5) Paneli açıp kullanıcı adlarını ekleyin.

DİKKAT:
- Bu sürüm Streamlink ile TikTok LIVE sayfasını yaklaşık 90 saniyede bir kontrol etmeyi dener.
- Streamlink/TikTok uyumluluğu değişebilir; önce tek bir izinli hesapla test edin.
- Render ücretsiz servis uykuya geçebilir. /tmp altındaki videolar kalıcı değildir. 7 gün saklama ve 7/24 izleme için kalıcı disk ve sürekli çalışan ücretli servis gerekir.
- İlk kurulumdan sonra Render Logs bölümünde 'NOVA LIVE watcher started' satırını arayın.
- Başarılı bir yayın algılanınca Telegram bildirimi; kayıt tamamlanınca MP4 dosyası panelde görünür.
- TikTok erişimi engellenirse loglarda hata görülür; bu durumda kullanıcı adı tek başına kayıt garantisi sağlamaz.
