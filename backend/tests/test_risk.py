"""T-06 / İ-16, İ-17: risk puanı, sınıflar ve denetçi zorunluluğunun korunması."""
from __future__ import annotations

from datetime import date, timedelta
from itertools import product

import pytest

from app.services.risk import compute, level_for

TODAY = date(2026, 12, 19)


@pytest.mark.parametrize("privileged,has_secondary,stale,open_missing", list(product([False, True], repeat=4)))
def test_all_sixteen_factor_combinations(privileged, has_secondary, stale, open_missing):
    verified = None if stale else TODAY - timedelta(days=10)
    r = compute(privileged=privileged, has_secondary=has_secondary, last_verified=verified,
                open_missing=open_missing, today=TODAY)
    expected = 30 * privileged + 20 * (not has_secondary) + 20 * stale + 30 * open_missing
    assert r.score == expected
    assert r.level == ("high" if expected >= 70 else "medium" if expected >= 40 else "low")
    assert sum(f.points for f in r.factors if f.applies) == expected
    assert [f.code for f in r.factors] == ["privileged", "no_secondary", "stale_verification", "open_missing"]


def test_ninety_day_boundary():
    def stale(days):
        r = compute(privileged=False, has_secondary=True, last_verified=TODAY - timedelta(days=days),
                    open_missing=False, today=TODAY)
        return r.score == 20

    assert stale(89) is False
    assert stale(90) is True
    assert compute(privileged=False, has_secondary=True, last_verified=None, open_missing=False, today=TODAY).score == 20


@pytest.mark.parametrize("score,level", [(0, "low"), (39, "low"), (40, "medium"), (69, "medium"), (70, "high"), (100, "high")])
def test_level_thresholds(score, level):
    assert level_for(score) == level


def test_auditor_requirement_survives_risk_drop(login, ids):
    admin = login("admin")
    r = admin.patch(f"/assets/{ids['pos_asset']}", {"secondary_owner_ids": [ids["users"]["admin"]]})
    assert r.status_code == 200
    assert r.json()["risk"]["level"] == "medium"
    item = next(i for i in admin.get(f"/handovers/{ids['main']}").json()["items"] if i["id"] == ids["pos_item"])
    assert item["requires_auditor"] is True
    assert any(c["kind"] == "auditor" for c in item["checks"])


def test_missing_report_escalates_medium_asset_and_requirement_stays(login, ids):
    admin = login("admin")
    portal = next(a for a in admin.get("/assets?q=Banka entegrasyon portalı").json()["items"])
    assert portal["risk"]["score"] == 50
    h = admin.post("/handovers", {"title": "Banka entegrasyon portalı devri", "from_user_id": ids["users"]["old"],
                                  "to_user_id": ids["users"]["new"], "due_date": "2099-01-01",
                                  "asset_ids": [portal["id"]]}).json()
    item = h["items"][0]["id"]
    assert h["items"][0]["requires_auditor"] is False
    login("old").act(h["id"], item, "deliver")
    r = login("new").act(h["id"], item, "missing", "Kurtarma kodları teslim edilmedi.")
    detail = r.json()["items"][0]
    assert detail["asset"]["risk"]["score"] == 80
    assert detail["requires_auditor"] is True
    r = login("old").act(h["id"], item, "deliver", "Kurtarma kodları teslim edildi.")
    detail = r.json()["items"][0]
    assert detail["asset"]["risk"]["score"] == 50
    assert detail["requires_auditor"] is True


def test_risk_components_are_visible_on_asset_detail(login, ids):
    detail = login("admin").get(f"/assets/{ids['pos_asset']}").json()
    factors = {f["code"]: f for f in detail["risk"]["factors"]}
    assert factors["privileged"]["applies"] and factors["no_secondary"]["applies"]
    assert factors["stale_verification"]["applies"]
    assert detail["risk"]["score"] == 70 and detail["risk"]["level_label"] == "Yüksek"
