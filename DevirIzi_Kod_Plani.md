# Devirİzi — Kodlama ve sunum planı

**Dayanak:** 13.10.2026 proje önerisi, 17.11.2026 fizibilite, 01.12.2026 IEEE 830 isterler raporu. Bu plan mevcut demo prototipini hedeflenen teknoloji yığınına ve tam teslim kapsamına yükseltmek içindir. SRS'te zorunlu olan işlevler korunur; yeni AI/üçüncü taraf işlem eklenmez.

## 1. Hedef mimari

- `frontend/`: Next.js App Router + React + TypeScript. API istemcisi, rol/oturum bağlamı, responsive bileşenler. `app/(auth)/login`, `app/(workspace)/dashboard`, `assets`, `projects`, `members`, `handovers/[id]`, `audit`, `notifications`.
- `backend/app/`: FastAPI; `api/routes`, `core/config`, `core/security`, `models`, `schemas`, `services/handover`, `services/risk`, `services/notifications`, `services/pdf`, `repositories`, `tests`.
- `backend/alembic/`: PostgreSQL migration'ları. `compose.yaml`: frontend, api, postgres, isteğe bağlı mailpit. Docker yalnız localhost'a açılır. Gerçek dağıtımda HTTPS, güvenli cookie, CSRF kontrolü, gizli değerler environment üzerinden.
- Demo kodu `app.py` ve `static/index.html` çekirdek iş kuralının ilk uygulamasıdır. İş kurallarını taşırken testleri koru. HTML demo ile Next.js arasında iki ayrı iş kuralı yazma: tek otorite API.

## 2. Veri modeli

| Tablo | Alanlar / ilişkiler |
|---|---|
| organizations | id, name, created_at |
| users | id, email, display_name, password_hash, active |
| role_memberships | org_id, user_id, role, active; benzersiz üyelik |
| projects | id, org_id, name, description |
| account_emails | id, org_id, address |
| assets | id, org_id, project_id, account_email_id, name, kind, privileged, last_verified_at |
| asset_ownerships | asset_id, user_id, is_primary, valid_from, valid_until; aynı anda tek birincil |
| handovers | id, org_id, old_owner, new_owner, due_at, status, closed_at, version |
| handover_items | id, handover_id, asset_id, status, requires_auditor, revision, reason |
| approvals | item_id, revision, actor_id, type, accepted, created_at; her revizyon/tür için benzersiz |
| audit_events | org_id, actor_id, target_type, target_id, action, outcome, detail, created_at |
| notifications | org_id, user_id, type, read_at, target_id |
| sessions | token_hash, user_id, expires_at, revoked_at |

Demo mevcut kodda bazı tabloları birleştirir: kuruluş/üyelik kullanıcı üzerindeki `org/role`, onaylar madde üzerindeki bayraklar, sahiplik varlıktaki owner; hedef şema bunları normalleştirir. Kurum kapsamını sorgulara zorunlu ekle. Çakışan açık devir için kısmi benzersiz indeks veya transaction/row lock. Kapanışta `SELECT ... FOR UPDATE`, koşulları yeniden doğrula; sahiplik ve audit tek transaction. DB seviyesinde FK ve uniqueness; yetkiyi yalnız sunucudan belirle.

## 3. API sözleşmesi ve sayfalar

| Modül | Uçlar | SRS |
|---|---|---|
| Kimlik | POST /auth/login, /auth/logout; GET /me | İ-01, K-05 |
| Kurum | GET/POST /members, PATCH /members/{id} | İ-02, İ-03 |
| Proje | GET/POST /projects, GET/PATCH /projects/{id} | İ-04 |
| Envanter | GET/POST /assets, GET/PATCH /assets/{id}; q/kind/project/owner/risk filtreleri | İ-05–İ-07 |
| Devir | GET/POST /handovers, GET /handovers/{id} | İ-08–İ-09 |
| Madde | POST /handovers/{id}/items/{item_id}/action; deliver, accept, missing, it, auditor | İ-10–İ-13 |
| Kapanış | POST /handovers/{id}/close; 409 engel nedenleri | İ-14–İ-15 |
| Risk | GET /assets/{id}/risk; puan ve gerekçe | İ-16–İ-17 |
| Bildirim | GET /notifications, PATCH /notifications/{id}/read | İ-18 |
| Denetim/PDF | GET /audit, GET /handovers/{id}/report | İ-19–İ-21 |

Arayüz: solda Genel Bakış, Dijital Varlıklar, Projeler, Devir Paketleri, Üyeler, Bildirimler, Denetim Geçmişi. Dashboard 4 sayı + gecikmiş paketler + yüksek riskli varlıklar. Proje ve kişi detayından ilişkili varlık/devir ekranına geçiş. Devir detayında eski/yeni sorumlu, son tarih, her varlığın kontrolleri, durum, gerekçe ve geçmiş. Kapanış butonu neden engellendiğini açıkça gösterir. UI'da hata/boş/yükleniyor durumları, 390 px mobil görünüm.

## 4. İş kuralları (değiştirilmeyecek)

- Bekliyor → Teslim Edildi: yalnız atanmış devreden. Eksik → Teslim Edildi: düzeltme gerekçesi zorunlu; önceki kabul ve onayları temizle, yeni revizyon.
- Teslim Edildi → Eksik: yalnız devralan, açıklama zorunlu. Onaylandı → Eksik: paket açıksa yeni itiraz; onayları temizle.
- Onaylandı: kabul + BT + yüksek riskli maddede denetçi. Yüksek risk zorunluluğu kapanışa kadar tutulur.
- Kapanış: yönetici, en az bir madde, tüm zorunlu koşullar. Eksik varsa 409, sahiplik değişmez. Başarıda sahiplik ve denetim kaydı atomik. Kapalı paket değiştirilemez.
- Risk puanı: ayrıcalık 30, ikincil sorumlu yok 20, son doğrulama ≥90 gün/eksik 20, aktif eksik kontrol 30. 0–39 düşük, 40–69 orta, 70–100 yüksek. Nedenleri ayrı göster.
- Gerçek erişim kaldırma yok. Parola, API anahtarı, erişim tokenı üçüncü taraf varlık verisi olarak saklanmaz. Uygulama kimlik bilgileri hashlenir. Bildirim başarısızlığı ana işlemi geri almaz.

## 5. İş paketleri — önce yarınki demo, sonra tam teslim

| Sıra | İş | Bitiş ölçütü | Önerilen sorumlu |
|---|---|---|---|
| P0.1 | Mevcut demo kurulum + test + senaryo provası | README adımlarıyla ilk paket kapanıyor ve PDF alınıyor | Enes, Utku |
| P0.2 | Next.js ekranlarına API bağla | 6 rol ile aynı demo akışı, responsive ekran | Enes |
| P0.3 | Normalleştirilmiş PostgreSQL, Alembic, seed | Temiz compose kurulum; 6/4/30/2 kayıt; ayrı izolasyon kurumu | Utku |
| P0.4 | Kimlik/izin, durum makinesi ve concurrency | 20 negatif yetki, 10 engelli kapanış, eşzamanlı kapanış testi | Utku, Enes |
| P1.1 | Üye/proje/varlık CRUD ve ilişkiler | İ-02, İ-04–İ-07 için CRUD + negatif test | Enes, Recep |
| P1.2 | Bildirim, risk gerekçeleri, rapor | Yerel e-posta kutusu, gecikmeler, PDF geçmişi, UI bildirimleri | Enes, Utku |
| P1.3 | UML ve kullanıcı senaryosu | EA'da use-case, aktivite, state, class, sequence; kılavuz | Recep, Onur |
| P1.4 | Son test ve final raporu | 50 işlem p95, yedek restore, test kayıtları; pilot varsa gerçek sonuç | Tüm ekip |

Görevler öneridir; grup onayı ve gerçek katkı kaydı ile güncellenir. Önce P0.1'de hazır demo, sonra P0.2–P0.4; kalan özellikler dönem finaline kadar. Demo sunumu için canlı internet gerekmez. Uygulama ekranı üzerinden sun; Swagger yalnız teknik sorular için açık tutulabilir.

## 6. Test ve çıkış kapısı

- Pytest: 20 farklı negatif izin denemesi (kimliksiz, kurum dışı, rol yanlış, atanmadığı madde, pasif üye, iptal oturumu); 10 eksik kapanış kombinasyonu (boş madde, teslim eksik, kabul eksik, BT eksik, denetçi eksik, itiraz, yeniden teslim sonrası eski onay, çakışan sahiplik, kapalı, eşzamanlı girişim). Her beklenen hata ve yan etki yokluğu ayrı assert.
- Playwright: giriş → eski sorumlu teslim → yeni sorumlu eksik → admin kapanış reddi → yeniden teslim → kabul → BT → denetçi → kapanış → PDF. 390 px mobilde aynı akış.
- Kritik başarı: %100 olay kaydı, yanlış kapanış 0/10, yetkisiz erişim 0/20, p95 <2 s (50 işlem). Ölçmeden raporda başarı iddiası yok. PostgreSQL transaction ve migration/yedek-restore provası ayrı.
- Demo kapsamı: `test_handover_flow` çalıştırılmıştır; kalan testler yapılacak. Dış servis, AI, PWA offline, gerçek veri entegrasyonu sunum için gerekli değil.

## 7. Claude Code'a uygulama talimatı

Bu klasörü aç, önce PDF SRS'yi ve README'yi oku. Var olan `app.py` iş kurallarını ve testlerini incele. Yeni bir branch aç; önce mevcut demo testini çalıştır, sonra hedef Next.js/PostgreSQL/Alembic mimarisine geçir. İşleri yukarıdaki P0/P1 sırasıyla gerçek kod olarak tamamla. Testleri gerçekten çalıştır; ölçülmeyen sonucu raporlama. Var olan iş akışını bozmadan her ister ID'sini değişen dosya ve test ile eşleştiren `TRACEABILITY.md` oluştur. Sadece sentetik veri kullan. Gerçek platform erişimi, şifre toplama veya dış AI API'leri ekleme. Proje tek komutla ayağa kalksın ve README güncel olsun. Tamamlanmayanları açıkça işaretle; başarılı olmayan testi gizleme. Son olarak temiz bir kurulumda demo senaryosunu uçtan uca doğrula.
