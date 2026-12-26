# NOVA LIVE cloud starter

## İçerik
- 10 hesaba kadar hesap listesi (SQLite)
- Parola korumalı yönetim paneli ve API
- Telegram test bildirimi ve LIVE olay bildirimi
- Yetkili kaynaktan `live_started` / `live_ended` webhook kabulü
- `/health` sağlık kontrolü

## Kritik sınır
Bu starter TikTok LIVE durumunu kendi başına keşfetmez ve video kaydetmez. Genel kullanıma açık resmi TikTok geliştirici API'si, tüm kullanıcılar için genel LIVE başlangıç webhook'u veya genel yayın kayıt API'si sağlamaz. Gerçek otomatik izleme ancak TikTok şartlarına uygun, yayın sahibinin izin verdiği bir LIVE olay kaynağı mevcutsa bağlanabilir. Kayıt özelliği için de ayrıca açık izin ve uygun kayıt kaynağı gerekir.

## Yerel çalıştırma
Python 3.11+: `pip install -r requirements.txt` ardından gerekli ortam değişkenlerini ayarlayıp `uvicorn app.main:app --reload` çalıştırın.

## Render dağıtımı
1. Dosyaları kendi GitHub deponuza yükleyin.
2. Render'da New > Blueprint ile depoyu bağlayın.
3. `render.yaml` servisi, kalıcı diski ve gizli değişkenleri tanımlar.
4. `TELEGRAM_BOT_TOKEN` ve `TELEGRAM_CHAT_ID` değerlerini Render Environment bölümüne ekleyin.
5. `/health` adresi `{"ok":true,...}` döndürmeli.
6. `starter` ve kalıcı disk ücretlidir; ücretsiz web servisleri uykuya geçebilir, 7/24 garanti etmez. Plan/ücretleri deploy öncesi kontrol edin.

## Telegram
BotFather'dan bot oluşturun, kullanıcı hesabınızdan bota ilk mesajı gönderin, chat ID'yi güvenilir biçimde bulun. Token'ı GitHub'a veya sohbete yazmayın.

## API
Yönetim uçları `Authorization: Bearer ADMIN_PASSWORD` ister:
- `GET /api/accounts`
- `POST /api/accounts` JSON `{"username":"ornek"}`
- `DELETE /api/accounts/ornek`
- `GET /api/events`
- `POST /api/test-notification`

Olay kaynağı `X-Nova-Secret: EVENT_SECRET` başlığıyla `POST /api/events` çağırır:
`{"username":"ornek","event":"live_started","title":"Yayın başlığı"}`

Bu proje video kaydetmez; izinli kayıt için ayrı depolama ve kayıt entegrasyonu gerekir.
