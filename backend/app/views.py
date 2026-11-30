"""API yanıt biçimleri. Parola özeti veya oturum verisi hiçbir yanıtta yer almaz."""
from __future__ import annotations

from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import (
    Asset,
    AssetOwnership,
    AuditEvent,
    Handover,
    HandoverItem,
    Project,
    RoleMembership,
    User,
)
from .services import audit as audit_svc
from .services.handover import APPROVAL_LABELS, STATE_LABELS, active_approvals, is_overdue
from .services.risk import RiskContext

KIND_LABELS = {
    "email": "E-posta hesabı",
    "social": "Sosyal medya",
    "code": "Kod deposu",
    "storage": "Dosya / klasör",
    "domain": "Alan adı",
    "document": "Belge",
    "service": "Servis paneli",
}
ROLE_LABELS = {
    "admin": "Organizasyon yöneticisi",
    "it": "BT sorumlusu",
    "auditor": "Danışman / denetçi",
    "member": "Ekip üyesi",
}


def iso(v):
    return v.isoformat() if v else None


def user_ref(u: User | None, active: bool | None = None) -> dict | None:
    if not u:
        return None
    d = {"id": u.id, "name": u.display_name, "email": u.email}
    if active is not None:
        d["active"] = active
    return d


class OrgIndex:
    """Bir kurumun sahiplik, üyelik ve açık devir bilgisini tek seferde yükler."""

    def __init__(self, db: Session, org_id: int, today: date):
        self.db = db
        self.org_id = org_id
        self.today = today
        self.members = {
            m.user_id: m
            for m in db.scalars(select(RoleMembership).where(RoleMembership.org_id == org_id))
        }
        self.primary: dict[int, User] = {}
        self.secondary: dict[int, list[User]] = defaultdict(list)
        for own in db.scalars(
            select(AssetOwnership).where(AssetOwnership.org_id == org_id, AssetOwnership.valid_until.is_(None))
        ):
            if own.kind == "primary":
                self.primary[own.asset_id] = own.user
            else:
                self.secondary[own.asset_id].append(own.user)
        self.open_items: dict[int, tuple[HandoverItem, Handover]] = {}
        for item, h in db.execute(
            select(HandoverItem, Handover).join(Handover).where(Handover.org_id == org_id, HandoverItem.is_open)
        ).all():
            self.open_items[item.asset_id] = (item, h)
        self.risk = RiskContext(db, org_id, today)

    def member_ref(self, u: User | None) -> dict | None:
        if not u:
            return None
        m = self.members.get(u.id)
        return user_ref(u, active=bool(m and m.active))

    def asset_row(self, a: Asset) -> dict:
        r = self.risk.for_asset(a)
        open_ = self.open_items.get(a.id)
        return {
            "id": a.id,
            "code": a.code,
            "name": a.name,
            "kind": a.kind,
            "kind_label": KIND_LABELS.get(a.kind, a.kind),
            "platform": a.platform,
            "identifier": a.identifier,
            "account_email": a.account_email.address if a.account_email else None,
            "project": {"id": a.project.id, "code": a.project.code, "name": a.project.name},
            "primary_owner": self.member_ref(self.primary.get(a.id)),
            "secondary_owners": [self.member_ref(u) for u in self.secondary.get(a.id, [])],
            "privileged": a.privileged,
            "last_verified_at": iso(a.last_verified_at),
            "risk": r.as_dict(),
            "active_handover": (
                {
                    "id": open_[1].id,
                    "code": open_[1].code,
                    "item_status": open_[0].status,
                    "item_status_label": STATE_LABELS[open_[0].status],
                    "overdue": is_overdue(open_[1], self.today),
                }
                if open_
                else None
            ),
        }


def project_row(p: Project, asset_count: int, open_handovers: int, lead: User | None) -> dict:
    return {
        "id": p.id,
        "code": p.code,
        "name": p.name,
        "description": p.description,
        "status": p.status,
        "lead": user_ref(lead),
        "asset_count": asset_count,
        "open_handover_count": open_handovers,
        "updated_at": iso(p.updated_at),
    }


def handover_summary(h: Handover, today: date) -> dict:
    counts = {k: 0 for k in STATE_LABELS}
    for i in h.items:
        counts[i.status] += 1
    return {
        "id": h.id,
        "code": h.code,
        "title": h.title,
        "status": h.status,
        "status_label": "Kapalı" if h.status == "closed" else "Açık",
        "overdue": is_overdue(h, today),
        "overdue_days": (today - h.due_date).days if is_overdue(h, today) else 0,
        "due_date": iso(h.due_date),
        "from_user": user_ref(h.from_user),
        "to_user": user_ref(h.to_user),
        "created_at": iso(h.created_at),
        "closed_at": iso(h.closed_at),
        "item_count": len(h.items),
        "counts": counts,
        "progress": {"approved": counts["approved"], "total": len(h.items)},
    }


def approval_view(a) -> dict:
    return {
        "id": a.id,
        "kind": a.kind,
        "label": APPROVAL_LABELS[a.kind],
        "revision": a.revision,
        "actor": user_ref(a.actor),
        "note": a.note,
        "created_at": iso(a.created_at),
        "invalidated_at": iso(a.invalidated_at),
        "invalidated_reason": a.invalidated_reason,
    }


def item_view(item: HandoverItem, idx: OrgIndex) -> dict:
    act = active_approvals(item)
    checks = []
    for kind in ("delivery", "acceptance", "it_removal", "auditor"):
        if kind == "auditor" and not item.requires_auditor:
            continue
        a = act.get(kind)
        checks.append(
            {
                "kind": kind,
                "label": APPROVAL_LABELS[kind],
                "done": a is not None,
                "actor": user_ref(a.actor) if a else None,
                "at": iso(a.created_at) if a else None,
                "note": a.note if a else "",
            }
        )
    objection = act.get("objection")
    return {
        "id": item.id,
        "status": item.status,
        "status_label": STATE_LABELS[item.status],
        "revision": item.revision,
        "requires_auditor": item.requires_auditor,
        "requires_auditor_reason": item.requires_auditor_reason,
        "requires_auditor_since": iso(item.requires_auditor_since),
        "asset": idx.asset_row(item.asset),
        "checks": checks,
        "open_objection": approval_view(objection) if objection else None,
        "history": [approval_view(a) for a in item.approvals],
    }


def audit_view(e: AuditEvent) -> dict:
    return {
        "id": e.id,
        "at": iso(e.created_at),
        "actor": {"id": e.actor_id, "name": e.actor_name},
        "action": e.action,
        "action_label": audit_svc.ACTION_LABELS.get(e.action, e.action),
        "target_type": e.target_type,
        "target_id": e.target_id,
        "target_label": e.target_label,
        "outcome": e.outcome,
        "outcome_label": audit_svc.OUTCOME_LABELS.get(e.outcome, e.outcome),
        "detail": e.detail,
        "handover_id": e.handover_id,
        "asset_id": e.asset_id,
    }


def membership_view(m: RoleMembership) -> dict:
    return {
        "id": m.id,
        "user": user_ref(m.user),
        "role": m.role,
        "role_label": ROLE_LABELS[m.role],
        "title": m.title,
        "active": m.active,
        "joined_at": iso(m.joined_at),
        "deactivated_at": iso(m.deactivated_at),
    }
