# Test raporu

Tarih: 19.12.2026 · Dal: `finish/devirizi-v1` · Testler `89dd061` ve öncesindeki çalışma ağacında koşuldu.

Ortam: Fedora 45 (Linux 7.3.8), Docker 29.10.1, Docker Compose 5.8.1, PostgreSQL 16 (postgres:16-alpine), Python 3.12 (API konteyneri), Node.js 24.22 (Playwright çalıştırıcısı), Chromium headless shell 161. Bütün testler tek geliştirici makinesinde, gerçek PostgreSQL'e karşı koşuldu. Sahte veritabanı veya mock API kullanılmadı.

## Özet

| Grup | Komut | Sonuç |
|---|---|---|
| Backend (pytest) | `docker compose --profile test run --rm --build api-test pytest -q` | 116 geçti, 0 kaldı (154,8 sn) |
| Arayüz (Playwright) | `cd frontend && npx playwright test` | 10 geçti, 0 kaldı (27,8 sn) |
| Tip denetimi | `npm run typecheck` | Hata yok |
| Lint | `npm run lint` | 0 hata, 0 uyarı |
| Üretim derlemesi | `npm run build` | Başarılı, 18 sayfa |
| Performans | `python3 scripts/perf.py` | 300 istek, 0 hata, medyan 230 ms, p95 492 ms, en yüksek 686 ms |
| Yedek ve geri yükleme | `scripts/backup.sh`, `scripts/restore.sh` | Geçti (aşağıda) |
| Temiz kurulum | ayrı compose projesi + `scripts/smoke.sh` | Geçti |
| Migration geri alma | `alembic downgrade base && alembic upgrade head` | 6 adım, hata yok |

## Backend testleri

Test veritabanı ayrı bir `devirizi_test` veritabanıdır. `conftest.py`, adı `_test` ile bitmeyen bir veritabanı verilirse çalışmayı durdurur; testler geliştirme veya üretim verisine bağlanmaz.

| Dosya | Test sayısı | Kapsam |
|---|---|---|
| test_auth_access.py | 16 | T-01: giriş, çıkış, süre dolumu, 8 saat sınırı, Argon2id, pasifleştirme, rol değişimi, 20 yetkisiz deneme, CSRF ve origin, kurum izolasyonu, ekip üyesi görünürlüğü |
| test_inventory.py | 24 | T-02: pilot veri sayıları, proje ve proje bilgisi, varlık alanları, filtreler, tek birincil sorumlu, sahiplik geçmişi, kişi görünümü |
| test_handover_create.py | 11 | T-03: paket oluşturma, geçersiz girişler, eşzamanlı oluşturmada tek başarı |
| test_handover_flow.py | 7 | T-04: eksik bildirimi, yeniden teslim, onaylar, yanlış aktör, BT'nin kendi erişimi, proje maddesi |
| test_close.py | 16 | T-05: 10 eksik kapanış senaryosu, başarılı kapanış, eşzamanlı kapanış, hata enjeksiyonuyla geri alma, kapalı paket |
| test_risk.py | 26 | T-06: 16 ölçüt bileşimi, 89/90 gün sınırı, eşikler, ek onayın kalıcılığı |
| test_notifications.py | 6 | T-07: eksik ve gecikme bildirimi, e-posta hatası ve yeniden deneme, en çok 5 deneme, outbox |
| test_audit_report.py | 10 | T-08: kritik olayların denetimde olması, tetikleyiciyle değiştirilemezlik, PDF içeriği, erişim, gizli değer reddi |

İstenen özel ölçümler:

- **20 yetkisiz deneme**: `test_twenty_unauthorized_attempts_change_and_leak_nothing` tam 20 istek gönderir; her biri 401/403/404 döner, veritabanı durumu öncesiyle aynı kalır, yanıtlarda başka kurumun verisi geçmez.
- **10 eksik kapanış**: `test_close_with_missing_checks_never_succeeds` 10 senaryo (s1-s10), başarılı kapanış 0.
- **16 risk bileşimi**: `test_all_sixteen_factor_combinations`, 16 parametre.
- **Eşzamanlı kapanış**: iki iş parçacığı aynı paketi kapatır, biri 200, diğeri 409 alır, sahiplik bir kez aktarılır.
- **Geri alma**: kapanışın ortasında hata enjekte edilir; paket açık kalır, sahiplik ve denetim kaydı yazılmaz.
- **Eski revizyon onayları**: yeniden teslimden sonra önceki revizyonun onayları `invalidated_at` ile geçersizdir ve kapanışta sayılmaz.
- **Oturum süresi ve çıkış**: süresi dolmuş ve iptal edilmiş oturum 401 döner.
- **Denetim bütünlüğü**: `UPDATE` ve `DELETE` veritabanı tetikleyicisiyle reddedilir; API'de denetim kaydı yazan veya silen uç yoktur.

## Arayüz testleri

Playwright, `docker compose up` ile çalışan yığına (http://127.0.0.1:3000) bağlanır, her senaryodan önce demo verisini sıfırlar. Her test iki görünümde koşar: masaüstü (1366 × 860) ve mobil (390 × 844, Pixel 7).

| Test | Masaüstü | Mobil |
|---|---|---|
| Senaryo 1: eksik bildirimi, kapanış engeli, yeniden teslim, onaylar, kapanış ve PDF | Geçti | Geçti |
| Senaryo 2: gecikmiş paket ve riskli varlıklar | Geçti | Geçti |
| Ekip üyesi yalnız kendi alanını görür | Geçti | Geçti |
| Oturum kapatma sonrası sayfalar girişe döner | Geçti | Geçti |
| Proje bilgisi eklenir ve tamamlandı işaretlenir | Geçti | Geçti |

İlk koşuda mobilde 4 test kaldı. Nedeni gerçek bir arayüz hatasıydı: ızgara satırları üst çubuğu uzatıyor, geniş tablolar sayfayı yatayda taşırıyordu ve **Menü** düğmesi tıklanamıyordu. `globals.css` düzeltildi (`minmax(0, 1fr)`, `align-content: start`), ardından 10/10 geçti. Ekran görüntüleri `docs/screenshots/` altında; `SCREENSHOTS=1 npx playwright test` ile yeniden üretilir.

## Performans (K-01)

`scripts/perf.py`: 6 demo kullanıcısı eşzamanlı oturum açar, her biri 50 API işlemi yapar (genel bakış, arama, varlık, paket ve proje detayı, bildirimler, üyeler; iki kullanıcı proje kaydı ekler). İstekler Next.js vekili üzerinden API'ye gider.

```
Oturum: 6, ölçülen istek: 300, hata: 0, toplam süre: 13.65 sn
Medyan: 230 ms, p95: 492 ms, en yüksek: 686 ms
Sonuç: GEÇTİ (p95 < 2 sn, hata yok)
```

Ölçüm geliştirici makinesinde, uygulama ile istemci aynı makinedeyken yapıldı. Ağ gecikmesi içermez.

## Yedek ve geri yükleme (K-06)

1. Denetim kaydı sayısı 16 iken `scripts/backup.sh` çalıştırıldı. Çıktı: `backups/devirizi-20261219-174726.sql.gz.enc`, 11.648 bayt, `openssl enc'd data with salted password`, izin 600.
2. `app.seed --reset` ile veritabanı değiştirildi: denetim kaydı 9.
3. `scripts/restore.sh … --yes`: denetim kaydı yeniden 16.
4. Geri yüklemeden sonra `UPDATE audit_events` denendi: tetikleyici reddetti, değiştirilemezlik korunmuş.
5. `scripts/smoke.sh`: bütün uçlar beklenen kodu döndü.

RPO 24 saat ve RTO 2 saat hedefleri için günlük zamanlanmış yedek gerekir; bu kurulmadı. Geri yükleme bu veri boyutunda birkaç saniye sürdü.

## Temiz kurulum (K-09)

Mevcut verilere dokunmamak için ayrı bir compose projesi kullanıldı: `WEB_PORT=3999 docker compose -p devirizi-clean up -d --build`. Üç migration sırayla uygulandı, demo verisi yüklendi, `scripts/smoke.sh http://127.0.0.1:3999` geçti.

Aynı projede üretim kipi denendi:

- `APP_ENV=production COOKIE_SECURE=false`: API "Üretim ortamında COOKIE_SECURE=true olmalıdır" hatasıyla açılmadı.
- `APP_ENV=production COOKIE_SECURE=true`: API açıldı, "Üretim ortamında demo verisi yüklenmez." yazdı, `app.create_org` ile ilk kurum ve yönetici oluşturuldu (1 kullanıcı, rol admin).
- `alembic downgrade base && alembic upgrade head`: hata yok.

Deneme projesi `docker compose -p devirizi-clean down -v` ile kaldırıldı.

## Yapılmayanlar

- K-07 gönüllü kullanılabilirlik testi yapılmadı; sonuç uydurulmadı.
- Otomatik erişilebilirlik taraması (axe vb.) çalıştırılmadı. Renk karşıtlığı elle hesaplandı (DECISIONS.md).
- Testler tek makinede koşuldu; farklı işletim sistemi veya tarayıcıda (Firefox, Safari) denenmedi.
