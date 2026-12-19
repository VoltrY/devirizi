from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..errors import ApiError
from ..models import (
    Asset,
    AssetOwnership,
    Handover,
    Organization,
    Project,
    RoleMembership,
    User,
    UserSession,
)
from ..security import Ctx, current_ctx, hash_password, require_roles, utcnow
from ..services import audit
from ..services.handover import can_view, today
from ..views import (
    ENTRY_KIND_LABELS,
    PHASE_LABELS,
    ROLE_LABELS,
    OrgIndex,
    handover_summary,
    iso,
    membership_view,
    user_ref,
)

router = APIRouter(tags=["Kurum ve üyeler"])


def _membership(db: Session, ctx: Ctx, user_id: int) -> RoleMembership:
    m = db.scalar(select(RoleMembership).where(RoleMembership.org_id == ctx.org_id, RoleMembership.user_id == user_id))
    if not m:
        raise ApiError(404, "not_found", "Üye bulunamadı.")
    return m


@router.get("/members")
def list_members(ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(RoleMembership).where(RoleMembership.org_id == ctx.org_id)
        .order_by(RoleMembership.active.desc(), RoleMembership.id)
    ).all()
    owned = dict(db.execute(
        select(AssetOwnership.user_id, func.count()).where(
            AssetOwnership.org_id == ctx.org_id, AssetOwnership.valid_until.is_(None), AssetOwnership.kind == "primary"
        ).group_by(AssetOwnership.user_id)
    ).all())
    open_h = {}
    for h in db.scalars(select(Handover).where(Handover.org_id == ctx.org_id, Handover.status == "open")):
        for uid in (h.from_user_id, h.to_user_id):
            open_h[uid] = open_h.get(uid, 0) + 1
    return [
        {**membership_view(m), "primary_asset_count": owned.get(m.user_id, 0), "open_handover_count": open_h.get(m.user_id, 0)}
        for m in rows
    ]


class MemberIn(BaseModel):
    email: str = Field(min_length=5, max_length=180, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    display_name: str = Field(min_length=3, max_length=120)
    role: str = Field(pattern="^(admin|manager|it|auditor|member)$")
    title: str = Field(default="", max_length=80)
    initial_password: str = Field(min_length=10, max_length=200)


@router.post("/members", status_code=201)
def add_member(data: MemberIn, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    require_roles(ctx, "admin", message="Üye eklemek için kurum yöneticisi olmalısınız.")
    email = data.email.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if user and db.scalar(select(RoleMembership).where(RoleMembership.org_id == ctx.org_id, RoleMembership.user_id == user.id)):
        raise ApiError(409, "already_member", "Bu e-posta adresi zaten kurumun üyesi.")
    if not user:
        user = User(email=email, display_name=data.display_name.strip(), password_hash=hash_password(data.initial_password))
        db.add(user)
        db.flush()
    m = RoleMembership(org_id=ctx.org_id, user_id=user.id, role=data.role, title=data.title.strip())
    db.add(m)
    db.flush()
    audit.record(db, org_id=ctx.org_id, actor=ctx.user, action="member.created", target_type="user",
                 target_id=user.id, target_label=user.display_name, detail=f"Rol: {ROLE_LABELS[data.role]}")
    db.commit()
    return membership_view(m)


class MemberPatch(BaseModel):
    role: str | None = Field(default=None, pattern="^(admin|manager|it|auditor|member)$")
    title: str | None = Field(default=None, max_length=80)
    active: bool | None = None


@router.patch("/members/{user_id}")
def update_member(user_id: int, data: MemberPatch, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    require_roles(ctx, "admin", message="Rol ve üyelik değişikliğini yalnız kurum yöneticisi yapabilir.")
    m = _membership(db, ctx, user_id)
    if m.user_id == ctx.user.id and (data.role not in (None, m.role) or data.active is False):
        raise ApiError(422, "self_change", "Kendi rolünüzü değiştiremez veya üyeliğinizi pasifleştiremezsiniz.")
    losing_admin = m.role == "admin" and ((data.role and data.role != "admin") or data.active is False)
    if losing_admin:
        admins = db.scalar(select(func.count()).select_from(RoleMembership).where(
            RoleMembership.org_id == ctx.org_id, RoleMembership.role == "admin", RoleMembership.active.is_(True)))
        if admins <= 1:
            raise ApiError(409, "last_admin", "Kurumda en az bir aktif yönetici bulunmalıdır.")
    if data.role and data.role != m.role:
        old = m.role
        m.role = data.role
        audit.record(db, org_id=ctx.org_id, actor=ctx.user, action="member.role_changed", target_type="user",
                     target_id=m.user_id, target_label=m.user.display_name,
                     detail=f"{ROLE_LABELS[old]} → {ROLE_LABELS[data.role]}")
    if data.title is not None:
        m.title = data.title.strip()
    if data.active is not None and data.active != m.active:
        m.active = data.active
        if not data.active:
            m.deactivated_at = utcnow()
            # Pasifleştirilen üyenin bu kurumdaki açık oturumları iptal edilir
            for s in db.scalars(select(UserSession).where(
                    UserSession.user_id == m.user_id, UserSession.org_id == ctx.org_id, UserSession.revoked_at.is_(None))):
                s.revoked_at = utcnow()
            audit.record(db, org_id=ctx.org_id, actor=ctx.user, action="member.deactivated", target_type="user",
                         target_id=m.user_id, target_label=m.user.display_name,
                         detail="Kurum adına işlem yetkisi kaldırıldı; açık oturumları iptal edildi.")
        else:
            m.deactivated_at = None
            audit.record(db, org_id=ctx.org_id, actor=ctx.user, action="member.reactivated", target_type="user",
                         target_id=m.user_id, target_label=m.user.display_name)
    db.commit()
    return membership_view(m)


@router.get("/members/{user_id}")
def member_detail(user_id: int, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    if ctx.role == "member" and user_id != ctx.user.id:
        raise ApiError(403, "forbidden", "Ekip üyeleri yalnız kendi sorumluluk görünümünü açabilir.")
    m = _membership(db, ctx, user_id)
    idx = OrgIndex(db, ctx.org_id, today())
    current = db.scalars(select(AssetOwnership).where(
        AssetOwnership.org_id == ctx.org_id, AssetOwnership.user_id == user_id, AssetOwnership.valid_until.is_(None)
    )).all()
    past = db.scalars(select(AssetOwnership).where(
        AssetOwnership.org_id == ctx.org_id, AssetOwnership.user_id == user_id, AssetOwnership.valid_until.is_not(None)
    ).order_by(AssetOwnership.valid_until.desc())).all()
    asset_ids = {o.asset_id for o in current} | {o.asset_id for o in past}
    assets = {a.id: a for a in db.scalars(select(Asset).where(Asset.id.in_(asset_ids)))} if asset_ids else {}
    project_ids = {assets[o.asset_id].project_id for o in current}
    projects = db.scalars(select(Project).where(
        Project.org_id == ctx.org_id, or_(Project.id.in_(project_ids or {0}), Project.lead_user_id == user_id)
    ).order_by(Project.code)).all()
    handovers = db.scalars(select(Handover).where(
        Handover.org_id == ctx.org_id, or_(Handover.from_user_id == user_id, Handover.to_user_id == user_id)
    ).order_by(Handover.created_at.desc())).all()
    # Görme yetkisi olmayan paketler listelenmez (nesne bazlı izin)
    return {
        "membership": membership_view(m),
        "assets": [{**idx.asset_row(assets[o.asset_id]), "ownership_kind": o.kind, "since": iso(o.valid_from)}
                   for o in sorted(current, key=lambda o: assets[o.asset_id].code)],
        "projects": [{"id": p.id, "code": p.code, "name": p.name, "is_lead": p.lead_user_id == user_id,
                      "phase_label": PHASE_LABELS[p.phase],
                      "asset_count": sum(1 for o in current if assets[o.asset_id].project_id == p.id)}
                     for p in projects],
        "open_tasks": [{"project": {"id": p.id, "code": p.code, "name": p.name}, "title": e.title,
                        "kind_label": ENTRY_KIND_LABELS[e.kind], "due_date": iso(e.due_date)}
                       for p in projects if p.lead_user_id == user_id
                       for e in p.entries if e.kind in ("task", "deadline") and not e.done],
        "handovers": [{**handover_summary(h, idx.today),
                       "direction": "from" if h.from_user_id == user_id else "to"} for h in handovers if can_view(ctx, h)],
        "past_ownerships": [{"asset": {"id": o.asset_id, "code": assets[o.asset_id].code, "name": assets[o.asset_id].name},
                             "kind": o.kind, "from": iso(o.valid_from), "until": iso(o.valid_until),
                             "reason": o.ended_reason} for o in past],
    }


class OrgPatch(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=160)
    description: str | None = Field(default=None, max_length=1000)


@router.patch("/org")
def update_org(data: OrgPatch, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    require_roles(ctx, "admin", message="Kurum bilgilerini yalnızca yönetici düzenleyebilir.")
    org = db.get(Organization, ctx.org_id)
    if data.name:
        org.name = data.name.strip()
    if data.description is not None:
        org.description = data.description.strip()
    db.commit()
    return {"id": org.id, "name": org.name, "description": org.description}


@router.get("/directory")
def directory(ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    """Form seçicileri için aktif üye listesi."""
    rows = db.scalars(select(RoleMembership).where(RoleMembership.org_id == ctx.org_id, RoleMembership.active.is_(True))
                      .order_by(RoleMembership.id)).all()
    return [{**user_ref(m.user), "role": m.role, "role_label": ROLE_LABELS[m.role], "title": m.title} for m in rows]

