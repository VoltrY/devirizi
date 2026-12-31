"""Testler gerçek PostgreSQL üzerinde çalışır (TEST_DATABASE_URL).

Her test temiz bir demo veri setiyle başlar: tablolar TRUNCATE edilir ve seed yeniden yüklenir.
"""
from __future__ import annotations

import os

os.environ["APP_ENV"] = "test"
_TEST_URL = os.environ.get("TEST_DATABASE_URL", "")
# Testler her seferinde tabloları siler: yalnız adı _test ile biten veritabanına bağlanılır
if not _TEST_URL or not _TEST_URL.rsplit("/", 1)[-1].endswith("_test"):
    raise SystemExit("TEST_DATABASE_URL adı _test ile biten bir PostgreSQL veritabanını göstermelidir.")
os.environ["DATABASE_URL"] = _TEST_URL
os.environ.setdefault("OUTBOX_DIR", "/tmp/devirizi-test-outbox")

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ensure_database() -> None:
    url = make_url(os.environ["DATABASE_URL"])
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(text("select 1 from pg_database where datname=:n"), {"n": url.database}).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin.dispose()


@pytest.fixture(scope="session", autouse=True)
def migrated():
    _ensure_database()
    cfg = Config(os.path.join(BACKEND, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND, "alembic"))
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def fresh(migrated):
    from app import seed
    from app.db import SessionLocal

    seed.reset_database()
    with SessionLocal() as db:
        seed.seed(db)
    yield


class Api:
    """Bir kullanıcı adına oturum açan, CSRF başlığını otomatik ekleyen istemci."""

    def __init__(self, email: str | None = None, password: str = "Demo1234!", raise_server_exceptions: bool = True):
        from app.main import app

        self.c = TestClient(app, raise_server_exceptions=raise_server_exceptions)
        self.email = email
        if email:
            r = self.c.post("/api/auth/login", json={"email": email, "password": password})
            assert r.status_code == 200, r.text
            self.me = r.json()

    @property
    def csrf(self) -> dict:
        tok = self.c.cookies.get("devirizi_csrf")
        return {"x-csrf-token": tok} if tok else {}

    def get(self, url, **kw):
        return self.c.get("/api" + url, **kw)

    def post(self, url, json=None, csrf=True, **kw):
        return self.c.post("/api" + url, json=json, headers=self.csrf if csrf else {}, **kw)

    def patch(self, url, json=None, csrf=True, **kw):
        return self.c.patch("/api" + url, json=json, headers=self.csrf if csrf else {}, **kw)

    def delete(self, url, csrf=True, **kw):
        return self.c.delete("/api" + url, headers=self.csrf if csrf else {}, **kw)

    def act(self, hid: int, item_id: int, action: str, note: str = ""):
        return self.post(f"/handovers/{hid}/items/{item_id}/actions", {"action": action, "note": note})


EMAILS = {
    "admin": "deniz@kuzeyhan.example",
    "old": "ece@kuzeyhan.example",
    "new": "mert@kuzeyhan.example",
    "it": "selin@kuzeyhan.example",
    "auditor": "can@kuzeyhan.example",
    "manager": "ada@kuzeyhan.example",
    "other": "zeynep@lodos.example",
    "other_member": "baran@lodos.example",
}


@pytest.fixture
def login():
    cache: dict[str, Api] = {}

    def _login(who: str) -> Api:
        if who not in cache:
            cache[who] = Api(EMAILS.get(who, who))
        return cache[who]

    return _login


@pytest.fixture
def anon():
    return Api()


@pytest.fixture
def ids():
    """Seed'deki sabit kimlikler (her test RESTART IDENTITY ile başlar)."""
    from app.db import SessionLocal
    from app.models import Asset, Handover, HandoverItem, Project, User
    from sqlalchemy import select

    with SessionLocal() as db:
        users = {u.email: u.id for u in db.scalars(select(User))}
        h = {h.title: h for h in db.scalars(select(Handover))}
        main = h["Ödeme sistemleri müdürlüğü devri"]
        late = h["Kredi platformu dosya ve hesap devri"]
        other = h["Yazılım sorumluluğu devri"]
        db_items = db.scalars(select(HandoverItem)).all()
        items = {(i.handover_id, i.asset.name): i.id for i in db_items if i.asset}
        assets = {(a.org_id, a.name): a.id for a in db.scalars(select(Asset))}
        projects = {(p.org_id, p.code): p.id for p in db.scalars(select(Project))}
    return {
        "users": {k: users[v] for k, v in EMAILS.items()},
        "main": main.id,
        "late": late.id,
        "other": other.id,
        "mail_item": items[(main.id, "Ödeme operasyonları e-posta hesabı")],
        "pos_item": items[(main.id, "Sanal POS yönetici hesabı")],
        "late_drive_item": items[(late.id, "Kredi platformu Drive klasörü")],
        "late_score_item": items[(late.id, "Kredi skorlama servisi hesabı")],
        "late_form_item": items[(late.id, "KOBİ kredi ön başvuru formu")],
        "project_item": next(i.id for i in db_items if i.handover_id == main.id and i.project_id),
        "other_item": items[(other.id, "Poliçe sistemi GitHub organizasyonu")],
        "mail_asset": assets[(1, "Ödeme operasyonları e-posta hesabı")],
        "pos_asset": assets[(1, "Sanal POS yönetici hesabı")],
        "github_asset": assets[(1, "GitHub organizasyonu kuzeyhan-dev")],
        "domain_asset": assets[(1, "Web alan adı kuzeyhan.example")],
        "tutanak_asset": assets[(1, "Yönetim kurulu toplantı tutanakları")],
        "other_asset": assets[(2, "Poliçe sistemi GitHub organizasyonu")],
        "project_web": projects[(1, "PRJ-WEB")],
        "project_odm": projects[(1, "PRJ-ODM")],
        "project_krd": projects[(1, "PRJ-KRD")],
        "project_other": projects[(2, "PRJ-POL")],
    }


def primary_owner(asset_id: int) -> int | None:
    from app.db import SessionLocal
    from app.services.handover import primary_owner_id

    with SessionLocal() as db:
        return primary_owner_id(db, asset_id)


def audit_count(**filters) -> int:
    from app.db import SessionLocal
    from app.models import AuditEvent
    from sqlalchemy import func, select

    with SessionLocal() as db:
        stmt = select(func.count()).select_from(AuditEvent)
        for k, v in filters.items():
            stmt = stmt.where(getattr(AuditEvent, k) == v)
        return db.scalar(stmt)


def complete_main(login, ids, *, auditor=True, project=True):
    """Ana senaryoyu kapanışa hazır hale getirir."""
    old, new, it, aud = login("old"), login("new"), login("it"), login("auditor")
    for item in (ids["mail_item"], ids["pos_item"]):
        assert old.act(ids["main"], item, "deliver").status_code == 200
        assert new.act(ids["main"], item, "accept").status_code == 200
        assert it.act(ids["main"], item, "it_removal").status_code == 200
    if auditor:
        assert aud.act(ids["main"], ids["pos_item"], "auditor").status_code == 200
    if project:
        assert old.act(ids["main"], ids["project_item"], "deliver", "Güncel proje bilgisi").status_code == 200
        assert new.act(ids["main"], ids["project_item"], "accept").status_code == 200


def db_value(sql: str, **params):
    from app.db import engine
    from sqlalchemy import text

    with engine.connect() as conn:
        return conn.execute(text(sql), params).scalar()
