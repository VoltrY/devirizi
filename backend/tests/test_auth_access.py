"""T-01 / K-02, K-05, K-08: oturum, kurum izolasyonu ve 20 negatif yetki denemesi."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from conftest import Api, audit_count, db_value


def db_state() -> tuple:
    """Yetkisiz denemenin yan etkisini yakalamak için kritik tabloların özeti."""
    return (
        db_value("select count(*) from approvals"),
        db_value("select count(*) from asset_ownerships"),
        db_value("select count(*) from handovers where status = 'closed'"),
        db_value("select string_agg(role || active::text, ',' order by id) from role_memberships"),
        db_value("select md5(string_agg(name || coalesce(renewal_date::text, ''), ',' order by id)) from assets"),
        db_value("select md5(string_agg(name || phase, ',' order by id)) from projects"),
        db_value("select count(*) from project_entries"),
        db_value("select count(*) from handovers"),
    )


def test_login_sets_httponly_session_and_returns_profile(anon):
    r = anon.post("/auth/login", {"email": "deniz@kuzeyhan.example", "password": "Demo1234!"}, csrf=False)
    assert r.status_code == 200
    body = r.json()
    assert body["role"] == "admin" and body["org"]["name"] == "Kuzeyhan Finansal Hizmetler A.Ş."
    session = next(c for c in r.headers.get_list("set-cookie") if c.startswith("devirizi_session="))
    assert "httponly" in session.lower() and "samesite=lax" in session.lower()
    assert "password" not in r.text.lower()


def test_wrong_password_is_401_and_audited(anon):
    before = audit_count(action="auth.login_failed")
    r = anon.post("/auth/login", {"email": "deniz@kuzeyhan.example", "password": "yanlis-parola"}, csrf=False)
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "invalid_credentials"
    assert audit_count(action="auth.login_failed") == before + 1


def test_logout_revokes_session(login):
    api = login("admin")
    old_cookie = api.c.cookies.get("devirizi_session")
    assert api.post("/auth/logout").status_code == 200
    replay = Api()
    replay.c.cookies.set("devirizi_session", old_cookie)
    assert replay.get("/auth/me").status_code == 401


def test_expired_session_is_rejected(login):
    from app.db import engine
    from sqlalchemy import text

    api = login("admin")
    with engine.begin() as conn:
        conn.execute(text("update sessions set expires_at = now() - interval '1 minute'"))
    assert api.get("/dashboard").status_code == 401


def test_session_length_is_capped_at_eight_hours(monkeypatch):
    from app.config import Settings

    monkeypatch.setenv("SESSION_HOURS", "72")
    assert Settings().session_hours == 8
    api = Api("deniz@kuzeyhan.example")
    expires = datetime.fromisoformat(api.me["session_expires_at"])
    created = datetime.fromisoformat(db_value("select max(created_at)::text from sessions").replace(" ", "T"))
    assert expires - created <= timedelta(hours=8, seconds=5)


def test_passwords_are_argon2id_hashes():
    hashes = db_value("select string_agg(password_hash, '|') from users").split("|")
    assert all(h.startswith("$argon2id$") for h in hashes)


def test_deactivated_member_loses_access_immediately(login, ids):
    member = login("new")
    admin = login("admin")
    r = admin.patch(f"/members/{ids['users']['new']}", {"active": False})
    assert r.status_code == 200
    assert member.get("/dashboard").status_code == 401
    relogin = Api()
    r = relogin.post("/auth/login", {"email": "mert@kuzeyhan.example", "password": "Demo1234!"}, csrf=False)
    assert r.status_code == 403


def test_admin_cannot_demote_or_deactivate_self(login, ids):
    admin = login("admin")
    assert admin.patch(f"/members/{ids['users']['admin']}", {"role": "member"}).status_code == 422
    assert admin.patch(f"/members/{ids['users']['admin']}", {"active": False}).status_code == 422
    assert db_value("select count(*) from role_memberships where org_id = 1 and role = 'admin' and active") == 1


def test_role_change_takes_effect_on_next_request(login, ids):
    it = login("it")
    assert it.get("/audit").status_code == 403
    login("admin").patch(f"/members/{ids['users']['it']}", {"role": "auditor"})
    assert it.get("/audit").status_code == 200


# --- 20 negatif yetki denemesi (K-02 hedefi 0/20 izin dışı sonuç) ------------------------

def _attempts(ids):
    main, pos, mail = ids["main"], ids["pos_asset"], ids["mail_item"]
    return [
        ("anonim varlık listesi", None, "get", "/assets", None, 401),
        ("anonim paket oluşturma", None, "post", "/handovers", {"title": "x"}, 401),
        ("başka kurum paket okuma", "other", "get", f"/handovers/{main}", None, 404),
        ("başka kurum varlık okuma", "other", "get", f"/assets/{pos}", None, 404),
        ("başka kurum varlık düzenleme", "other", "patch", f"/assets/{pos}", {"name": "Ele geçirildi"}, 404),
        ("başka kurum paket kapatma", "other", "post", f"/handovers/{main}/close", None, 404),
        ("başka kurum PDF", "other", "get", f"/handovers/{main}/report", None, 404),
        ("başka kurum proje bilgisi ekleme", "other", "post", f"/projects/{ids['project_odm']}/entries",
         {"kind": "task", "title": "Sızma"}, 404),
        ("ekip üyesi varlık ekleme", "new", "post", "/assets",
         {"name": "Yeni", "kind": "email", "project_id": ids["project_web"], "primary_owner_id": ids["users"]["new"]}, 403),
        ("ekip üyesi paket oluşturma", "new", "post", "/handovers",
         {"title": "Deneme", "from_user_id": ids["users"]["old"], "to_user_id": ids["users"]["new"],
          "due_date": "2099-01-01", "asset_ids": [pos]}, 403),
        ("ekip üyesi rol atama", "new", "patch", f"/members/{ids['users']['new']}", {"role": "admin"}, 403),
        ("BT denetim geçmişi", "it", "get", "/audit", None, 403),
        ("devralan PDF", "new", "get", f"/handovers/{main}/report", None, 403),
        ("devralan teslim beyanı", "new", "post", f"/handovers/{main}/items/{mail}/actions", {"action": "deliver"}, 403),
        ("BT devralan kabulü", "it", "post", f"/handovers/{main}/items/{mail}/actions", {"action": "accept"}, 403),
        ("denetçi BT onayı", "auditor", "post", f"/handovers/{main}/items/{mail}/actions", {"action": "it_removal"}, 403),
        ("proje yöneticisi kapanış", "manager", "post", f"/handovers/{main}/close", None, 403),
        ("ekip üyesi başkasının varlığı", "new", "get", f"/assets/{ids['github_asset']}", None, 404),
        ("ekip üyesi başkasının kişi görünümü", "new", "get", f"/members/{ids['users']['admin']}", None, 403),
        ("sorumlu olmayan proje düzenleme", "new", "patch", f"/projects/{ids['project_odm']}", {"phase": "closing"}, 403),
    ]


def test_twenty_unauthorized_attempts_change_and_leak_nothing(login, ids, anon):
    attempts = _attempts(ids)
    assert len(attempts) == 20
    before = db_state()
    failures = []
    for name, who, method, url, body, expected in attempts:
        api = anon if who is None else login(who)
        r = api.get(url) if method == "get" else getattr(api, method)(url, body)
        leaked = who == "other" and ("kuzeyhan" in r.text.lower() or "Sanal POS" in r.text)
        if r.status_code != expected or leaked:
            failures.append((name, r.status_code, r.text[:120]))
    assert failures == []
    assert db_state() == before


def test_csrf_missing_or_wrong_token_is_rejected(login, ids):
    admin = login("admin")
    before = db_state()
    r = admin.patch(f"/assets/{ids['pos_asset']}", {"name": "CSRF yok"}, csrf=False)
    assert r.status_code == 403 and r.json()["error"]["code"] == "csrf_failed"
    r = admin.c.patch(f"/api/assets/{ids['pos_asset']}", json={"name": "Yanlış"}, headers={"x-csrf-token": "sahte"})
    assert r.status_code == 403
    r = admin.c.patch(f"/api/assets/{ids['pos_asset']}", json={"name": "Yabancı köken"},
                      headers={**admin.csrf, "origin": "https://kotu.example"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "origin_rejected"
    assert db_state() == before


def test_denied_item_action_is_written_to_audit(login, ids):
    before = audit_count(action="item.action_denied", outcome="denied")
    login("new").act(ids["main"], ids["mail_item"], "deliver")
    assert audit_count(action="item.action_denied", outcome="denied") == before + 1


def test_other_org_lists_never_contain_main_org_rows(login):
    other = login("other")
    for url in ("/assets", "/projects", "/handovers", "/members", "/audit", "/notifications"):
        r = other.get(url)
        assert r.status_code == 200, url
        # Selin iki kurumda üye olduğu için kendi e-postası görünebilir; ana kurumun kayıtları görünmemeli
        for secret in ("Kuzeyhan Finansal", "Sanal POS", "deniz@kuzeyhan", "ece@kuzeyhan", "PRJ-ODM", "DVR-2026-002"):
            assert secret not in r.text, (url, secret)


def test_org_switch_scopes_data_to_selected_org(login):
    it = login("it")
    orgs = {o["name"]: o["id"] for o in it.me["organizations"]}
    assert len(orgs) == 2
    r = it.post("/auth/switch-org", {"org_id": orgs["Lodos Sigorta Aracılık Ltd. Şti."]})
    assert r.status_code == 200
    names = [a["name"] for a in it.get("/assets").json()["items"]]
    assert "Poliçe sistemi GitHub organizasyonu" in names
    assert "Sanal POS yönetici hesabı" not in names


@pytest.mark.parametrize("who", ["new", "old"])
def test_member_sees_only_own_assets(login, ids, who):
    api = login(who)
    rows = api.get("/assets").json()["items"]
    uid = ids["users"][who]
    for r in rows:
        mine = (r["primary_owner"] and r["primary_owner"]["id"] == uid) or any(s["id"] == uid for s in r["secondary_owners"])
        in_my_handover = r["active_handover"] is not None
        assert mine or in_my_handover, r["name"]
