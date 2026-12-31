"""T-02 / İ-04..İ-07, V-01, V-02: proje bilgisi, varlık envanteri, filtre ve sahiplik."""
from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from conftest import db_value


def test_pilot_dataset_matches_reports(login):
    admin = login("admin")
    assert len(admin.get("/projects").json()) == 4
    assert admin.get("/assets").json()["total"] == 30
    assert len([m for m in admin.get("/members").json() if m["active"]]) == 6
    assert len(admin.get("/handovers").json()) == 2
    assert db_value("select count(*) from organizations") == 2


def test_manager_creates_project_and_member_cannot(login, ids):
    manager = login("manager")
    r = manager.post("/projects", {"code": "PRJ-MOB", "name": "Mobil uygulama", "phase": "planning",
                                   "lead_user_id": ids["users"]["manager"]})
    assert r.status_code == 201, r.text
    assert r.json()["phase_label"] == "Planlama"
    assert manager.post("/projects", {"code": "PRJ-MOB", "name": "Başka"}).status_code == 409
    assert manager.post("/projects", {"code": "PRJ-X", "name": ""}).status_code == 422
    assert login("new").post("/projects", {"code": "PRJ-Y", "name": "Yetkisiz"}).status_code == 403


def test_project_lead_updates_phase_and_knowledge_entries(login, ids):
    lead = login("old")  # Ece, PRJ-KRD sorumlusu
    pid = ids["project_krd"]
    assert lead.patch(f"/projects/{pid}", {"phase": "development", "description": "Kayıt açıldı."}).status_code == 200
    due = (date.today() + timedelta(days=10)).isoformat()
    created = {}
    for body in (
        {"kind": "task", "title": "Skorlama sözleşmesini imzalat"},
        {"kind": "decision", "title": "Pilot limiti 500.000 TL olacak", "body": "Yönetim kurulu kararı."},
        {"kind": "deadline", "title": "Pilot son başvuru", "due_date": due},
        {"kind": "link", "title": "Sağlayıcı teklifi", "url": "https://drive.kuzeyhan.example/teklif"},
    ):
        r = lead.post(f"/projects/{pid}/entries", body)
        assert r.status_code == 201, r.text
        created[body["kind"]] = r.json()["id"]
    detail = lead.get(f"/projects/{pid}").json()
    assert detail["phase_label"] == "Geliştirme"
    kinds = {e["kind"] for e in detail["entries"]}
    assert kinds == {"task", "decision", "deadline", "link"}
    assert lead.patch(f"/projects/{pid}/entries/{created['task']}", {"done": True}).json()["done"] is True
    assert lead.delete(f"/projects/{pid}/entries/{created['link']}").status_code == 200
    assert db_value("select count(*) from audit_events where action like 'project.entry%%' and target_id = :p", p=pid) == 6


@pytest.mark.parametrize("body", [
    {"kind": "link", "title": "Adres yok"},
    {"kind": "link", "title": "Zararlı", "url": "javascript:alert(1)"},
    {"kind": "deadline", "title": "Tarih yok"},
    {"kind": "task", "title": "   "},
    {"kind": "risk", "title": "Geçersiz tür"},
])
def test_invalid_project_entries_are_rejected(login, ids, body):
    r = login("admin").post(f"/projects/{ids['project_krd']}/entries", body)
    assert r.status_code == 422


def test_lead_cannot_reassign_project_and_admin_cannot_assign_outsider(login, ids):
    assert login("old").patch(f"/projects/{ids['project_krd']}", {"lead_user_id": ids["users"]["new"]}).status_code == 403
    r = login("admin").patch(f"/projects/{ids['project_krd']}", {"lead_user_id": ids["users"]["other"]})
    assert r.status_code == 422


def test_project_detail_lists_its_assets(login, ids):
    detail = login("admin").get(f"/projects/{ids['project_web']}").json()
    assert {a["project"]["id"] for a in detail["assets"]} == {ids["project_web"]}
    assert "GitHub organizasyonu kuzeyhan-dev" in [a["name"] for a in detail["assets"]]


def test_create_asset_with_all_fields(login, ids):
    manager = login("manager")
    renewal = (date.today() + timedelta(days=200)).isoformat()
    r = manager.post("/assets", {
        "name": "Mobil uygulama mağaza hesabı", "kind": "service", "platform": "Uygulama mağazası",
        "project_id": ids["project_web"], "account_email": "yazilim@kuzeyhan.example",
        "primary_owner_id": ids["users"]["manager"], "secondary_owner_ids": [ids["users"]["new"]],
        "privileged": True, "last_verified_at": date.today().isoformat(), "renewal_date": renewal,
    })
    assert r.status_code == 201, r.text
    a = r.json()
    assert a["code"] == "VRL-0031"
    assert a["account_email"] == "yazilim@kuzeyhan.example" and a["renewal_date"] == renewal
    assert a["primary_owner"]["id"] == ids["users"]["manager"]
    assert [s["id"] for s in a["secondary_owners"]] == [ids["users"]["new"]]
    assert a["risk"]["score"] == 30 and a["risk"]["level"] == "low"


@pytest.mark.parametrize("change,code", [
    ({"project_id": "other"}, "invalid_project"),
    ({"primary_owner_id": "other"}, "invalid_member"),
    ({"secondary_owner_ids": ["manager"]}, "duplicate_owner"),
    ({"notes": "parola: hunter22"}, "validation_error"),
    ({"last_verified_at": "future"}, "future_date"),
    ({"name": ""}, "validation_error"),
])
def test_invalid_asset_create_is_rejected(login, ids, change, code):
    body = {"name": "Deneme", "kind": "email", "project_id": ids["project_web"], "primary_owner_id": ids["users"]["manager"]}
    for k, v in change.items():
        if v == "other":
            v = ids["project_other"] if k == "project_id" else ids["users"]["other"]
        if v == "future":
            v = (date.today() + timedelta(days=3)).isoformat()
        if k == "secondary_owner_ids":
            v = [ids["users"][x] for x in v]
        body[k] = v
    r = login("admin").post("/assets", body)
    assert r.status_code == 422 and r.json()["error"]["code"] == code
    assert db_value("select count(*) from assets where org_id = 1") == 30


def test_inactive_member_cannot_receive_ownership(login, ids):
    admin = login("admin")
    admin.patch(f"/members/{ids['users']['new']}", {"active": False})
    r = admin.patch(f"/assets/{ids['tutanak_asset']}", {"secondary_owner_ids": [ids["users"]["new"]]})
    assert r.status_code == 422


def test_filters_by_name_kind_project_owner_and_risk(login, ids):
    admin = login("admin")
    assert {a["name"] for a in admin.get("/assets?q=sanal pos").json()["items"]} == {"Sanal POS yönetici hesabı"}
    assert all(a["kind"] == "domain" for a in admin.get("/assets?kind=domain").json()["items"])
    assert all(a["project"]["id"] == ids["project_web"] for a in admin.get(f"/assets?project_id={ids['project_web']}").json()["items"])
    owner = ids["users"]["manager"]
    for a in admin.get(f"/assets?owner_id={owner}").json()["items"]:
        assert a["primary_owner"]["id"] == owner or owner in [s["id"] for s in a["secondary_owners"]]
    high = admin.get("/assets?risk=high").json()["items"]
    assert high and all(a["risk"]["level"] == "high" for a in high)
    empty = admin.get("/assets?q=boyle-bir-varlik-yok").json()
    assert empty["total"] == 0 and empty["items"] == []


def test_database_allows_only_one_active_primary_owner(ids):
    from app.db import SessionLocal
    from app.models import AssetOwnership

    with SessionLocal() as db:
        db.add(AssetOwnership(org_id=1, asset_id=ids["pos_asset"], user_id=ids["users"]["new"], kind="primary"))
        with pytest.raises(IntegrityError):
            db.flush()


def test_owner_change_keeps_history_and_is_blocked_during_open_handover(login, ids):
    admin = login("admin")
    r = admin.patch(f"/assets/{ids['pos_asset']}", {"primary_owner_id": ids["users"]["new"]})
    assert r.status_code == 409 and r.json()["error"]["code"] == "asset_in_open_handover"
    r = admin.patch(f"/assets/{ids['github_asset']}", {"primary_owner_id": ids["users"]["new"]})
    assert r.status_code == 200
    history = admin.get(f"/assets/{ids['github_asset']}").json()["ownership_history"]
    ended = [h for h in history if h["until"]]
    assert any(h["user"]["id"] == ids["users"]["manager"] for h in ended)
    assert history[0]["user"]["id"] == ids["users"]["new"] and history[0]["until"] is None


def test_primary_owner_edits_limited_fields(login, ids):
    owner = login("manager")  # Ada, GitHub organizasyonunun birincil sorumlusu
    renewal = (date.today() + timedelta(days=30)).isoformat()
    assert owner.patch(f"/assets/{ids['github_asset']}", {"renewal_date": renewal}).status_code == 200
    member = login("new")
    yt = next(a for a in member.get("/assets").json()["items"] if a["name"] == "Mutabakat raporlama paneli")
    assert member.patch(f"/assets/{yt['id']}", {"notes": "Panel ayarları güncel."}).status_code == 200
    r = member.patch(f"/assets/{yt['id']}", {"privileged": False})
    assert r.status_code == 403


def test_person_view_lists_projects_tasks_assets_and_handovers(login, ids):
    view = login("admin").get(f"/members/{ids['users']['old']}").json()
    assert {p["code"] for p in view["projects"] if p["is_lead"]} == {"PRJ-KRD", "PRJ-ODM"}
    assert any(t["project"]["code"] == "PRJ-ODM" for t in view["open_tasks"])
    assert any(a["name"] == "Sanal POS yönetici hesabı" for a in view["assets"])
    assert {h["direction"] for h in view["handovers"]} == {"from"}
    assert login("old").get(f"/members/{ids['users']['old']}").status_code == 200


def test_verify_updates_last_verified_date(login, ids):
    admin = login("admin")
    r = admin.post(f"/assets/{ids['domain_asset']}/verify")
    assert r.status_code == 200
    assert r.json()["last_verified_at"] == date.today().isoformat()
