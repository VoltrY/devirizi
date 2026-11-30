"""Genel bakış, bildirimler ve denetim geçmişi uçları."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..errors import ApiError
from ..models import Asset, AuditEvent, Handover, Notification
from ..security import Ctx, current_ctx, utcnow
from ..services import audit as audit_svc
from ..services import handover as svc
from ..services import notify
from ..views import OrgIndex, audit_view, handover_summary, iso

router = APIRouter(tags=["Genel"])


@router.get("/dashboard")
def dashboard(ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    today = svc.today()
    if notify.sync_overdue(db, ctx.org_id, today):
        db.commit()
        notify.flush_emails(db)
    idx = OrgIndex(db, ctx.org_id, today)
    assets = db.scalars(select(Asset).where(Asset.org_id == ctx.org_id).order_by(Asset.code)).all()
    rows = [idx.asset_row(a) for a in assets]
    handovers = db.scalars(select(Handover).where(Handover.org_id == ctx.org_id).order_by(Handover.due_date)).all()
    open_h = [h for h in handovers if h.status == "open"]
    visible_open = [h for h in open_h if svc.can_view(ctx, h)]

    # Kullanıcının kendi işlem sırası
    from .handovers import allowed_actions

    pending = []
    for h in visible_open:
        for item in h.items:
            acts = allowed_actions(ctx, h, item)
            acts = [a for a in acts if a != "missing"]
            if acts:
                pending.append({
                    "handover": {"id": h.id, "code": h.code, "title": h.title},
                    "item_id": item.id,
                    "asset": {"id": item.asset.id, "code": item.asset.code, "name": item.asset.name},
                    "status_label": svc.STATE_LABELS[item.status],
                    "actions": acts,
                    "due_date": iso(h.due_date),
                    "overdue": svc.is_overdue(h, today),
                })
    # Kurum genelinde bekleyen onaylar (yönetici, denetçi ve BT için)
    waiting = []
    for h in visible_open:
        for item in h.items:
            act = svc.active_approvals(item)
            if item.status == "delivered":
                missing = [lbl for k, lbl in (("acceptance", "Devralan doğrulaması"), ("it_removal", "BT onayı"),
                                              ("auditor", "Denetçi onayı"))
                           if k not in act and (k != "auditor" or item.requires_auditor)]
                if missing:
                    waiting.append({"handover": {"id": h.id, "code": h.code}, "asset": {"id": item.asset.id, "name": item.asset.name},
                                    "waiting_for": missing})
    attention = sorted(
        [r for r in rows if r["risk"]["level"] == "high" or (r["primary_owner"] and not r["primary_owner"]["active"])],
        key=lambda r: -r["risk"]["score"],
    )
    upcoming = [handover_summary(h, today) for h in visible_open if h.due_date >= today and h.due_date <= today + timedelta(days=14)]
    return {
        "counts": {
            "assets": len(rows),
            "open_handovers": len(open_h),
            "overdue_handovers": sum(1 for h in open_h if svc.is_overdue(h, today)),
            "high_risk_assets": sum(1 for r in rows if r["risk"]["level"] == "high"),
            "closed_handovers": sum(1 for h in handovers if h.status == "closed"),
        },
        "risk_distribution": {lvl: sum(1 for r in rows if r["risk"]["level"] == lvl) for lvl in ("low", "medium", "high")},
        "open_handovers": [handover_summary(h, today) for h in visible_open],
        "my_queue": pending,
        "waiting_approvals": waiting if ctx.role in ("admin", "auditor", "it") else [],
        "upcoming": upcoming,
        "attention_assets": attention[:8],
        "today": iso(today),
    }


@router.get("/notifications")
def list_notifications(
    unread: bool = False,
    kind: str = Query(default="", pattern="^(|assigned|pending_approval|missing|overdue|approved|closed)$"),
    ctx: Ctx = Depends(current_ctx),
    db: Session = Depends(get_db),
):
    if notify.sync_overdue(db, ctx.org_id, svc.today()):
        db.commit()
        notify.flush_emails(db)
    stmt = select(Notification).where(Notification.user_id == ctx.user.id, Notification.org_id == ctx.org_id)
    if unread:
        stmt = stmt.where(Notification.read_at.is_(None))
    if kind:
        stmt = stmt.where(Notification.kind == kind)
    rows = db.scalars(stmt.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(200)).all()
    unread_count = db.scalar(select(func.count()).select_from(Notification).where(
        Notification.user_id == ctx.user.id, Notification.org_id == ctx.org_id, Notification.read_at.is_(None)))
    return {
        "unread": unread_count,
        "items": [{
            "id": n.id, "kind": n.kind, "kind_label": notify.KIND_LABELS.get(n.kind, n.kind), "title": n.title,
            "body": n.body, "target_type": n.target_type, "target_id": n.target_id,
            "link": f"/handovers/{n.target_id}" if n.target_type == "handover" else f"/assets/{n.target_id}",
            "created_at": iso(n.created_at), "read_at": iso(n.read_at), "email_status": n.email_status,
        } for n in rows],
    }


class ReadIn(BaseModel):
    read: bool = True


@router.patch("/notifications/{notification_id}")
def mark_notification(notification_id: int, data: ReadIn, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    n = db.scalar(select(Notification).where(Notification.id == notification_id, Notification.user_id == ctx.user.id,
                                             Notification.org_id == ctx.org_id))
    if not n:
        raise ApiError(404, "not_found", "Bildirim bulunamadı.")
    n.read_at = utcnow() if data.read else None
    db.commit()
    return {"id": n.id, "read_at": iso(n.read_at)}


@router.post("/notifications/read-all")
def mark_all(ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    count = 0
    for n in db.scalars(select(Notification).where(Notification.user_id == ctx.user.id, Notification.org_id == ctx.org_id,
                                                   Notification.read_at.is_(None))):
        n.read_at = utcnow()
        count += 1
    db.commit()
    return {"updated": count}


@router.get("/audit")
def audit_log(
    q: str = "",
    actor_id: int | None = None,
    action: str = "",
    target_type: str = Query(default="", pattern="^(|handover|handover_item|asset|project|user|organization)$"),
    outcome: str = Query(default="", pattern="^(|success|blocked|denied)$"),
    handover_id: int | None = None,
    asset_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    ctx: Ctx = Depends(current_ctx),
    db: Session = Depends(get_db),
):
    if ctx.role not in ("admin", "auditor"):
        raise ApiError(403, "forbidden", "Denetim geçmişini yalnızca yönetici ve denetçi görüntüleyebilir.")
    stmt = select(AuditEvent).where(AuditEvent.org_id == ctx.org_id)
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(AuditEvent.target_label.ilike(like), AuditEvent.detail.ilike(like), AuditEvent.actor_name.ilike(like)))
    if actor_id:
        stmt = stmt.where(AuditEvent.actor_id == actor_id)
    if action:
        stmt = stmt.where(AuditEvent.action.like(action.rstrip("*") + "%") if action.endswith("*") else AuditEvent.action == action)
    if target_type:
        stmt = stmt.where(AuditEvent.target_type == target_type)
    if outcome:
        stmt = stmt.where(AuditEvent.outcome == outcome)
    if handover_id:
        stmt = stmt.where(AuditEvent.handover_id == handover_id)
    if asset_id:
        stmt = stmt.where(AuditEvent.asset_id == asset_id)
    if date_from:
        stmt = stmt.where(AuditEvent.created_at >= datetime.combine(date_from, time.min, tzinfo=timezone.utc))
    if date_to:
        stmt = stmt.where(AuditEvent.created_at < datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=timezone.utc))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc()).limit(limit).offset(offset)).all()
    actors = db.execute(select(AuditEvent.actor_id, AuditEvent.actor_name).where(AuditEvent.org_id == ctx.org_id)
                        .distinct()).all()
    return {
        "total": total,
        "items": [audit_view(e) for e in rows],
        "actions": audit_svc.ACTION_LABELS,
        "actors": sorted([{"id": a, "name": n} for a, n in actors if a], key=lambda x: x["name"]),
    }


@router.get("/meta")
def meta(ctx: Ctx = Depends(current_ctx)):
    from ..views import KIND_LABELS, ROLE_LABELS

    return {"kinds": KIND_LABELS, "roles": ROLE_LABELS, "item_states": svc.STATE_LABELS,
            "approvals": svc.APPROVAL_LABELS, "notification_kinds": notify.KIND_LABELS}
