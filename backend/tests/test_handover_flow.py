"""T-04 / İ-10..İ-13, İ-17: teslim, kabul, eksik, yeniden teslim, BT ve denetçi onayı."""
from __future__ import annotations

from conftest import db_value


def _item(detail, item_id):
    return next(i for i in detail["items"] if i["id"] == item_id)


def test_scenario_one_missing_redelivery_and_approvals(login, ids):
    old, new, it, aud, admin = login("old"), login("new"), login("it"), login("auditor"), login("admin")
    h, insta = ids["main"], ids["insta_item"]

    assert new.act(h, insta, "accept").status_code == 409  # teslim yok
    r = old.act(h, insta, "deliver", "Yönetici daveti gönderildi.")
    assert r.status_code == 200
    item = _item(r.json(), insta)
    assert item["status"] == "delivered" and item["checks"][0]["at"]
    assert it.act(h, insta, "it_removal").status_code == 409  # kabul yok
    assert new.act(h, insta, "missing", "kısa").status_code == 422  # gerekçe en az 5 karakter

    assert new.act(h, insta, "accept").status_code == 200
    assert it.act(h, insta, "it_removal").status_code == 200
    r = new.act(h, insta, "missing", "Eski başkanın yöneticiliği hâlâ aktif.")
    item = _item(r.json(), insta)
    assert item["status"] == "missing"
    assert {c["kind"]: c["done"] for c in item["checks"]} == {
        "delivery": True, "acceptance": False, "it_removal": False, "auditor": False}
    invalidated = [a for a in item["history"] if a["invalidated_at"]]
    assert {a["kind"] for a in invalidated} == {"acceptance", "it_removal"}

    r = admin.post(f"/handovers/{h}/close")
    assert r.status_code == 409 and any(b["code"] == "objection_open" for b in r.json()["error"]["blockers"])

    assert old.act(h, insta, "deliver").status_code == 422  # düzeltme açıklaması zorunlu
    r = old.act(h, insta, "deliver", "Eski yönetici yetkisi kaldırıldı.")
    item = _item(r.json(), insta)
    assert item["revision"] == 2 and item["status"] == "delivered"
    assert all(a["invalidated_at"] for a in item["history"] if a["revision"] == 1)

    assert aud.act(h, insta, "auditor").status_code == 409  # kabul ve BT önce
    assert new.act(h, insta, "accept").status_code == 200
    assert it.act(h, insta, "it_removal", "Instagram panelinde kontrol edildi.").status_code == 200
    r = aud.act(h, insta, "auditor", "Yüksek riskli hesap incelendi.")
    item = _item(r.json(), insta)
    assert item["status"] == "approved"


def test_objection_on_approved_item_reopens_it(login, ids):
    old, new, it = login("old"), login("new"), login("it")
    h, mail = ids["main"], ids["mail_item"]
    old.act(h, mail, "deliver")
    new.act(h, mail, "accept")
    r = it.act(h, mail, "it_removal")
    assert _item(r.json(), mail)["status"] == "approved"
    r = new.act(h, mail, "missing", "Kurtarma telefonu hâlâ eski başkanda.")
    item = _item(r.json(), mail)
    assert item["status"] == "missing"
    assert not any(c["done"] for c in item["checks"] if c["kind"] != "delivery")


def test_wrong_actor_and_duplicate_actions_are_rejected(login, ids):
    old, new, it = login("old"), login("new"), login("it")
    h, mail = ids["main"], ids["mail_item"]
    assert old.act(h, mail, "accept").status_code == 403
    old.act(h, mail, "deliver")
    assert old.act(h, mail, "deliver").status_code == 409
    new.act(h, mail, "accept")
    assert new.act(h, mail, "accept").status_code == 409
    assert login("admin").act(h, mail, "it_removal").status_code == 403
    assert it.act(h, mail, "auditor").status_code == 403
    assert login("auditor").act(h, mail, "auditor").status_code in (403, 409)


def test_it_cannot_approve_removal_of_own_access(login, ids):
    admin = login("admin")
    r = admin.patch(f"/assets/{ids['tutanak_asset']}", {"primary_owner_id": ids["users"]["it"]})
    assert r.status_code == 200
    r = admin.post("/handovers", {"title": "BT devri", "from_user_id": ids["users"]["it"], "to_user_id": ids["users"]["new"],
                                  "due_date": "2099-01-01", "asset_ids": [ids["tutanak_asset"]]})
    h = r.json()
    item = h["items"][0]["id"]
    it, new = login("it"), login("new")
    it.act(h["id"], item, "deliver")
    new.act(h["id"], item, "accept")
    r = it.act(h["id"], item, "it_removal")
    assert r.status_code == 403


def test_allowed_actions_match_role_and_state(login, ids):
    h, mail = ids["main"], ids["mail_item"]
    assert _item(login("old").get(f"/handovers/{h}").json(), mail)["allowed_actions"] == ["deliver"]
    assert _item(login("new").get(f"/handovers/{h}").json(), mail)["allowed_actions"] == []
    login("old").act(h, mail, "deliver")
    assert _item(login("new").get(f"/handovers/{h}").json(), mail)["allowed_actions"] == ["accept", "missing"]
    assert _item(login("it").get(f"/handovers/{h}").json(), mail)["allowed_actions"] == []
    login("new").act(h, mail, "accept")
    assert _item(login("it").get(f"/handovers/{h}").json(), mail)["allowed_actions"] == ["it_removal"]


def test_project_item_needs_only_delivery_and_acceptance(login, ids):
    old, new = login("old"), login("new")
    h, p = ids["main"], ids["project_item"]
    assert login("it").act(h, p, "it_removal").status_code == 409
    r = old.act(h, p, "deliver", "Açık işler ve kararlar güncel.")
    item = _item(r.json(), p)
    assert item["snapshot"]["phase_label"] == "Yayında"
    assert any(e["kind"] == "decision" for e in item["snapshot"]["entries"])
    r = new.act(h, p, "accept")
    assert _item(r.json(), p)["status"] == "approved"


def test_project_change_after_delivery_invalidates_acceptance(login, ids):
    old, new = login("old"), login("new")
    h, p = ids["main"], ids["project_item"]
    old.act(h, p, "deliver")
    new.act(h, p, "accept")
    r = old.post(f"/projects/{ids['project_ilt']}/entries", {"kind": "decision", "title": "Yeni karar sonradan eklendi"})
    assert r.status_code == 201
    item = _item(new.get(f"/handovers/{h}").json(), p)
    assert item["status"] == "pending" and item["revision"] == 2
    assert db_value("select count(*) from approvals where item_id = :i and invalidated_at is null", i=p) == 0
    r = old.act(h, p, "deliver", "Yeni karar eklendi.")
    titles = [e["title"] for e in _item(r.json(), p)["snapshot"]["entries"]]
    assert "Yeni karar sonradan eklendi" in titles
