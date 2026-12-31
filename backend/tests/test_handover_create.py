"""T-03 / İ-08, İ-09, V-03: paket oluşturma kuralları ve çakışma."""
from __future__ import annotations

import threading
from datetime import date, timedelta

import pytest

from conftest import Api, db_value

FUTURE = (date.today() + timedelta(days=7)).isoformat()


def _asset_id(api, name):
    return next(a["id"] for a in api.get(f"/assets?q={name}").json()["items"] if a["name"] == name)


def test_manager_creates_package_with_pending_items_notifications_and_audit(login, ids):
    manager = login("manager")
    domain = _asset_id(manager, "Web alan adı kuzeyhan.example")
    r = manager.post("/handovers", {"title": "Alan adı devri", "from_user_id": ids["users"]["old"],
                                    "to_user_id": ids["users"]["manager"], "due_date": FUTURE,
                                    "asset_ids": [domain], "project_ids": [ids["project_krd"]]})
    assert r.status_code == 201, r.text
    h = r.json()
    assert h["code"].endswith("-003")
    assert [i["status"] for i in h["items"]] == ["pending", "pending"]
    assert {i["type"] for i in h["items"]} == {"asset", "project"}
    domain_item = next(i for i in h["items"] if i["type"] == "asset")
    assert domain_item["requires_auditor"] is True  # 30 + 20 + 20 = 70
    assert db_value("select count(*) from notifications where kind = 'assigned' and target_id = :h", h=h["id"]) == 2
    assert db_value("select count(*) from audit_events where action = 'handover.created' and handover_id = :h", h=h["id"]) == 1


@pytest.mark.parametrize("change,status,code", [
    ({"asset_ids": []}, 422, "validation_error"),
    ({"to_user_id": "old"}, 422, "same_person"),
    ({"due_date": (date.today() - timedelta(days=1)).isoformat()}, 422, "due_in_past"),
    ({"asset_ids": ["github"]}, 422, "owner_mismatch"),
    ({"asset_ids": ["pos"]}, 409, "asset_in_open_handover"),
    ({"asset_ids": ["other"]}, 422, "invalid_asset"),
    ({"project_ids": ["odm"]}, 409, "project_in_open_handover"),
    ({"to_user_id": "other"}, 422, "invalid_member"),
])
def test_invalid_package_is_rejected_and_nothing_is_created(login, ids, change, status, code):
    admin = login("admin")
    body = {"title": "Geçersiz paket", "from_user_id": ids["users"]["old"], "to_user_id": ids["users"]["manager"],
            "due_date": FUTURE, "asset_ids": [_asset_id(admin, "Web alan adı kuzeyhan.example")]}
    lookup = {"old": ids["users"]["old"], "other": ids["users"]["other"], "github": ids["github_asset"],
              "pos": ids["pos_asset"], "odm": ids["project_odm"]}
    for k, v in change.items():
        if isinstance(v, list):
            v = [lookup.get(x, x) for x in v]
            if k == "asset_ids" and v and v[0] == lookup.get("other"):
                v = [ids["other_asset"]]
        elif v in lookup:
            v = lookup[v]
        body[k] = v
    before = db_value("select count(*) from handovers")
    r = admin.post("/handovers", body)
    assert r.status_code == status, r.text
    assert r.json()["error"]["code"] == code
    assert db_value("select count(*) from handovers") == before


def test_concurrent_creates_with_same_asset_only_one_succeeds(ids):
    domain = Api("deniz@kuzeyhan.example").get("/assets?q=Web alan").json()["items"][0]["id"]
    clients = [Api("deniz@kuzeyhan.example"), Api("ada@kuzeyhan.example")]
    barrier = threading.Barrier(2)
    codes = []

    def create(api):
        barrier.wait()
        r = api.post("/handovers", {"title": "Yarış", "from_user_id": ids["users"]["old"],
                                    "to_user_id": ids["users"]["new"], "due_date": FUTURE, "asset_ids": [domain]})
        codes.append(r.status_code)

    threads = [threading.Thread(target=create, args=(c,)) for c in clients]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(codes) == [201, 409]
    assert db_value("select count(*) from handover_items where asset_id = :a and is_open", a=domain) == 1


def test_eligible_lists_assets_and_projects_with_block_reasons(login, ids):
    data = login("admin").get(f"/handovers/eligible?from_user_id={ids['users']['old']}").json()
    pos = next(a for a in data["assets"] if a["name"] == "Sanal POS yönetici hesabı")
    assert "açık devirde" in pos["blocked_reason"]
    odm = next(p for p in data["projects"] if p["code"] == "PRJ-ODM")
    assert odm["is_lead"] and "açık devirde" in odm["blocked_reason"]
    assert login("new").get(f"/handovers/eligible?from_user_id={ids['users']['old']}").status_code == 403
