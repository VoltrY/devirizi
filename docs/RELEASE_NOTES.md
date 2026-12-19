# Sürüm notları

## 1.0 (19.12.2026, dal finish/devirizi-v1)

İlk tam sürüm. Ayrıntılar: REPO_AUDIT.md ve DECISIONS.md.

- Next.js arayüzü: giriş, genel bakış, projeler, dijital varlıklar, devir paketleri ve detayı, kurum ve üyeler, kişi görünümü, bildirimler, denetim geçmişi, yardım. Masaüstü ve 390 px mobil.
- Proje bilgisi: aşama, açık işler, karar notları, kritik tarihler, doküman bağlantıları. Proje bilgisi devir paketine madde olarak eklenir, teslim anındaki hâli saklanır, kapanışta proje sorumluluğu aktarılır.
- Proje yöneticisi rolü.
- Varlıkta yenileme tarihi.
- BT ve denetçi onayı devralan doğrulamasından sonra.
- Başarısız e-posta en çok 5 kez yeniden denenir.
- Docker Compose kurulumu, üretim kipi denetimi, ilk kurum komutu.
- Şifreli yedek ve geri yükleme, smoke ve performans betikleri.
- Testler: 116 backend, 10 Playwright (TEST_REPORT.md).

Veritabanı: migration 0003 gerekir (`alembic upgrade head`, API konteyneri açılışta kendisi uygular).
