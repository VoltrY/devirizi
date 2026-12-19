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

TABLES = [
    "approvals", "handover_items", "asset_ownerships", "project_entries", "notifications", "audit_events",
    "sessions", "handovers", "assets", "account_emails", "projects", "role_memberships", "users", "organizations",
]

# (anahtar, ad, e-posta, rol, unvan)
PEOPLE = [
    ("deniz", "Deniz Kaya", "deniz@kkyt.example", "admin", "Yönetim kurulu sekreteri"),
    ("ece", "Ece Yıldız", "ece@kkyt.example", "member", "2025–2026 dönem başkanı"),
    ("mert", "Mert Aydın", "mert@kkyt.example", "member", "2026–2027 dönem başkanı"),
    ("selin", "Selin Aras", "selin@kkyt.example", "it", "BT sorumlusu"),
    ("can", "Can Erdem", "can@kkyt.example", "auditor", "Akademik danışman"),
    ("ada", "Ada Yılmaz", "ada@kkyt.example", "manager", "Web ve etkinlik ekibi lideri"),
]

# (kod, ad, açıklama, sorumlu, aşama)
PROJECTS = [
    ("PRJ-YON", "Topluluk Yönetimi", "Yönetim kurulu belgeleri, resmi yazışmalar, üyelik ve dönem devri süreçleri.", "deniz", "live"),
    ("PRJ-WEB", "kkyt.example Web Sitesi", "Topluluk web sitesi, alan adı, barındırma ve yazılım altyapısı.", "ada", "development"),
    ("PRJ-ETK", "Bahar Hackathonu 2027", "48 saatlik öğrenci hackathonu: kayıt, sponsorluk, jüri ve etkinlik dosyaları.", "ece", "planning"),
    ("PRJ-ILT", "İletişim ve Sosyal Medya", "Sosyal medya hesapları, duyuru listeleri ve görsel kimlik arşivi.", "ece", "live"),
]

# (proje, tür, başlık, açıklama, bağlantı, bugünden gün farkı)
ENTRIES = [
    ("PRJ-ILT", "task", "Bahar dönemi içerik takvimini hazırla", "Ocak-Mayıs paylaşım planı; etkinlik duyuruları dahil.", "", None),
    ("PRJ-ILT", "task", "Instagram için iki adımlı doğrulamayı yeni başkanın telefonuna taşı", "", "", None),
    ("PRJ-ILT", "decision", "Sosyal medya hesaplarında yalnız kurumsal e-posta kullanılacak",
     "Kişisel e-postayla açılmış hesaplar dönem sonunda erişim sorununa yol açtı. 14.10.2026 yönetim kurulu kararı.", "", None),
    ("PRJ-ILT", "decision", "Sponsor paylaşımları yönetim kurulu onayından sonra yayımlanır", "", "", None),
    ("PRJ-ILT", "deadline", "Bahar dönemi tanıtım kampanyası başlangıcı", "", "", 21),
    ("PRJ-ILT", "link", "Görsel kimlik kılavuzu", "", "https://drive.kkyt.example/tasarim/kimlik-kilavuzu", None),
    ("PRJ-ILT", "link", "Hesap ve şifre politikası (parolalar burada değil, kurumsal parola yöneticisinde)", "",
     "https://drive.kkyt.example/yonetim/hesap-politikasi", None),
    ("PRJ-ETK", "task", "Sponsor sözleşmelerini imzalat", "Üç sponsorla görüşme sürüyor.", "", None),
    ("PRJ-ETK", "task", "Jüri listesini kesinleştir", "", "", None),
    ("PRJ-ETK", "decision", "Kayıtlar bilet platformu üzerinden alınacak", "Form ile kayıt geçen yıl mükerrer kayıt üretti.", "", None),
    ("PRJ-ETK", "deadline", "Hackathon kayıtlarının açılması", "", "", 30),
    ("PRJ-ETK", "deadline", "Etkinlik tarihi", "", "", 95),
    ("PRJ-ETK", "link", "Sponsorluk dosyası", "", "https://drive.kkyt.example/sponsorluk/2027", None),
    ("PRJ-WEB", "task", "Etkinlik sayfası şablonunu tamamla", "", "", None),
    ("PRJ-WEB", "decision", "Site statik olarak barındırılacak", "Sunucu bakımı için gönüllü bulunamıyor.", "", None),
    ("PRJ-WEB", "deadline", "Alan adı yenileme", "", "", 40),
    ("PRJ-WEB", "link", "Kaynak deposu", "", "https://github.com/kkyt-dev/web", None),
    ("PRJ-YON", "task", "Yeni dönem üye listesini güncelle", "", "", None),
    ("PRJ-YON", "decision", "Dönem devri Aralık ayının ilk haftasında yapılır", "", "", None),
    ("PRJ-YON", "link", "Topluluk tüzüğü", "", "https://drive.kkyt.example/yonetim/tuzuk", None),
]

# Yenileme tarihi olan varlıklar: varlık sırası (1'den) -> bugünden gün farkı
RENEWALS = {4: 40, 10: 75, 12: 40, 24: 40, 28: 120, 30: 60}

E = "kkyt.example"
# (ad, tür, platform, tanımlayıcı, proje, hesap e-postası, birincil, ikinciller, ayrıcalıklı, doğrulama yaşı (gün))
ASSETS = [
    ("Topluluk kurumsal e-posta hesabı", "email", "Google Workspace", f"iletisim@{E}", "PRJ-YON", f"iletisim@{E}", "ece", ["deniz"], True, 20),
    ("Instagram hesabı @kkyt.official", "social", "Instagram", "instagram.com/kkyt.official", "PRJ-ILT", f"iletisim@{E}", "ece", [], True, 120),
    ("GitHub organizasyonu kkyt-dev", "code", "GitHub", "github.com/kkyt-dev", "PRJ-WEB", f"yazilim@{E}", "ada", ["deniz"], True, 30),
    ("Web alan adı kkyt.example", "domain", "Alan adı kayıt firması", E, "PRJ-WEB", f"yonetim@{E}", "ece", [], True, 200),
    ("Yönetim Drive klasörü", "storage", "Google Drive", "KKYT / Yönetim", "PRJ-YON", f"yonetim@{E}", "ece", ["deniz"], False, 40),
    ("Yönetim kurulu toplantı tutanakları", "document", "Google Docs", "KKYT / Yönetim / Tutanaklar", "PRJ-YON", f"yonetim@{E}", "deniz", ["ece"], False, 15),
    ("Üyelik başvuru formu", "document", "Google Forms", "Üyelik başvurusu 2026–2027", "PRJ-YON", f"iletisim@{E}", "ece", ["mert"], False, 60),
    ("Topluluk tüzüğü ve yönergeler", "document", "Google Docs", "KKYT / Yönetim / Tüzük", "PRJ-YON", None, "deniz", [], False, 100),
    ("Sponsor iletişim klasörü", "storage", "Google Drive", "KKYT / Sponsorluk", "PRJ-ETK", f"yonetim@{E}", "ece", [], False, 95),
    ("Web sitesi barındırma paneli", "service", "Statik site barındırma", "kkyt-web (üretim)", "PRJ-WEB", f"yazilim@{E}", "ada", ["deniz"], True, 25),
    ("Web sitesi kaynak deposu", "code", "GitHub", "github.com/kkyt-dev/web", "PRJ-WEB", None, "ada", ["mert"], False, 10),
    ("DNS yönetim paneli", "service", "DNS sağlayıcısı", f"{E} bölgesi", "PRJ-WEB", f"yonetim@{E}", "ada", [], True, 150),
    ("Web analitiği hesabı", "service", "Gizlilik odaklı analitik", E, "PRJ-WEB", f"yazilim@{E}", "ada", ["deniz"], False, 45),
    ("Duyuru e-posta listesi", "email", "Google Groups", f"duyuru@{E}", "PRJ-ILT", f"duyuru@{E}", "ece", ["mert"], False, 30),
    ("LinkedIn kurum sayfası", "social", "LinkedIn", "linkedin.com/company/kkyt", "PRJ-ILT", f"iletisim@{E}", "ece", ["mert"], True, 50),
    ("X hesabı @kkyt_topluluk", "social", "X", "x.com/kkyt_topluluk", "PRJ-ILT", f"iletisim@{E}", "ece", [], True, 70),
    ("YouTube kanalı", "social", "YouTube", "youtube.com/@kkyt", "PRJ-ILT", f"iletisim@{E}", "mert", ["ece"], True, 20),
    ("Kurumsal kimlik ve logo arşivi", "storage", "Google Drive", "KKYT / Tasarım", "PRJ-ILT", None, "mert", ["ada"], False, 12),
    ("Tasarım ekibi çalışma alanı", "service", "Çevrim içi tasarım aracı", "KKYT Tasarım Ekibi", "PRJ-ILT", f"iletisim@{E}", "mert", [], False, 33),
    ("Discord topluluk sunucusu", "social", "Discord", "KKYT Topluluk", "PRJ-ILT", None, "ece", ["ada"], True, 15),
    ("Hackathon Drive klasörü", "storage", "Google Drive", "Bahar Hackathonu 2027", "PRJ-ETK", f"hackathon@{E}", "ece", [], False, 35),
    ("Hackathon kayıt formu", "document", "Google Forms", "Hackathon katılım formu", "PRJ-ETK", f"hackathon@{E}", "ece", [], False, 92),
    ("Hackathon e-posta hesabı", "email", "Google Workspace", f"hackathon@{E}", "PRJ-ETK", f"hackathon@{E}", "mert", ["deniz"], True, 10),
    ("Hackathon alt alan adı", "domain", "DNS kaydı", f"hackathon.{E}", "PRJ-ETK", None, "ada", [], False, 60),
    ("Jüri değerlendirme tablosu", "document", "Google Sheets", "Hackathon 2027 / Jüri", "PRJ-ETK", None, "mert", ["can"], False, 8),
    ("Etkinlik takvimi", "document", "Google Calendar", "KKYT Etkinlikleri", "PRJ-YON", f"iletisim@{E}", "deniz", ["mert"], False, 5),
    ("Etkinlik fotoğraf arşivi", "storage", "Google Drive", "KKYT / Fotoğraflar", "PRJ-ILT", None, "ece", ["mert"], False, 130),
    ("Topluluk sanal sunucusu", "service", "Bulut sağlayıcı", "kkyt-bot-01", "PRJ-WEB", f"yazilim@{E}", "ada", [], True, 100),
    ("Discord bot kaynak deposu", "code", "GitHub", "github.com/kkyt-dev/bot", "PRJ-WEB", None, "ada", ["mert"], False, 20),
    ("Etkinlik bilet sistemi hesabı", "service", "Etkinlik bilet platformu", "Bahar Hackathonu 2027", "PRJ-ETK", f"hackathon@{E}", "ece", [], True, 40),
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
    org = Organization(name="Kuzey Kampüs Yazılım Topluluğu", slug="kkyt",
                       description="Üniversite öğrenci teknoloji topluluğu (sentetik demo kurumu).", created_at=at(400))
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
    labels = {"iletisim": "Genel iletişim", "yonetim": "Yönetim kurulu", "yazilim": "Yazılım ekibi",
              "duyuru": "Duyuru listesi", "hackathon": "Hackathon ekibi"}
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

    # Geçmiş sorumluluklar (önceki dönem devirleri)
    db.add(AssetOwnership(org_id=org.id, asset_id=assets[1].id, user_id=users["deniz"].id, kind="primary",
                          valid_from=at(700), valid_until=at(300), ended_reason="2024–2025 dönem devri (sistem öncesi kayıt)"))
    db.add(AssetOwnership(org_id=org.id, asset_id=assets[2].id, user_id=users["ece"].id, kind="primary",
                          valid_from=at(650), valid_until=at(300), ended_reason="Web ekibine aktarıldı (sistem öncesi kayıt)"))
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

    # --- Senaryo 2: gecikmiş paket (Hackathon dosya ve hesap devri) ------------------------
    d, ece, ada, selin, mert = users["deniz"], users["ece"], users["ada"], users["selin"], users["mert"]
    h2 = Handover(org_id=org.id, code=f"DVR-{today.year}-001", title="Bahar Hackathonu dosya ve hesap devri",
                  description="Hackathon organizasyon sorumluluğu Ece Yıldız'dan Ada Yılmaz'a geçiyor.",
                  from_user_id=ece.id, to_user_id=ada.id, due_date=today - timedelta(days=5), created_by_id=d.id,
                  created_at=at(12, 9, 30), version=6)
    db.add(h2)
    db.flush()
    drive, ticket, form = assets[20], assets[29], assets[21]
    i_drive = HandoverItem(org_id=org.id, handover_id=h2.id, asset_id=drive.id, status="delivered")
    i_ticket = HandoverItem(org_id=org.id, handover_id=h2.id, asset_id=ticket.id, status="missing",
                            requires_auditor=True, requires_auditor_reason="Eksik bildirimi sonrası: risk puanı 80 (Yüksek)",
                            requires_auditor_since=at(7, 16, 40))
    i_form = HandoverItem(org_id=org.id, handover_id=h2.id, asset_id=form.id, status="pending")
    db.add_all([i_drive, i_ticket, i_form])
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
    db.add(Approval(org_id=org.id, item_id=i_ticket.id, revision=1, kind="delivery", actor_id=ece.id,
                    note="Yönetici daveti Ada'ya gönderildi.", created_at=at(9, 11, 12)))
    ev(at(9, 11, 12), ece, "item.delivered", "handover_item", i_ticket.id, f"{h2.code} · {ticket.name}",
       "Yönetici daveti Ada'ya gönderildi.", h2.id, ticket.id)
    objection = "Bilet platformunda eski başkanın yönetici yetkisi hâlâ aktif; sipariş bildirimleri onun e-postasına gidiyor."
    db.add(Approval(org_id=org.id, item_id=i_ticket.id, revision=1, kind="objection", actor_id=ada.id,
                    note=objection, created_at=at(7, 16, 40)))
    ev(at(7, 16, 40), ada, "item.missing", "handover_item", i_ticket.id, f"{h2.code} · {ticket.name}",
       f"Teslim Edildi → Eksik. Gerekçe: {objection}", h2.id, ticket.id)
    ev(at(7, 16, 40), ada, "item.auditor_required", "handover_item", i_ticket.id, f"{h2.code} · {ticket.name}",
       "Eksik bildirimi sonrası: risk puanı 80 (Yüksek)", h2.id, ticket.id)
    note(at(12, 9, 30), ece, "assigned", f"{h2.code} devir paketine atandınız",
         "“Bahar Hackathonu dosya ve hesap devri”: Ece Yıldız → Ada Yılmaz. 3 varlık.", h2, read=True)
    note(at(12, 9, 30), ada, "assigned", f"{h2.code} devir paketine atandınız",
         "“Bahar Hackathonu dosya ve hesap devri”: Ece Yıldız → Ada Yılmaz. 3 varlık.", h2, read=True)
    note(at(9, 11, 5), selin, "pending_approval", f"{drive.name} için onayınız bekleniyor",
         f"{h2.code}: Ece Yıldız teslim beyanı verdi (revizyon 1).", h2)
    note(at(7, 16, 40), ece, "missing", f"{ticket.name} için eksik bildirildi", f"{h2.code}: Ada Yılmaz, “{objection}”", h2)
    note(at(7, 16, 40), d, "missing", f"{ticket.name} için eksik bildirildi", f"{h2.code}: Ada Yılmaz, “{objection}”", h2)

    # --- Senaryo 1: yönetim dönemi devri (Instagram + kurumsal e-posta) -------------------
    h1 = Handover(org_id=org.id, code=f"DVR-{today.year}-002", title="2026–2027 yönetim dönemi devri",
                  description="Dönem başkanlığı Ece Yıldız'dan Mert Aydın'a geçiyor. Kurumsal e-posta, Instagram hesabı "
                              "ve İletişim ve Sosyal Medya projesinin bilgisi devredilecek.",
                  from_user_id=ece.id, to_user_id=mert.id, due_date=today + timedelta(days=4), created_by_id=d.id,
                  created_at=at(1, 9, 15))
    db.add(h1)
    db.flush()
    mail_asset, insta = assets[0], assets[1]
    db.add(HandoverItem(org_id=org.id, handover_id=h1.id, asset_id=mail_asset.id))
    db.add(HandoverItem(org_id=org.id, handover_id=h1.id, asset_id=insta.id, requires_auditor=True,
                        requires_auditor_reason="Paket oluşturulurken risk puanı 70 (Yüksek)", requires_auditor_since=at(1, 9, 15)))
    db.add(HandoverItem(org_id=org.id, handover_id=h1.id, project_id=projects["PRJ-ILT"].id))
    ev(at(1, 9, 15), d, "handover.created", "handover", h1.id, f"{h1.code} · {h1.title}",
       f"Ece Yıldız → Mert Aydın; 2 varlık, 1 proje bilgisi; son tarih {h1.due_date.strftime('%d.%m.%Y')}", handover=h1.id)
    for u in (ece, mert):
        note(at(1, 9, 15), u, "assigned", f"{h1.code} devir paketine atandınız",
             f"“{h1.title}”: Ece Yıldız → Mert Aydın. 2 varlık, 1 proje bilgisi, son tarih "
             f"{h1.due_date.strftime('%d.%m.%Y')}.", h1)

    # --- İkinci test kurumu (yetki izolasyonu için) -----------------------------------------
    org2 = Organization(name="Doğu Yakası Robotik Ekibi", slug="dyre",
                        description="Yetki izolasyonu testleri için ayrı sentetik kurum.", created_at=at(200))
    db.add(org2)
    db.flush()
    zeynep = User(email="zeynep@dyre.example", display_name="Zeynep Koç", password_hash=pw, created_at=at(200))
    baran = User(email="baran@dyre.example", display_name="Baran Şahin", password_hash=pw, created_at=at(200))
    db.add_all([zeynep, baran])
    db.flush()
    db.add(RoleMembership(org_id=org2.id, user_id=zeynep.id, role="admin", title="Takım kaptanı"))
    db.add(RoleMembership(org_id=org2.id, user_id=baran.id, role="member", title="Yazılım sorumlusu"))
    # Selin iki kurumda BT sorumlusu: kurum seçici ve oturum bazlı kurum kapsamı bununla gösterilir
    db.add(RoleMembership(org_id=org2.id, user_id=selin.id, role="it", title="Dış BT desteği"))
    p2 = Project(org_id=org2.id, code="PRJ-ROB", name="Robot kol prototipi", description="Yarışma robotu yazılımı.",
                 lead_user_id=zeynep.id)
    db.add(p2)
    db.flush()
    a2 = []
    for i, (name, kind, priv) in enumerate([("Robotik GitHub organizasyonu", "code", True),
                                            ("Yarışma belgeleri klasörü", "storage", False),
                                            ("Ekip e-posta hesabı", "email", True)], 1):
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
    print("Demo verisi yüklendi.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
