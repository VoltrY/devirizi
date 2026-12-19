from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..errors import ApiError
from ..models import AuditEvent, Handover, HandoverItem
from ..security import Ctx, current_ctx
from ..services import audit, notify, pdf
from ..services import handover as svc
from ..views import PHASE_LABELS, OrgIndex, audit_view, handover_summary, item_view, user_ref

router = APIRouter(prefix="/handovers", tags=["Devir paketleri"])


def allowed_actions(ctx: Ctx, h: Handover, item: HandoverItem) -> list[str]:
    """Arayüzde gösterilecek işlemler. Sunucu her istekte aynı kuralları yeniden uygular."""
    if h.status != "open":
        return []
    act = svc.active_approvals(item)
    out = []
    uid = ctx.user.id
    if uid == h.from_user_id and item.status in ("pending", "missing"):
        out.append("deliver")
    if uid == h.to_user_id and item.status == "delivered" and "acceptance" not in act:
        out.append("accept")
    if uid == h.to_user_id and item.status in ("delivered", "approved"):
        out.append("missing")
    if item.asset_id is None:
        return out
    if (ctx.role == "it" and uid != h.from_user_id and item.status == "delivered"
            and "acceptance" in act and "it_removal" not in act):
        out.append("it_removal")
    if (ctx.role == "auditor" and item.requires_auditor and item.status == "delivered"
            and {"acceptance", "it_removal"} <= act.keys() and "auditor" not in act):
        out.append("auditor")
    return out


def _detail(db: Session, ctx: Ctx, h: Handover) -> dict:
    idx = OrgIndex(db, ctx.org_id, svc.today())
    events = db.scalars(select(AuditEvent).where(AuditEvent.org_id == ctx.org_id, AuditEvent.handover_id == h.id)
                        .order_by(AuditEvent.created_at, AuditEvent.id)).all()
    if ctx.user.id == h.from_user_id:
        my_role = "from"
    elif ctx.user.id == h.to_user_id:
        my_role = "to"
    else:
        my_role = ctx.role
    return {
        **handover_summary(h, idx.today),
        "description": h.description,
        "created_by": user_ref(h.created_by),
        "closed_by": user_ref(h.closed_by),
        "version": h.version,
        "items": [{**item_view(i, idx), "allowed_actions": allowed_actions(ctx, h, i)} for i in h.items],
        "blockers": svc.blockers(db, h) if h.status == "open" else [],
        "timeline": [audit_view(e) for e in events],
        "my_role": my_role,
        "can_close": ctx.is_admin and h.status == "open",
        "can_report": ctx.role in ("admin", "auditor"),
    }


@router.get("")
def list_handovers(
    status: str = Query(default="", pattern="^(|open|closed|overdue)$"),
    q: str = "",
    ctx: Ctx = Depends(current_ctx),
    db: Session = Depends(get_db),
):
    today = svc.today()
    rows = db.scalars(select(Handover).where(Handover.org_id == ctx.org_id).order_by(Handover.created_at.desc())).all()
    out = []
    for h in rows:
        if not svc.can_view(ctx, h):
            continue
        if status == "open" and h.status != "open":
            continue
        if status == "closed" and h.status != "closed":
            continue
        if status == "overdue" and not svc.is_overdue(h, today):
            continue
        if q.strip() and q.strip().lower() not in f"{h.code} {h.title} {h.from_user.display_name} {h.to_user.display_name}".lower():
            continue
        out.append(handover_summary(h, today))
    return out


@router.get("/eligible")
def eligible(from_user_id: int, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    """Yeni paket formu: devredenin devredebileceği varlıklar ve projeler, engelliyse nedeni."""
    if not ctx.manages_inventory:
        raise ApiError(403, "forbidden", "Devir paketini kurum yöneticisi veya proje yöneticisi oluşturabilir.")
    if not svc.active_member(db, ctx.org_id, from_user_id):
        raise ApiError(422, "invalid_member", "Devreden bu kurumun aktif üyesi değil.")
    idx = OrgIndex(db, ctx.org_id, svc.today())
    return {
        "assets": [{**idx.asset_row(a), "blocked_reason": reason}
                   for a, reason in svc.eligible_assets(db, ctx.org_id, from_user_id)],
        "projects": [{"id": p.id, "code": p.code, "name": p.name, "phase_label": PHASE_LABELS[p.phase],
                      "is_lead": p.lead_user_id == from_user_id, "blocked_reason": reason}
                     for p, reason in svc.eligible_projects(db, ctx.org_id, from_user_id)],
    }


class HandoverIn(BaseModel):
    title: str = Field(min_length=3, max_length=140)
    description: str = Field(default="", max_length=2000)
    from_user_id: int
    to_user_id: int
    due_date: date
    asset_ids: list[int] = Field(min_length=1, max_length=50)
    project_ids: list[int] = Field(default_factory=list, max_length=10)


@router.post("", status_code=201)
def create_handover(data: HandoverIn, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    h = svc.create(db, ctx, svc.CreateInput(**data.model_dump()))
    db.commit()
    notify.flush_emails(db)
    return _detail(db, ctx, db.get(Handover, h.id))


@router.get("/{handover_id}")
def get_handover(handover_id: int, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    return _detail(db, ctx, svc.get_visible(db, ctx, handover_id))


class ActionIn(BaseModel):
    action: str = Field(pattern="^(deliver|accept|missing|it_removal|auditor)$")
    note: str = Field(default="", max_length=1000)


@router.post("/{handover_id}/items/{item_id}/actions")
def item_action(handover_id: int, item_id: int, data: ActionIn, ctx: Ctx = Depends(current_ctx),
                db: Session = Depends(get_db)):
    svc.perform(db, ctx, handover_id, item_id, data.action, data.note)
    db.commit()
    notify.flush_emails(db)
    db.expire_all()
    return _detail(db, ctx, svc.get_visible(db, ctx, handover_id))


@router.post("/{handover_id}/close")
def close_handover(handover_id: int, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    svc.close(db, ctx, handover_id)
    db.commit()
    notify.flush_emails(db)
    db.expire_all()
    return _detail(db, ctx, svc.get_visible(db, ctx, handover_id))


@router.get("/{handover_id}/report")
def report(handover_id: int, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    h = svc.get_visible(db, ctx, handover_id)
    if ctx.role not in ("admin", "auditor"):
        raise ApiError(403, "forbidden", "Devir raporunu kurum yöneticisi veya denetçi alabilir.")
    audit.record(db, org_id=ctx.org_id, actor=ctx.user, action="handover.report", target_type="handover",
                 target_id=h.id, target_label=f"{h.code} · {h.title}", handover_id=h.id)
    db.commit()
    detail = _detail(db, ctx, h)
    timeline = [e for e in detail["timeline"] if e["action"] != "handover.report"]
    body = pdf.render(ctx.org.name, detail, timeline, ctx.user.display_name)
    return Response(body, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{h.code}-devir-raporu.pdf"',
                             "Cache-Control": "no-store"})
