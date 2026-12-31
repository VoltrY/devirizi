# Devirİzi

Gönüllü ve öğrenci topluluklarında dönem değişiminde dijital hesapların, proje bilgisinin ve sorumlulukların devrini kayıt altına alan web uygulaması. Gazi Üniversitesi BMT-315 dönem projesi.

Devirİzi üçüncü taraf hesaplara bağlanmaz, parola veya erişim anahtarı saklamaz. Erişim kaldırma ve teslim onayları kişilerin beyanıdır; uygulama bunu arayüzde ve PDF raporunda belirtir.

## Neler yapılabilir

- Kurum üyeleri, roller ve pasifleştirme
- Projeler: aşama, sorumlu, açık işler, karar notları, kritik tarihler, doküman bağlantıları
- Dijital varlık envanteri: tür, proje, giriş e-postası, birincil ve ikinci sorumlu, erişim düzeyi, doğrulama ve yenileme tarihi, sahiplik geçmişi, risk puanı
- Kişi görünümü: bir üyenin projeleri, açık işleri, varlıkları ve devirleri
- Devir paketi: teslim, devralan doğrulaması veya eksik bildirimi, yeniden teslim, BT manuel beyanı, gerekirse denetçi onayı, kapanış ve sahiplik aktarımı
- Bildirimler (uygulama içi ve e-posta, başarısız e-posta yeniden denenir)
- Değiştirilemez denetim geçmişi ve Türkçe PDF devir raporu

## Teknoloji

Next.js 15, React 19, TypeScript · FastAPI, Python 3.12, SQLAlchemy 2, Alembic · PostgreSQL 16 · Docker Compose · Pytest, Playwright

```
frontend/   Next.js arayüzü (src/app altında ekranlar, e2e/ altında Playwright testleri)
backend/    FastAPI API (app/routes, app/services), Alembic migration'ları, pytest testleri
scripts/    yedek, geri yükleme, smoke ve performans betikleri
docs/       kullanım kılavuzu, demo adımları, izlenebilirlik, test raporu ve kararlar
```

## Kurulum

Gerekenler: Docker ve Docker Compose. Test ve betikler için ayrıca Node.js 22 ve Python 3.

```sh
cp .env.example .env        # POSTGRES_PASSWORD ve BACKUP_PASSPHRASE değerlerini değiştirin
docker compose up -d --build
```

Uygulama http://127.0.0.1:3000 adresinde açılır. `APP_ENV=development` iken boş veritabanına sentetik demo verisi yüklenir. Demo hesaplarının hepsinin parolası `Demo1234!`:

| E-posta | Rol |
|---|---|
| deniz@kuzeyhan.example | Kurum yöneticisi |
| ada@kuzeyhan.example | Proje yöneticisi |
| ece@kuzeyhan.example | Ekip üyesi (devreden) |
| mert@kuzeyhan.example | Ekip üyesi (devralan) |
| selin@kuzeyhan.example | BT sorumlusu (iki kurumda üye) |
| can@kuzeyhan.example | Danışman / denetçi |
| zeynep@lodos.example | İkinci kurumun yöneticisi (izolasyon testi) |

Demo verisini sıfırlamak için: `docker compose exec api python -m app.seed --reset` (yalnız development ve test ortamında çalışır).

## Üretim ortamı

- `.env` içinde `APP_ENV=production` ve `COOKIE_SECURE=true` olmalı. Güvenli çerez kapalıysa API açılmaz. Uygulamanın önüne HTTPS sunan bir ters vekil koyun.
- Üretimde demo verisi yüklenmez. İlk kurum ve yönetici şu komutla oluşturulur, parola terminalden sorulur:
  `docker compose exec api python -m app.create_org --org "Kurum adı" --slug kurum --email yonetici@kurum.org --name "Ad Soyad"`
- PostgreSQL dışarıya port açmaz. Arayüz yalnız 127.0.0.1 üzerinde dinler.
- Oturum en çok 8 saattir, çerez HttpOnly ve SameSite=Lax. Oturum anahtarı tarayıcı depolamasında tutulmaz.
- E-posta için `MAIL_ADAPTER=smtp` ve `SMTP_*` değerleri. Varsayılan `outbox` e-postaları API konteynerinde `/data/outbox` altına `.eml` olarak yazar.

## Yedek ve geri yükleme

```sh
scripts/backup.sh                                  # backups/ altına şifreli (AES-256) yedek
scripts/restore.sh backups/devirizi-....sql.gz.enc # onay ister, veritabanını yedekle değiştirir
```

SRS K-06 günlük yedek ve haftalık geri yükleme provası ister. Bunun için `scripts/backup.sh` günlük cron işine eklenmelidir; zamanlama bu depoda kurulmadı.

## Testler

```sh
docker compose --profile test run --rm --build api-test   # backend: 116 test, ayrı devirizi_test veritabanı
cd frontend && npm ci && npx playwright install chromium
npx playwright test                                        # çalışan yığına karşı, demo verisini sıfırlar
scripts/smoke.sh                                           # temel uçlar
python3 scripts/perf.py                                    # 6 oturum × 50 işlem, p95
```

Son çalıştırmanın sonuçları: [docs/TEST_REPORT.md](docs/TEST_REPORT.md).

## Belgeler

- [Kullanım kılavuzu](docs/USER_GUIDE.md)
- [Demo adımları](docs/DEMO.md)
- [İzlenebilirlik tablosu](docs/TRACEABILITY.md)
- [Test raporu](docs/TEST_REPORT.md)
- [Kararlar ve SRS'ten farklar](docs/DECISIONS.md)
- [Açık konular](docs/OPEN_ISSUES.md)
- [Depo denetimi](docs/REPO_AUDIT.md), [anti-slop depo incelemesi](docs/SKILL_AUDIT.md), [sürüm notları](docs/RELEASE_NOTES.md)
