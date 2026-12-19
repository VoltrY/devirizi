# Açık konular

| Konu | Durum | Ne gerekir |
|---|---|---|
| K-07 gönüllü kullanılabilirlik testi | Yapılmadı. Sonuç yazılmadı. | 5 gönüllüyle DEMO.md'deki görevler; kolaylık puanı ve görev tamamlama oranı ölçülmeli. |
| K-06 günlük yedek | Betik ve geri yükleme provası var, zamanlama yok. | Sunucuda `scripts/backup.sh` için günlük cron ve yedeklerin başka bir diske kopyalanması. |
| Gecikme bildirimi zamanlaması | Genel bakış veya bildirimler açılınca üretiliyor. Kimse girmezse e-posta gecikir. | İstenirse günlük cron ile `GET /api/dashboard` çağrısı veya küçük bir komut. |
| Kurumsal Proje Öneri Raporu | Depoda yok, okunamadı. | Dosya eklenirse kapsamla karşılaştırılmalı. |
| EA proje dosyası | Depoda yok; diyagramlar yalnız SRS PDF'inde. Farklar DECISIONS.md'de. | EA modeli uygulamaya göre güncellenecekse proje dosyası gerekir. |
| Sunum (DevirIzi_Gorsel_Sunum.pptx) | İstek üzerine dokunulmadı. | Uygulamanın son hâline göre güncellenecek (ekran görüntüleri docs/screenshots). |
| Erişilebilirlik taraması | Otomatik tarama yapılmadı; karşıtlık elle hesaplandı, formlar etiketli. | axe veya Lighthouse taraması. |
| Tarayıcı kapsamı | Yalnız Chromium'da test edildi. | Firefox ve Safari'de en az Senaryo 1. |
| Parola sıfırlama | Yok. Yönetici yeni üye için ilk parolayı belirler; unutulan parola için akış yok. | SRS istemiyor; gerçek kullanımda e-postayla sıfırlama gerekir. |
| HTTPS | Uygulama HTTPS sunmaz; üretimde ters vekil (Caddy, nginx) gerekir. | Dağıtım yapılırken kurulmalı. |
