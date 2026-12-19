"""T-05 / İ-14, İ-15, V-06, K-03: eksik kontrolle kapanış, atomik sahiplik ve eşzamanlılık."""
from __future__ import annotations

import threading

import pytest

from conftest import Api, audit_count, complete_main, db_value, primary_owner


def ownership_snapshot():
    return db_value("select md5(string_agg(asset_id::text || ':' || user_id::text || kind || coalesce(valid_until::text, ''), ',' "
                    "order by id)) from asset_ownerships")


def _deliver_accept_it(login, h, item):
    assert login("old").act(h, item, "deliver").status_code == 200
    assert login("new").act(h, item, "accept").status_code == 200
    assert login("it").act(h, item, "it_removal").status_code == 200


def s1_nothing_done(login, ids):
    pass


def s2_only_delivered(login, ids):
    for item in (ids["mail_item"], ids["insta_item"], ids["project_item"]):
        login("old").act(ids["main"], item, "deliver")


def s3_accepted_without_it(login, ids):
    complete_main(login, ids, auditor=False)
    # BT onayını geri almak için madde eksik bildirilip yeniden teslim edilir; kabul verilir, BT verilmez
    login("new").act(ids["main"], ids["mail_item"], "missing", "Kurtarma e-postası eski başkanda.")
    login("old").act(ids["main"], ids["mail_item"], "deliver", "Kurtarma e-postası güncellendi.")
    login("new").act(ids["main"], ids["mail_item"], "accept")


def s4_auditor_missing(login, ids):
    complete_main(login, ids, auditor=False)


def s5_open_objection(login, ids):
    complete_main(login, ids)
    login("new").act(ids["main"], ids["insta_item"], "missing", "İki adımlı doğrulama eski telefonda.")


def s6_old_revision_approvals(login, ids):
    h, insta = ids["main"], ids["insta_item"]
    complete_main(login, ids)
    login("new").act(h, insta, "missing", "Yönetici yetkisi hâlâ eski başkanda.")
    login("old").act(h, insta, "deliver", "Yetki kaldırıldı.")


def s7_project_not_delivered(login, ids):
    complete_main(login, ids, project=False)


def s8_project_changed_after_acceptance(login, ids):
    complete_main(login, ids)
    login("old").post(f"/projects/{ids['project_ilt']}/entries", {"kind": "task", "title": "Sonradan eklenen iş"})


def s9_receiver_deactivated(login, ids):
    complete_main(login, ids)
    login("admin").patch(f"/members/{ids['users']['new']}", {"active": False})


def s10_owner_changed_outside_handover(login, ids):
    complete_main(login, ids)
    from app.db import engine
    from sqlalchemy import text

    # API açık devirdeki varlığın sahibini değiştirmeye izin vermez; doğrudan veritabanı değişikliği taklit edilir
    with engine.begin() as conn:
        conn.execute(text("update asset_ownerships set user_id = :u where asset_id = :a and kind = 'primary' "
                          "and valid_until is null"), {"u": ids["users"]["manager"], "a": ids["mail_asset"]})


SCENARIOS = [s1_nothing_done, s2_only_delivered, s3_accepted_without_it, s4_auditor_missing, s5_open_objection,
             s6_old_revision_approvals, s7_project_not_delivered, s8_project_changed_after_acceptance,
             s9_receiver_deactivated, s10_owner_changed_outside_handover]


@pytest.mark.parametrize("scenario", SCENARIOS, ids=[s.__name__ for s in SCENARIOS])
def test_close_with_missing_checks_never_succeeds(login, ids, scenario):
    scenario(login, ids)
    before = ownership_snapshot()
    blocked_before = audit_count(action="handover.close_blocked")
    r = login("admin").post(f"/handovers/{ids['main']}/close")
    assert r.status_code == 409, r.text
    assert r.json()["error"]["blockers"]
    assert db_value("select status from handovers where id = :h", h=ids["main"]) == "open"
    assert ownership_snapshot() == before
    assert audit_count(action="handover.close_blocked") == blocked_before + 1


def test_successful_close_transfers_assets_and_project_lead(login, ids):
    complete_main(login, ids)
    r = login("admin").post(f"/handovers/{ids['main']}/close")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "closed"
    assert primary_owner(ids["mail_asset"]) == ids["users"]["new"]
    assert primary_owner(ids["insta_asset"]) == ids["users"]["new"]
    assert db_value("select lead_user_id from projects where id = :p", p=ids["project_ilt"]) == ids["users"]["new"]
    assert audit_count(action="handover.closed", handover_id=ids["main"]) == 1
    assert audit_count(action="project.lead_changed") == 1
    # Eski birincil sahiplik kapandı, ikinci sorumlu (Deniz) korunuyor
    assert db_value("select count(*) from asset_ownerships where asset_id = :a and valid_until is null",
                    a=ids["mail_asset"]) == 2



def test_lead_change_blocked_while_project_in_open_handover(login, ids):
    r = login("admin").patch(f"/projects/{ids['project_ilt']}", {"lead_user_id": ids["users"]["admin"]})
    assert r.status_code == 409


def test_concurrent_close_only_one_succeeds(login, ids):
    complete_main(login, ids)
    clients = [Api("deniz@kkyt.example") for _ in range(2)]
    barrier = threading.Barrier(2)
    codes = []

    def close(api):
        barrier.wait()
        codes.append(api.post(f"/handovers/{ids['main']}/close").status_code)

    threads = [threading.Thread(target=close, args=(c,)) for c in clients]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(codes) == [200, 409]
    assert audit_count(action="handover.closed", handover_id=ids["main"]) == 1
    for asset in (ids["mail_asset"], ids["insta_asset"]):
        assert db_value("select count(*) from asset_ownerships where asset_id = :a and kind = 'primary' "
                        "and source_handover_id = :h", a=asset, h=ids["main"]) == 1


def test_failure_inside_close_rolls_back_everything(login, ids, monkeypatch):
    from app.services import audit
    from app.services import handover as svc

    complete_main(login, ids)
    before_owners = ownership_snapshot()
    before_audit = db_value("select count(*) from audit_events")
    real = audit.record

    def failing(db, **kw):
        if kw.get("action") == "handover.closed":
            raise RuntimeError("enjekte edilmiş hata")
        return real(db, **kw)

    monkeypatch.setattr(svc.audit, "record", failing)
    admin = Api("deniz@kkyt.example", raise_server_exceptions=False)
    r = admin.post(f"/handovers/{ids['main']}/close")
    assert r.status_code == 500
    assert r.json()["error"]["request_id"]
    assert "enjekte" not in r.text
    monkeypatch.undo()
    assert db_value("select status from handovers where id = :h", h=ids["main"]) == "open"
    assert ownership_snapshot() == before_owners
    assert db_value("select lead_user_id from projects where id = :p", p=ids["project_ilt"]) == ids["users"]["old"]
    # Başarılı giriş olayı dışında yeni denetim kaydı yok
    assert db_value("select count(*) from audit_events") == before_audit + 1


def test_closed_package_is_immutable(login, ids):
    complete_main(login, ids)
    login("admin").post(f"/handovers/{ids['main']}/close")
    r = login("new").act(ids["main"], ids["insta_item"], "missing", "Kapanıştan sonra itiraz.")
    assert r.status_code == 409 and r.json()["error"]["code"] == "handover_closed"
    assert login("admin").post(f"/handovers/{ids['main']}/close").status_code == 409


def test_project_lead_moves_only_when_outgoing_person_is_lead(login, ids):
    admin = login("admin")
    tutanak = ids["tutanak_asset"]  # birincil sorumlu Deniz
    r = admin.post("/handovers", {"title": "Web bilgisi", "from_user_id": ids["users"]["admin"],
                                  "to_user_id": ids["users"]["new"], "due_date": "2099-01-01",
                                  "asset_ids": [tutanak], "project_ids": [ids["project_web"]]})
    h = r.json()
    asset_item = next(i["id"] for i in h["items"] if i["type"] == "asset")
    project_item = next(i["id"] for i in h["items"] if i["type"] == "project")
    admin.act(h["id"], asset_item, "deliver")
    admin.act(h["id"], project_item, "deliver")
    login("new").act(h["id"], asset_item, "accept")
    login("new").act(h["id"], project_item, "accept")
    login("it").act(h["id"], asset_item, "it_removal")
    assert admin.post(f"/handovers/{h['id']}/close").status_code == 200
    assert primary_owner(tutanak) == ids["users"]["new"]
    assert db_value("select lead_user_id from projects where id = :p", p=ids["project_web"]) == ids["users"]["manager"]
