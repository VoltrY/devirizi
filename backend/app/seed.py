"""Sentetik demo verisi ve geliştirme ortamı sıfırlama komutu.

Kullanım:
    python -m app.seed --if-empty   # veritabanı boşsa demo verisini yükler
    python -m app.seed --reset      # TÜM veriyi siler ve demo verisini yeniden yükler

--reset yalnızca APP_ENV=development veya test iken çalışır. Bütün kişi, kurum ve hesaplar
kurgusaldır; e-posta alan adları RFC 2606 ile ayrılmış .example uzantısını kullanır.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .config import settings
from .db import SessionLocal, engine
from .models import (
    AccountEmail,
    Approval,
    Asset,
    AssetOwnership,
    AuditEvent,
    Handover,
    HandoverItem,
    Notification,
    Organization,
    Project,
    ProjectEntry,
    RoleMembership,
    User,
)
from .security import hash_password

DEMO_PASSWORD = "Demo1234!"
# Yalnız geliştirme ortamında oluşturulur (add_personal_login)
PERSONAL_EMAIL = "enes@enes.com"
PERSONAL_PASSWORD = "enes123"

TABLES = [
    "approvals", "handover_items", "asset_ownerships", "project_entries", "notifications", "audit_events",
    "sessions", "handovers", "assets", "account_emails", "projects", "role_memberships", "users", "organizations",
]

# (anahtar, ad, e-posta, rol, unvan)
PEOPLE = [
    ("deniz", "Deniz Kaya", "deniz@kuzeyhan.example", "admin", "Operasyon direktörü"),
    ("ece", "Ece Yıldız", "ece@kuzeyhan.example", "member", "Ödeme sistemleri müdürü (görevi devrediyor)"),
    ("mert", "Mert Aydın", "mert@kuzeyhan.example", "member", "Ödeme sistemleri müdürü (yeni atanan)"),
    ("selin", "Selin Aras", "selin@kuzeyhan.example", "it", "BT ve erişim yönetimi sorumlusu"),
    ("can", "Can Erdem", "can@kuzeyhan.example", "auditor", "İç denetçi"),
    ("ada", "Ada Yılmaz", "ada@kuzeyhan.example", "manager", "Dijital kanallar proje yöneticisi"),
]

# (kod, ad, açıklama, sorumlu, aşama)
PROJECTS = [
    ("PRJ-YON", "Kurumsal Yönetim ve Uyum", "Yönetim kurulu belgeleri, iç politikalar, düzenleyici raporlama ve kurumsal iletişim.", "deniz", "live"),
    ("PRJ-WEB", "Müşteri Portalı", "Müşterilerin hesap ve başvurularını izlediği portal; alan adı, barındırma ve yazılım altyapısı.", "ada", "development"),
    ("PRJ-KRD", "KOBİ Kredi Başvuru Platformu", "KOBİ kredilerinin çevrim içi başvuru, skorlama ve değerlendirme süreci.", "ece", "planning"),
    ("PRJ-ODM", "Ödeme Sistemleri ve Mutabakat", "Sanal POS, banka entegrasyonları, gün sonu mutabakatı ve iade süreçleri.", "ece", "live"),
]

# (proje, tür, başlık, açıklama, bağlantı, bugünden gün farkı)
ENTRIES = [
    ("PRJ-ODM", "task", "Aralık ayı mutabakat farklarını kapat", "İki banka ekstresinde açıklanmamış komisyon farkı var.", "", None),
    ("PRJ-ODM", "task", "Sanal POS için iki adımlı doğrulamayı yeni müdürün telefonuna taşı", "", "", None),
    ("PRJ-ODM", "decision", "Ödeme sistemlerinde yalnız kurumsal e-posta kullanılacak",
     "Kişisel e-postayla açılmış hesaplar görev değişiminde erişim sorununa yol açtı. 14.10.2026 risk komitesi kararı.", "", None),
    ("PRJ-ODM", "decision", "50.000 TL üzerindeki iadeler çift onayla yapılır", "", "", None),
    ("PRJ-ODM", "deadline", "Yıl sonu mutabakat raporunun teslimi", "", "", 21),
    ("PRJ-ODM", "link", "Gün sonu mutabakat prosedürü", "", "https://drive.kuzeyhan.example/odeme/mutabakat-proseduru", None),
    ("PRJ-ODM", "link", "Hesap ve şifre politikası (parolalar burada değil, kurumsal parola yöneticisinde)", "",
     "https://drive.kuzeyhan.example/yonetim/hesap-politikasi", None),
    ("PRJ-KRD", "task", "Skorlama servisi sözleşmesini imzalat", "Hukuk birimi son taslağı inceliyor.", "", None),
    ("PRJ-KRD", "task", "Kredi değerlendirme ölçütlerini kesinleştir", "", "", None),
    ("PRJ-KRD", "decision", "Başvurular yalnız platform üzerinden alınacak", "E-postayla alınan başvurular mükerrer kayıt üretti.", "", None),
    ("PRJ-KRD", "deadline", "Pilot başvuruların açılması", "", "", 30),
    ("PRJ-KRD", "deadline", "Platformun canlıya alınması", "", "", 95),
    ("PRJ-KRD", "link", "Kredi politikası dokümanı", "", "https://drive.kuzeyhan.example/kredi/politika-2027", None),
    ("PRJ-WEB", "task", "Hesap özeti ekranını tamamla", "", "", None),
    ("PRJ-WEB", "decision", "Portal yurt içi veri merkezinde barındırılacak", "Müşteri verisi yurt dışına çıkarılmayacak.", "", None),
    ("PRJ-WEB", "deadline", "Alan adı yenileme", "", "", 40),
    ("PRJ-WEB", "link", "Kaynak deposu", "", "https://github.com/kuzeyhan-dev/portal", None),
    ("PRJ-YON", "task", "Yetki matrisini yeni görev dağılımına göre güncelle", "", "", None),
    ("PRJ-YON", "decision", "Görev değişimlerinde devir paketi kapanmadan ayrılış onaylanmaz", "", "", None),
    ("PRJ-YON", "link", "Bilgi güvenliği politikası", "", "https://drive.kuzeyhan.example/yonetim/bilgi-guvenligi", None),
]

# Yenileme tarihi olan varlıklar: varlık sırası (1'den) -> bugünden gün farkı
RENEWALS = {4: 40, 10: 75, 12: 40, 24: 40, 28: 120, 30: 60}

E = "kuzeyhan.example"
# (ad, tür, platform, tanımlayıcı, proje, hesap e-postası, birincil, ikinciller, ayrıcalıklı, doğrulama yaşı (gün))
ASSETS = [
    ("Ödeme operasyonları e-posta hesabı", "email", "Google Workspace", f"odeme@{E}", "PRJ-ODM", f"odeme@{E}", "ece", ["deniz"], True, 20),
    ("Sanal POS yönetici hesabı", "service", "Ödeme kuruluşu paneli", "Üye iş yeri 100234 (kurgusal)", "PRJ-ODM", f"odeme@{E}", "ece", [], True, 120),
    ("GitHub organizasyonu kuzeyhan-dev", "code", "GitHub", "github.com/kuzeyhan-dev", "PRJ-WEB", f"yazilim@{E}", "ada", ["deniz"], True, 30),
    (f"Web alan adı {E}", "domain", "Alan adı kayıt firması", E, "PRJ-WEB", f"yonetim@{E}", "ece", [], True, 200),
    ("Yönetim Drive klasörü", "storage", "Google Drive", "Kuzeyhan / Yönetim", "PRJ-YON", f"yonetim@{E}", "ece", ["deniz"], False, 40),
    ("Yönetim kurulu toplantı tutanakları", "document", "Google Docs", "Kuzeyhan / Yönetim / Tutanaklar", "PRJ-YON", f"yonetim@{E}", "deniz", ["ece"], False, 15),
    ("Tedarikçi değerlendirme formu", "document", "Google Forms", "Tedarikçi değerlendirme 2027", "PRJ-YON", f"yonetim@{E}", "ece", ["mert"], False, 60),
    ("İç politika ve prosedürler", "document", "Google Docs", "Kuzeyhan / Yönetim / Politikalar", "PRJ-YON", None, "deniz", [], False, 100),
    ("Kredi sözleşme şablonları klasörü", "storage", "Google Drive", "Kuzeyhan / Kredi / Sözleşmeler", "PRJ-KRD", f"yonetim@{E}", "ece", [], False, 95),
    ("Müşteri portalı barındırma paneli", "service", "Bulut barındırma", "kuzeyhan-portal (üretim)", "PRJ-WEB", f"yazilim@{E}", "ada", ["deniz"], True, 25),
    ("Müşteri portalı kaynak deposu", "code", "GitHub", "github.com/kuzeyhan-dev/portal", "PRJ-WEB", None, "ada", ["mert"], False, 10),
    ("DNS yönetim paneli", "service", "DNS sağlayıcısı", f"{E} bölgesi", "PRJ-WEB", f"yonetim@{E}", "ada", [], True, 150),
    ("Portal analitiği hesabı", "service", "Gizlilik odaklı analitik", E, "PRJ-WEB", f"yazilim@{E}", "ada", ["deniz"], False, 45),
    ("Müşteri bilgilendirme e-posta listesi", "email", "Google Groups", f"duyuru@{E}", "PRJ-YON", f"duyuru@{E}", "ece", ["mert"], False, 30),
    ("LinkedIn kurum sayfası", "social", "LinkedIn", "linkedin.com/company/kuzeyhan", "PRJ-YON", f"duyuru@{E}", "ece", ["mert"], True, 50),
    ("Banka entegrasyon portalı", "service", "Banka API portalı", "Kuzeyhan kurumsal uygulaması", "PRJ-ODM", f"odeme@{E}", "ece", [], True, 70),
    ("Mutabakat raporlama paneli", "service", "İş zekâsı aracı", "Gün sonu mutabakatı", "PRJ-ODM", f"odeme@{E}", "mert", ["ece"], True, 20),
    ("Banka ekstreleri arşivi", "storage", "Google Drive", "Kuzeyhan / Ödeme / Ekstreler", "PRJ-ODM", None, "mert", ["ada"], False, 12),
    ("İade ve itiraz takip panosu", "service", "İş takip aracı", "Ödeme itirazları", "PRJ-ODM", f"odeme@{E}", "mert", [], False, 33),
    ("Düzenleyici raporlama portalı hesabı", "service", "Kamu raporlama portalı", "Kurum kullanıcısı", "PRJ-YON", None, "ece", ["ada"], True, 15),
    ("Kredi platformu Drive klasörü", "storage", "Google Drive", "KOBİ Kredi Platformu 2027", "PRJ-KRD", f"kredi@{E}", "ece", [], False, 35),
    ("KOBİ kredi ön başvuru formu", "document", "Google Forms", "Pilot ön başvuru formu", "PRJ-KRD", f"kredi@{E}", "ece", [], False, 92),
    ("Kredi başvuruları e-posta hesabı", "email", "Google Workspace", f"kredi@{E}", "PRJ-KRD", f"kredi@{E}", "mert", ["deniz"], True, 10),
    ("Kredi platformu alt alan adı", "domain", "DNS kaydı", f"kredi.{E}", "PRJ-KRD", None, "ada", [], False, 60),
    ("Kredi değerlendirme tablosu", "document", "Google Sheets", "KOBİ Kredi / Değerlendirme", "PRJ-KRD", None, "mert", ["can"], False, 8),
    ("Yasal bildirim takvimi", "document", "Google Calendar", "Kuzeyhan Bildirim Takvimi", "PRJ-YON", f"yonetim@{E}", "deniz", ["mert"], False, 5),
    ("Ödeme sözleşmeleri arşivi", "storage", "Google Drive", "Kuzeyhan / Ödeme / Sözleşmeler", "PRJ-ODM", None, "ece", ["mert"], False, 130),
    ("Mutabakat sunucusu", "service", "Bulut sağlayıcı", "kuzeyhan-mutabakat-01", "PRJ-WEB", f"yazilim@{E}", "ada", [], True, 100),
    ("Mutabakat betikleri kaynak deposu", "code", "GitHub", "github.com/kuzeyhan-dev/mutabakat", "PRJ-WEB", None, "ada", ["mert"], False, 20),
    ("Kredi skorlama servisi hesabı", "service", "Skorlama servisi sağlayıcısı", "KOBİ Kredi Platformu 2027", "PRJ-KRD", f"kredi@{E}", "ece", [], True, 40),
]


def reset_database() -> None:
    if not settings.is_dev:
        raise SystemExit("Sıfırlama yalnızca APP_ENV=development veya test ortamında çalışır.")
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE " + ", ".join(TABLES) + " RESTART IDENTITY CASCADE"))


def is_empty(db: Session) -> bool:
    return db.scalar(select(Organization.id).limit(1)) is None


def seed(db: Session) -> None:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    today = now.date()
    pw = hash_password(DEMO_PASSWORD)

    def at(days: float, hour: int = 10, minute: int = 0) -> datetime:
        d = now - timedelta(days=days)
        return d.replace(hour=hour, minute=minute, second=0)

    # --- Ana demo kurumu -----------------------------------------------------------------
    org = Organization(name="Kuzeyhan Finansal Hizmetler A.Ş.", slug="kuzeyhan",
                       description="Ödeme ve KOBİ kredi hizmetleri sunan finans firması (kurgusal demo kurumu).", created_at=at(400))
    db.add(org)
    db.flush()
    users: dict[str, User] = {}
    for key, name, email, role, title in PEOPLE:
        u = User(email=email, display_name=name, password_hash=pw, created_at=at(380))
        db.add(u)
        db.flush()
        users[key] = u
        db.add(RoleMembership(org_id=org.id, user_id=u.id, role=role, title=title, joined_at=at(380)))
    projects: dict[str, Project] = {}
    for code, name, desc, lead, phase in PROJECTS:
        p = Project(org_id=org.id, code=code, name=name, description=desc, lead_user_id=users[lead].id, phase=phase,
                    created_at=at(360))
        db.add(p)
        projects[code] = p
    db.flush()
    for code, kind, title, body, url, days in ENTRIES:
        lead = projects[code].lead_user_id
        db.add(ProjectEntry(org_id=org.id, project_id=projects[code].id, kind=kind, title=title, body=body, url=url,
                            due_date=today + timedelta(days=days) if days is not None else None,
                            created_by_id=lead, created_at=at(30)))

    emails: dict[str, AccountEmail] = {}
    labels = {"odeme": "Ödeme operasyonları", "yonetim": "Yönetim", "yazilim": "Yazılım ekibi",
              "duyuru": "Müşteri bilgilendirme", "kredi": "Kredi ekibi"}
    assets: list[Asset] = []
    for idx, (name, kind, platform, ident, proj, mail, primary, secondary, priv, age) in enumerate(ASSETS, 1):
        mail_id = None
        if mail:
            if mail not in emails:
                emails[mail] = AccountEmail(org_id=org.id, address=mail, label=labels.get(mail.split("@")[0], ""))
                db.add(emails[mail])
                db.flush()
            mail_id = emails[mail].id
        a = Asset(org_id=org.id, code=f"VRL-{idx:04d}", name=name, kind=kind, platform=platform, identifier=ident,
                  project_id=projects[proj].id, account_email_id=mail_id, privileged=priv,
                  last_verified_at=today - timedelta(days=age), created_at=at(350 - idx),
                  renewal_date=today + timedelta(days=RENEWALS[idx]) if idx in RENEWALS else None,
                  notes="Parola ve erişim anahtarı Devirİzi'de tutulmaz; erişim platformun kendi yönetim panelinden verilir.")
        db.add(a)
        db.flush()
        assets.append(a)
        db.add(AssetOwnership(org_id=org.id, asset_id=a.id, user_id=users[primary].id, kind="primary", valid_from=at(300)))
        for s in secondary:
            db.add(AssetOwnership(org_id=org.id, asset_id=a.id, user_id=users[s].id, kind="secondary", valid_from=at(280)))

    # Geçmiş sorumluluklar (önceki görev devirleri)
    db.add(AssetOwnership(org_id=org.id, asset_id=assets[1].id, user_id=users["deniz"].id, kind="primary",
                          valid_from=at(700), valid_until=at(300), ended_reason="Görev değişikliği (sistem öncesi kayıt)"))
    db.add(AssetOwnership(org_id=org.id, asset_id=assets[2].id, user_id=users["ece"].id, kind="primary",
                          valid_from=at(650), valid_until=at(300), ended_reason="Dijital kanallar ekibine aktarıldı (sistem öncesi kayıt)"))
    db.add(AssetOwnership(org_id=org.id, asset_id=assets[19].id, user_id=users["mert"].id, kind="secondary",
                          valid_from=at(500), valid_until=at(280), ended_reason="İkinci sorumluluktan çıkarıldı"))
    db.flush()

    def ev(when, actor, action, ttype, tid, label, detail="", handover=None, asset=None, outcome="success"):
        db.add(AuditEvent(org_id=org.id, actor_id=actor.id if actor else None,
                          actor_name=actor.display_name if actor else "Sistem", action=action, target_type=ttype,
                          target_id=tid, target_label=label, detail=detail, handover_id=handover, asset_id=asset,
                          outcome=outcome, created_at=when))

    def note(when, user, kind, title, body, h, read=False, dedupe=None):
        db.add(Notification(org_id=org.id, user_id=user.id, kind=kind, title=title, body=body, target_type="handover",
                            target_id=h.id, created_at=when, read_at=when + timedelta(hours=2) if read else None,
                            email_status="sent", dedupe_key=dedupe))

    ev(at(400), None, "system.seed", "organization", org.id, org.name,
       "Sentetik demo verisi: 6 kullanıcı, 4 proje, 30 varlık, 2 devir paketi. Gerçek hesap veya kişi verisi içermez.")

    # --- Senaryo 2: gecikmiş paket (kredi platformu dosya ve hesap devri) ------------------------
    d, ece, ada, selin, mert = users["deniz"], users["ece"], users["ada"], users["selin"], users["mert"]
    h2 = Handover(org_id=org.id, code=f"DVR-{today.year}-001", title="Kredi platformu dosya ve hesap devri",
                  description="KOBİ kredi platformunun dosya ve hesap sorumluluğu Ece Yıldız'dan Ada Yılmaz'a geçiyor.",
                  from_user_id=ece.id, to_user_id=ada.id, due_date=today - timedelta(days=5), created_by_id=d.id,
                  created_at=at(12, 9, 30), version=6)
    db.add(h2)
    db.flush()
    drive, score, form = assets[20], assets[29], assets[21]
    i_drive = HandoverItem(org_id=org.id, handover_id=h2.id, asset_id=drive.id, status="delivered")
    i_score = HandoverItem(org_id=org.id, handover_id=h2.id, asset_id=score.id, status="missing",
                            requires_auditor=True, requires_auditor_reason="Eksik bildirimi sonrası: risk puanı 80 (Yüksek)",
                            requires_auditor_since=at(7, 16, 40))
    i_form = HandoverItem(org_id=org.id, handover_id=h2.id, asset_id=form.id, status="pending")
    db.add_all([i_drive, i_score, i_form])
    db.flush()
    lbl2 = f"{h2.code} · {h2.title}"
    ev(at(12, 9, 30), d, "handover.created", "handover", h2.id, lbl2,
       f"Ece Yıldız → Ada Yılmaz; 3 varlık; son tarih {h2.due_date.strftime('%d.%m.%Y')}", handover=h2.id)
    db.add(Approval(org_id=org.id, item_id=i_drive.id, revision=1, kind="delivery", actor_id=ece.id,
                    note="Klasörün sahipliği Ada'ya aktarıldı, paylaşım listesi güncellendi.", created_at=at(9, 11, 5)))
    ev(at(9, 11, 5), ece, "item.delivered", "handover_item", i_drive.id, f"{h2.code} · {drive.name}",
       "Klasörün sahipliği Ada'ya aktarıldı, paylaşım listesi güncellendi.", h2.id, drive.id)
    db.add(Approval(org_id=org.id, item_id=i_drive.id, revision=1, kind="acceptance", actor_id=ada.id,
                    note="Klasör ve alt klasörler erişilebilir.", created_at=at(8, 14, 20)))
    ev(at(8, 14, 20), ada, "item.accepted", "handover_item", i_drive.id, f"{h2.code} · {drive.name}",
       "Klasör ve alt klasörler erişilebilir.", h2.id, drive.id)
    db.add(Approval(org_id=org.id, item_id=i_score.id, revision=1, kind="delivery", actor_id=ece.id,
                    note="Yönetici daveti Ada'ya gönderildi.", created_at=at(9, 11, 12)))
    ev(at(9, 11, 12), ece, "item.delivered", "handover_item", i_score.id, f"{h2.code} · {score.name}",
       "Yönetici daveti Ada'ya gönderildi.", h2.id, score.id)
    objection = "Skorlama servisinde eski sorumlunun yönetici yetkisi hâlâ aktif; sorgu bildirimleri onun e-postasına gidiyor."
    db.add(Approval(org_id=org.id, item_id=i_score.id, revision=1, kind="objection", actor_id=ada.id,
                    note=objection, created_at=at(7, 16, 40)))
    ev(at(7, 16, 40), ada, "item.missing", "handover_item", i_score.id, f"{h2.code} · {score.name}",
       f"Teslim Edildi → Eksik. Gerekçe: {objection}", h2.id, score.id)
    ev(at(7, 16, 40), ada, "item.auditor_required", "handover_item", i_score.id, f"{h2.code} · {score.name}",
       "Eksik bildirimi sonrası: risk puanı 80 (Yüksek)", h2.id, score.id)
    note(at(12, 9, 30), ece, "assigned", f"{h2.code} devir paketine atandınız",
         "“Kredi platformu dosya ve hesap devri”: Ece Yıldız → Ada Yılmaz. 3 varlık.", h2, read=True)
    note(at(12, 9, 30), ada, "assigned", f"{h2.code} devir paketine atandınız",
         "“Kredi platformu dosya ve hesap devri”: Ece Yıldız → Ada Yılmaz. 3 varlık.", h2, read=True)
    note(at(9, 11, 5), selin, "pending_approval", f"{drive.name} için onayınız bekleniyor",
         f"{h2.code}: Ece Yıldız teslim beyanı verdi (revizyon 1).", h2)
    note(at(7, 16, 40), ece, "missing", f"{score.name} için eksik bildirildi", f"{h2.code}: Ada Yılmaz, “{objection}”", h2)
    note(at(7, 16, 40), d, "missing", f"{score.name} için eksik bildirildi", f"{h2.code}: Ada Yılmaz, “{objection}”", h2)

    # --- Senaryo 1: ödeme sistemleri görev devri (sanal POS + kurumsal e-posta) -------------------
    h1 = Handover(org_id=org.id, code=f"DVR-{today.year}-002", title="Ödeme sistemleri müdürlüğü devri",
                  description="Ödeme sistemleri müdürlüğü Ece Yıldız'dan Mert Aydın'a geçiyor. Ödeme e-postası, sanal POS hesabı "
                              "ve Ödeme Sistemleri ve Mutabakat projesinin bilgisi devredilecek.",
                  from_user_id=ece.id, to_user_id=mert.id, due_date=today + timedelta(days=4), created_by_id=d.id,
                  created_at=at(1, 9, 15))
    db.add(h1)
    db.flush()
    mail_asset, pos = assets[0], assets[1]
    db.add(HandoverItem(org_id=org.id, handover_id=h1.id, asset_id=mail_asset.id))
    db.add(HandoverItem(org_id=org.id, handover_id=h1.id, asset_id=pos.id, requires_auditor=True,
                        requires_auditor_reason="Paket oluşturulurken risk puanı 70 (Yüksek)", requires_auditor_since=at(1, 9, 15)))
    db.add(HandoverItem(org_id=org.id, handover_id=h1.id, project_id=projects["PRJ-ODM"].id))
    ev(at(1, 9, 15), d, "handover.created", "handover", h1.id, f"{h1.code} · {h1.title}",
       f"Ece Yıldız → Mert Aydın; 2 varlık, 1 proje bilgisi; son tarih {h1.due_date.strftime('%d.%m.%Y')}", handover=h1.id)
    for u in (ece, mert):
        note(at(1, 9, 15), u, "assigned", f"{h1.code} devir paketine atandınız",
             f"“{h1.title}”: Ece Yıldız → Mert Aydın. 2 varlık, 1 proje bilgisi, son tarih "
             f"{h1.due_date.strftime('%d.%m.%Y')}.", h1)

    # --- İkinci test kurumu (yetki izolasyonu için) -----------------------------------------
    org2 = Organization(name="Lodos Sigorta Aracılık Ltd. Şti.", slug="lodos",
                        description="Yetki izolasyonu testleri için ayrı sentetik kurum.", created_at=at(200))
    db.add(org2)
    db.flush()
    zeynep = User(email="zeynep@lodos.example", display_name="Zeynep Koç", password_hash=pw, created_at=at(200))
    baran = User(email="baran@lodos.example", display_name="Baran Şahin", password_hash=pw, created_at=at(200))
    db.add_all([zeynep, baran])
    db.flush()
    db.add(RoleMembership(org_id=org2.id, user_id=zeynep.id, role="admin", title="Genel müdür"))
    db.add(RoleMembership(org_id=org2.id, user_id=baran.id, role="member", title="Poliçe operasyonları uzmanı"))
    # Selin iki kurumda BT sorumlusu: kurum seçici ve oturum bazlı kurum kapsamı bununla gösterilir
    db.add(RoleMembership(org_id=org2.id, user_id=selin.id, role="it", title="Dış BT desteği"))
    p2 = Project(org_id=org2.id, code="PRJ-POL", name="Poliçe yönetim sistemi", description="Poliçe ve yenileme takibi yazılımı.",
                 lead_user_id=zeynep.id)
    db.add(p2)
    db.flush()
    a2 = []
    for i, (name, kind, priv) in enumerate([("Poliçe sistemi GitHub organizasyonu", "code", True),
                                            ("Poliçe belgeleri klasörü", "storage", False),
                                            ("Operasyon e-posta hesabı", "email", True)], 1):
        a = Asset(org_id=org2.id, code=f"VRL-{i:04d}", name=name, kind=kind, project_id=p2.id, privileged=priv,
                  last_verified_at=today - timedelta(days=10), platform="", identifier="")
        db.add(a)
        db.flush()
        a2.append(a)
        db.add(AssetOwnership(org_id=org2.id, asset_id=a.id, user_id=zeynep.id, kind="primary"))
    h3 = Handover(org_id=org2.id, code=f"DVR-{today.year}-001", title="Yazılım sorumluluğu devri",
                  from_user_id=zeynep.id, to_user_id=baran.id, due_date=today + timedelta(days=10), created_by_id=zeynep.id)
    db.add(h3)
    db.flush()
    db.add(HandoverItem(org_id=org2.id, handover_id=h3.id, asset_id=a2[0].id))
    db.add(AuditEvent(org_id=org2.id, actor_id=zeynep.id, actor_name=zeynep.display_name, action="handover.created",
                      target_type="handover", target_id=h3.id, target_label=f"{h3.code} · {h3.title}", handover_id=h3.id))
    db.commit()


def add_personal_login(db: Session) -> None:
    """Geliştiricinin kısa giriş hesabı. seed() dışında tutulur; testlerin sabit üye listesi değişmez."""
    if not settings.is_dev or db.scalar(select(User.id).where(User.email == PERSONAL_EMAIL)):
        return
    org = db.scalar(select(Organization).where(Organization.slug == "kuzeyhan"))
    if org is None:
        return
    user = User(email=PERSONAL_EMAIL, display_name="Enes", password_hash=hash_password(PERSONAL_PASSWORD))
    db.add(user)
    db.flush()
    db.add(RoleMembership(org_id=org.id, user_id=user.id, role="admin", title="Kurum yöneticisi"))
    db.commit()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Devirİzi demo verisi")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--reset", action="store_true", help="Tüm veriyi silip demo verisini yeniden yükler (yalnız geliştirme)")
    group.add_argument("--if-empty", action="store_true", help="Veritabanı boşsa demo verisini yükler")
    args = parser.parse_args(argv)
    if args.reset:
        reset_database()
        with SessionLocal() as db:
            seed(db)
            add_personal_login(db)
        print("Demo verisi sıfırlandı ve yeniden yüklendi.")
        return 0
    with SessionLocal() as db:
        if not is_empty(db):
            print("Veritabanında veri var; seed atlandı.")
            return 0
        if not settings.is_dev:
            print("Üretim ortamında demo verisi yüklenmez.")
            return 0
        seed(db)
        add_personal_login(db)
    print("Demo verisi yüklendi.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
