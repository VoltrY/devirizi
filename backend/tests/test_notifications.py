"""T-07 / İ-18, A-04: atama, eksik ve gecikme bildirimleri; e-posta kesintisi ve yeniden deneme."""
from __future__ import annotations

from conftest import db_value


def test_missing_report_notifies_admin_and_outgoing_person(login, ids):
    login("old").act(ids["main"], ids["mail_item"], "deliver")
    login("new").act(ids["main"], ids["mail_item"], "missing", "Kurtarma telefonu güncellenmedi.")
    for who in ("admin", "old"):
        kinds = [n["kind"] for n in login(who).get("/notifications").json()["items"] if n["target_id"] == ids["main"]]
        assert "missing" in kinds, who


def test_overdue_package_is_flagged_and_notified_once(login, ids):
    admin = login("admin")
    late = next(h for h in admin.get("/handovers").json() if h["id"] == ids["late"])
    assert late["overdue"] is True and late["overdue_days"] == 5 and late["status"] == "open"
    admin.get("/notifications")
    admin.get("/dashboard")
    count = db_value("select count(*) from notifications where kind = 'overdue' and user_id = :u",
                     u=ids["users"]["admin"])
    assert count == 1
    assert admin.get("/dashboard").json()["counts"]["overdue_handovers"] == 1


def test_read_state_and_ownership(login, ids):
    new = login("new")
    items = new.get("/notifications").json()["items"]
    nid = items[0]["id"]
    assert new.patch(f"/notifications/{nid}", {"read": True}).json()["read_at"]
    assert login("old").patch(f"/notifications/{nid}", {"read": True}).status_code == 404
    assert new.post("/notifications/read-all").status_code == 200
    assert new.get("/notifications?unread=true").json()["items"] == []


def test_email_failure_keeps_handover_data_and_retries(login, ids, monkeypatch):
    from app.services import notify

    def broken(*_a, **_kw):
        raise ConnectionError("SMTP kapalı")

    monkeypatch.setattr(notify, "send_email", broken)
    r = login("old").act(ids["main"], ids["mail_item"], "deliver")
    assert r.status_code == 200
    assert db_value("select status from handover_items where id = :i", i=ids["mail_item"]) == "delivered"
    row = db_value("select email_status || ':' || email_attempts from notifications "
                   "where user_id = :u and kind = 'pending_approval' order by id desc limit 1", u=ids["users"]["new"])
    assert row == "failed:1"
    monkeypatch.undo()
    login("admin").get("/dashboard")
    row = db_value("select email_status || ':' || email_attempts from notifications "
                   "where user_id = :u and kind = 'pending_approval' order by id desc limit 1", u=ids["users"]["new"])
    assert row == "sent:2"


def test_retry_stops_after_max_attempts(login, ids, monkeypatch):
    from app.services import notify

    monkeypatch.setattr(notify, "send_email", lambda *a, **k: (_ for _ in ()).throw(ConnectionError()))
    login("old").act(ids["main"], ids["mail_item"], "deliver")
    for _ in range(notify.MAX_EMAIL_ATTEMPTS + 2):
        login("admin").get("/dashboard")
    worst = db_value("select max(email_attempts) from notifications")
    assert worst == notify.MAX_EMAIL_ATTEMPTS


def test_outbox_writes_eml_files(login, ids, tmp_path, monkeypatch):
    import dataclasses

    from app.services import notify

    monkeypatch.setattr(notify, "settings", dataclasses.replace(notify.settings, outbox_dir=str(tmp_path)))
    login("old").act(ids["main"], ids["mail_item"], "deliver")
    files = list(tmp_path.glob("*.eml"))
    assert files
    assert "Devir" in files[0].read_text(encoding="utf-8", errors="replace")
