# İzlenebilirlik tablosu

Kaynak: Yazılım İsterleri Raporu v1.2 (01.12.2026). Yollar depo köküne göredir. Backend testleri `backend/tests/`, arayüz testleri `frontend/e2e/` altındadır. Ekran sütunundaki yollar `frontend/src/app/(app)/` altındadır.

## İşlevsel isterler

| İster | Kod | Ekran | Test |
|---|---|---|---|
| İ-01a süreli oturum | `backend/app/routes/auth.py` login, `backend/app/security.py` | `frontend/src/app/login/page.tsx` | test_auth_access: login_sets_httponly_session…, session_length_is_capped…, expired_session_is_rejected |
| İ-01b çıkış | `auth.py` logout | `components/Shell.tsx` Çıkış | logout_revokes_session; e2e "Oturum kapatma sonrası…" |
| İ-02a rol atama | `routes/members.py` PATCH | `members/page.tsx` | role_change_takes_effect_on_next_request |
| İ-02b pasifleştirme | `members.py` PATCH active | `members/page.tsx` | deactivated_member_loses_access_immediately, admin_cannot_demote_or_deactivate_self |
| İ-03 üyelik ve nesne izni | `security.py` current_ctx, visible_asset_ids, visible_project_ids; her route | Bütün ekranlar | twenty_unauthorized_attempts…, other_org_lists…, org_switch…, member_sees_only_own_assets; e2e "Ekip üyesi yalnız kendi alanını görür" |
| İ-04a proje oluşturma | `routes/projects.py` POST | `projects/new/page.tsx` | manager_creates_project_and_member_cannot |
| İ-04b aşama, açık iş, tarih, bağlantı | `projects.py` PATCH, `/projects/{id}/entries` | `projects/[id]/page.tsx` | project_lead_updates_phase_and_knowledge_entries, invalid_project_entries_are_rejected; e2e "Proje bilgisi eklenir…" |
| İ-04c projedeki varlıklar | `projects.py` GET detail | `projects/[id]/page.tsx` | project_detail_lists_its_assets |
| İ-05a varlık alanları | `routes/assets.py` POST/PATCH, `models.py` Asset | `components/AssetForm.tsx` | create_asset_with_all_fields, invalid_asset_create_is_rejected |
| İ-05b giriş e-postası, yenileme tarihi | `assets.py`, `models.py` AccountEmail, renewal_date | `AssetForm.tsx`, `assets/[id]/page.tsx` | create_asset_with_all_fields |
| İ-06 filtreler | `assets.py` GET q/kind/project_id/owner_id/risk | `assets/page.tsx` | filters_by_name_kind_project_owner_and_risk; e2e Senaryo 2 |
| İ-07a birincil ve ikinci sorumlu | `assets.py`, `uq_ownership_active_primary` indeksi | `AssetForm.tsx` | database_allows_only_one_active_primary_owner, owner_change_keeps_history… |
| İ-07b dış/pasif üyeye atama reddi | `assets.py` _check_people | `AssetForm.tsx` | inactive_member_cannot_receive_ownership, lead_cannot_reassign_project_and_admin_cannot_assign_outsider |
| İ-07c kişi görünümü | `members.py` GET /members/{id} | `members/[id]/page.tsx` | person_view_lists_projects_tasks_assets_and_handovers |
| İ-08a paket oluşturma | `routes/handovers.py` POST, `services/handover.py` create | `handovers/new/page.tsx` | manager_creates_package_with_pending_items…, invalid_package_is_rejected… |
| İ-08b maddeler Bekliyor | `services/handover.py` create | `handovers/[id]/page.tsx` | manager_creates_package_with_pending_items… |
| İ-09a devreden birincil sahip | `services/handover.py` create | `handovers/new/page.tsx` (seçilemez nedeni) | invalid_package_is_rejected…, eligible_lists_assets_and_projects… |
| İ-09b iki açık pakette aynı varlık | `uq_item_asset_open`, `uq_item_project_open` indeksleri, FOR UPDATE | `handovers/new/page.tsx` | concurrent_creates_with_same_asset_only_one_succeeds |
| İ-10a/b teslim beyanı | `services/handover.py` perform (deliver) | `handovers/[id]/page.tsx` | scenario_one_missing_redelivery_and_approvals, wrong_actor_and_duplicate_actions_are_rejected |
| İ-11a kabul | `handover.py` perform (accept) | `handovers/[id]/page.tsx` | scenario_one…, allowed_actions_match_role_and_state |
| İ-11b gerekçeli eksik bildirimi | `handover.py` perform (missing) | `handovers/[id]/page.tsx` | scenario_one…, objection_on_approved_item_reopens_it |
| İ-12a yeniden teslim | `handover.py` deliver (missing durumunda not zorunlu) | `handovers/[id]/page.tsx` | scenario_one… |
| İ-12b eski onayların geçersizliği | `handover.py` _invalidate, `approvals.invalidated_at` | `handovers/[id]/page.tsx` Rev. sütunu | scenario_one…, project_change_after_delivery_invalidates_acceptance |
| İ-13a BT manuel onayı | `handover.py` perform (it_removal) | `handovers/[id]/page.tsx` | scenario_one…, it_cannot_approve_removal_of_own_access |
| İ-13b yüksek riskte denetçi | `handover.py` required_checks | `handovers/[id]/page.tsx` | auditor_requirement_survives_risk_drop |
| İ-13c Onaylandı durumu | `handover.py` _maybe_approve | `handovers/[id]/page.tsx` | scenario_one…, project_item_needs_only_delivery_and_acceptance |
| İ-14 kapanış engeli | `handover.py` blockers, close | `handovers/[id]/page.tsx` "Kapatılamaz." | close_with_missing_checks_never_succeeds (10 senaryo); e2e Senaryo 1 adım 3 |
| İ-15a tek transaction | `handover.py` close | | successful_close_transfers…, failure_inside_close_rolls_back_everything, concurrent_close_only_one_succeeds |
| İ-15b kapalı paket değişmez | `handover.py` perform ve close durum kontrolü | | closed_package_is_immutable |
| İ-16a/b risk puanı | `services/risk.py` | `assets/[id]/page.tsx`, `help/page.tsx` | all_sixteen_factor_combinations, ninety_day_boundary, level_thresholds |
| İ-17a ek onayın kalıcılığı | `handover_items.requires_auditor` | `handovers/[id]/page.tsx` | auditor_requirement_survives_risk_drop, missing_report_escalates_medium_asset… |
| İ-17b risk bileşenleri | `services/risk.py` factors | `assets/[id]/page.tsx` | risk_components_are_visible_on_asset_detail |
| İ-18a bildirimler | `services/notify.py` | `notifications/page.tsx` | missing_report_notifies…, overdue_package_is_flagged_and_notified_once, manager_creates_package… |
| İ-18b gecikmiş gösterimi | `handover.py` is_overdue, `misc.py` dashboard | `page.tsx`, `handovers/page.tsx` | overdue_package_is_flagged…; e2e Senaryo 2 |
| İ-19 kritik olaylar | `services/audit.py`, `audit_events` | `audit/page.tsx`, paket Geçmiş tablosu | every_critical_success_is_in_audit…, denied_item_action_is_written_to_audit |
| İ-20 PDF raporu | `services/pdf.py`, `handovers.py` /report | `handovers/[id]/page.tsx` PDF raporu | pdf_report_is_consistent…, pdf_lists_missing_reports, report_access_is_limited; e2e Senaryo 1 |
| İ-21 insan beyanı etiketi | `pdf.py`, `handovers/[id]/page.tsx` | paket sayfası notu, BT formu | pdf_report_is_consistent_and_labels_human_declaration |

## Kullanım durumları

| UC | Ekran | Test |
|---|---|---|
| UC-01 Oturum aç | `login/page.tsx` | test_auth_access |
| UC-02 Üyeliği yönet | `members/page.tsx` | test_auth_access (rol, pasifleştirme) |
| UC-03 Envanteri yönet | `assets/*` | test_inventory |
| UC-04 Projeyi yönet | `projects/*` | test_inventory |
| UC-05 Devir paketi oluştur | `handovers/new/page.tsx` | test_handover_create |
| UC-06 Teslimi beyan et | `handovers/[id]/page.tsx` | test_handover_flow; e2e Senaryo 1 |
| UC-07 Teslimi doğrula | `handovers/[id]/page.tsx` | test_handover_flow; e2e Senaryo 1 |
| UC-08 Eksik bildir | `handovers/[id]/page.tsx` | test_handover_flow; e2e Senaryo 1 |
| UC-09 BT onayı ver | `handovers/[id]/page.tsx` | test_handover_flow |
| UC-10 Ek onay ver | `handovers/[id]/page.tsx` | test_risk, test_handover_flow |
| UC-11 Paketi kapat | `handovers/[id]/page.tsx` | test_close; e2e Senaryo 1 |
| UC-12 Risk ve geçmişi görüntüle | `assets/[id]/page.tsx`, `audit/page.tsx` | test_risk, test_audit_report |
| UC-13 PDF raporu al | `handovers/[id]/page.tsx` | test_audit_report; e2e Senaryo 1 |
| UC-14 Bildirimleri al | `notifications/page.tsx` | test_notifications |

## Arayüz isterleri

| İster | Karşılığı | Doğrulama |
|---|---|---|
| A-01 Türkçe, mobil uyumlu, rol bazlı arayüz | `frontend/src`, `globals.css` (800 px altı düzen) | e2e testleri 1366 px ve 390 px'te |
| A-02 REST/JSON, istek kimliği, hata kodları | `backend/app/main.py`, `errors.py` | responses_carry_request_id_and_structured_errors |
| A-03 PostgreSQL yalnız iç ağ | `compose.yaml` (postgres için port yok) | Temiz kurulum denemesi (TEST_REPORT) |
| A-04 SMTP veya yerel yakalama | `services/notify.py` (smtp, outbox) | email_failure_keeps_handover_data_and_retries, outbox_writes_eml_files |
| A-05 PDF raporu | `services/pdf.py` | test_audit_report |
| A-06 PWA manifesti | `frontend/public/manifest.webmanifest`, `layout.tsx` | Elle kontrol; çevrimdışı yazma yok |

## Veri isterleri

| İster | Karşılığı | Test |
|---|---|---|
| V-01 Organization, User, RoleMembership | `models.py`, migration 0001 | test_auth_access |
| V-02 Project, Asset, AccountEmail, AssetOwnership | `models.py`, migration 0001/0003 | test_inventory |
| V-03 Handover, HandoverItem, Approval | `models.py` | test_handover_create, test_handover_flow |
| V-04 AuditEvent, değiştirilemez | migration 0002 tetikleyicisi | audit_rows_cannot_be_changed_or_deleted, api_has_no_write_route_for_audit |
| V-05 gizli değer saklanmaz | şemada parola/token sütunu yok, `assets.py` _no_secret | no_third_party_secret_columns_exist, secret_looking_values_are_refused |
| V-06 FK, benzersizlik, atomik kapanış | migration'lar, `handover.py` close | database_allows_only_one_active_primary_owner, concurrent_close…, failure_inside_close… |

## Kalite isterleri

| İster | Karşılığı | Sonuç |
|---|---|---|
| K-01 p95 < 2 sn | `scripts/perf.py` | 300 istek, p95 492 ms, hata yok (TEST_REPORT) |
| K-02 20 negatif deneme, ifşa 0 | test_twenty_unauthorized_attempts… | Geçti |
| K-03 10 eksik kapanış, başarı 0 | test_close_with_missing_checks_never_succeeds | Geçti |
| K-04 kritik olayların %100'ü denetimde | test_every_critical_success_is_in_audit… | Geçti |
| K-05 Argon2id, oturum ≤ 8 saat | `security.py`, `config.py` | passwords_are_argon2id_hashes, session_length_is_capped… |
| K-06 yedek ve geri yükleme | `scripts/backup.sh`, `scripts/restore.sh` | Geri yükleme provası yapıldı; günlük zamanlama kurulmadı (OPEN_ISSUES) |
| K-07 gönüllü kullanılabilirlik testi | | Yapılmadı (OPEN_ISSUES) |
| K-08 log ve hatalarda sızıntı yok | `errors.py` (yalnız istek kimliği ve hata türü loglanır) | responses_carry_request_id…, other_org_lists… |
| K-09 temiz Compose kurulumu | `compose.yaml`, Dockerfile'lar | Ayrı compose projesinde temiz kurulum ve smoke geçti |

## İş kuralları

| Kural | Karşılığı | Test |
|---|---|---|
| BR-01 devreden ve devralan farklı aktif üyeler | `handover.py` create | invalid_package_is_rejected… |
| BR-02 onay yalnız atanmış aktöre ait | `handover.py` perform | wrong_actor_and_duplicate_actions_are_rejected, it_cannot_approve_removal_of_own_access |
| BR-03 eksik kontrol kapanışı engeller, kapalı paket değişmez | `handover.py` close | close_with_missing_checks…, closed_package_is_immutable |
| BR-04 itiraz eski onayları geçersiz kılar | `handover.py` _invalidate | objection_on_approved_item_reopens_it |
| BR-05 gecikmiş paket otomatik kapanmaz | `handover.py` is_overdue | overdue_package_is_flagged_and_notified_once |
| BR-06 gerçek dış erişim kaldırılmaz | Çalışan dış platform entegrasyonu yok (Entegrasyonlar sayfası yalnız planlananları listeler); arayüz ve PDF metni | pdf_report_is_consistent_and_labels_human_declaration |
| BR-07 veri minimizasyonu, sentetik pilot verisi | `seed.py` (yalnız `.example` alan adları) | no_third_party_secret_columns_exist |

## Test grupları

| Test | Dosya | Durum |
|---|---|---|
| T-01 | test_auth_access.py | Geçti |
| T-02 | test_inventory.py | Geçti |
| T-03 | test_handover_create.py | Geçti |
| T-04 | test_handover_flow.py | Geçti |
| T-05 | test_close.py | Geçti |
| T-06 | test_risk.py | Geçti |
| T-07 | test_notifications.py | Geçti |
| T-08 | test_audit_report.py | Geçti |
| T-09 | frontend/e2e (masaüstü + 390 px), temiz kurulum | Geçti; gönüllü testi yok |
| T-10 | scripts/perf.py, backup/restore provası | Geçti |
