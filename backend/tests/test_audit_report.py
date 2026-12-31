"""T-08 / İ-19..İ-21, A-02, A-05, V-04, V-05, K-04, K-08: denetim kaydı, PDF ve veri minimizasyonu."""
from __future__ import annotations

import io

import pytest
from sqlalchemy.exc import DBAPIError

from conftest import complete_main


def test_every_critical_success_is_in_audit_with_actor_time_target_outcome(login, ids):
    complete_main(login, ids)
    login("new").act(ids["main"], ids["pos_item"], "missing", "Yedek kodlar eksik.")
    login("old").act(ids["main"], ids["pos_item"], "deliver", "Yedek kodlar verildi.")
    login("new").act(ids["main"], ids["pos_item"], "accept")
    login("it").act(ids["main"], ids["pos_item"], "it_removal")
    login("auditor").act(ids["main"], ids["pos_item"], "auditor")
    login("admin").post(f"/handovers/{ids['main']}/close")
    events = login("admin").get(f"/audit?handover_id={ids['main']}&limit=500").json()["items"]
    expected = {"handover.created", "item.delivered", "item.accepted", "item.it_removal", "item.auditor",
                "item.missing", "item.redelivered", "item.approved", "asset.owner_changed", "handover.closed",
                "project.lead_changed"}
    found = {e["action"] for e in events}
    assert expected <= found, expected - found
    for e in events:
        assert e["actor"]["name"] and e["at"] and e["target_label"] and e["outcome"] in ("success", "blocked", "denied")


@pytest.mark.parametrize("sql", ["update audit_events set detail = 'değiştirildi'", "delete from audit_events"])
def test_audit_rows_cannot_be_changed_or_deleted(sql):
    from app.db import engine
    from sqlalchemy import text

    with pytest.raises(DBAPIError):
        with engine.begin() as conn:
            conn.execute(text(sql))


def test_api_has_no_write_route_for_audit():
    from app.main import app

    for route in app.routes:
        if getattr(route, "path", "").startswith("/api/audit"):
            assert route.methods <= {"GET", "HEAD"}


def test_pdf_report_is_consistent_and_labels_human_declaration(login, ids):
    from pypdf import PdfReader

    complete_main(login, ids)
    login("admin").post(f"/handovers/{ids['main']}/close")
    r = login("auditor").get(f"/handovers/{ids['main']}/report")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    text = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(r.content)).pages).replace("\n", " ")
    for needle in ("Devirİzi", "Ödeme sistemleri müdürlüğü devri", "Sanal POS yönetici hesabı", "İnsan beyanı",
                   "manuel beyan", "Kapalı", "Ödeme Sistemleri ve Mutabakat", "Karar notu", "Ece Yıldız", "Mert Aydın",
                   "Denetçi onayı"):
        assert needle in text, needle


def test_pdf_lists_missing_reports(login, ids):
    from pypdf import PdfReader

    r = login("admin").get(f"/handovers/{ids['late']}/report")
    text = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(r.content)).pages)
    assert "Eksik bildirimi" in text and "Gecikmiş" in text
    assert "Kapanışı engelleyen koşullar" in text


def test_report_access_is_limited(login, ids):
    assert login("old").get(f"/handovers/{ids['main']}/report").status_code == 403
    assert login("other").get(f"/handovers/{ids['main']}/report").status_code == 404


def test_no_third_party_secret_columns_exist():
    from app.db import Base

    allowed = {("users", "password_hash"), ("sessions", "token_hash"), ("sessions", "csrf_hash")}
    risky = ("password", "secret", "token", "api_key", "tckn", "phone", "telefon")
    for table in Base.metadata.tables.values():
        for col in table.columns:
            if any(w in col.name for w in risky):
                assert (table.name, col.name) in allowed, f"{table.name}.{col.name}"


def test_secret_looking_values_are_refused(login, ids):
    r = login("admin").patch(f"/assets/{ids['github_asset']}", {"notes": "token: ghp_abcdefghijklmnopqrstuvwxyz0123"})
    assert r.status_code == 422


def test_responses_carry_request_id_and_structured_errors(login):
    admin = login("admin")
    r = admin.get("/dashboard")
    assert len(r.headers["x-request-id"]) >= 8
    r = admin.post("/projects", {"code": "x"})
    assert r.status_code == 422
    body = r.json()["error"]
    assert body["code"] == "validation_error" and body["fields"]
    assert "password_hash" not in admin.get("/members").text
