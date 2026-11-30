from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..errors import ApiError
from ..models import Asset, AssetProjectLink, Handover, HandoverItem, Project, User
from ..security import Ctx, current_ctx, require_roles
from ..services import audit
from ..services.handover import active_member, can_view, today
from ..views import OrgIndex, handover_summary, project_row

router = APIRouter(prefix="/projects", tags=["Projeler"])


def _counts(db: Session, org_id: int):
    assets = dict(db.execute(select(Asset.project_id, func.count()).where(Asset.org_id == org_id)
                             .group_by(Asset.project_id)).all())
    open_h = dict(db.execute(
        select(Asset.project_id, func.count(func.distinct(Handover.id)))
        .join(HandoverItem, HandoverItem.asset_id == Asset.id).join(Handover)
        .where(Asset.org_id == org_id, Handover.status == "open").group_by(Asset.project_id)
    ).all())
    return assets, open_h


def _get(db: Session, ctx: Ctx, project_id: int) -> Project:
    p = db.scalar(select(Project).where(Project.id == project_id, Project.org_id == ctx.org_id))
    if not p:
        raise ApiError(404, "not_found", "Proje bulunamadı.")
    return p


@router.get("")
def list_projects(q: str = "", ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    stmt = select(Project).where(Project.org_id == ctx.org_id).order_by(Project.code)
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Project.name.ilike(like), Project.code.ilike(like), Project.description.ilike(like)))
    assets, open_h = _counts(db, ctx.org_id)
    return [project_row(p, assets.get(p.id, 0), open_h.get(p.id, 0), db.get(User, p.lead_user_id) if p.lead_user_id else None)
            for p in db.scalars(stmt)]


class ProjectIn(BaseModel):
    code: str = Field(min_length=2, max_length=20, pattern=r"^[A-Z0-9-]+$")
    name: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=2000)
    lead_user_id: int | None = None


class ProjectPatch(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    lead_user_id: int | None = None
    status: str | None = Field(default=None, pattern="^(active|archived)$")


def _check_lead(db: Session, ctx: Ctx, uid: int | None) -> None:
    if uid is not None and not active_member(db, ctx.org_id, uid):
        raise ApiError(422, "invalid_member", "Proje sorumlusu bu kurumun aktif üyesi olmalıdır.")


@router.post("", status_code=201)
def create_project(data: ProjectIn, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    require_roles(ctx, "admin", message="Proje oluşturmak için organizasyon yöneticisi olmalısınız.")
    _check_lead(db, ctx, data.lead_user_id)
    p = Project(org_id=ctx.org_id, code=data.code, name=data.name.strip(), description=data.description.strip(),
                lead_user_id=data.lead_user_id)
    db.add(p)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "duplicate", "Aynı kod veya ada sahip bir proje zaten var.") from exc
    audit.record(db, org_id=ctx.org_id, actor=ctx.user, action="project.created", target_type="project",
                 target_id=p.id, target_label=f"{p.code} · {p.name}")
    db.commit()
    return project_row(p, 0, 0, db.get(User, p.lead_user_id) if p.lead_user_id else None)


@router.patch("/{project_id}")
def update_project(project_id: int, data: ProjectPatch, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    require_roles(ctx, "admin", message="Projeyi yalnızca organizasyon yöneticisi düzenleyebilir.")
    p = _get(db, ctx, project_id)
    changes = []
    fields = data.model_dump(exclude_unset=True)
    if "lead_user_id" in fields:
        _check_lead(db, ctx, data.lead_user_id)
    for key, value in fields.items():
        if isinstance(value, str):
            value = value.strip()
        if getattr(p, key) != value:
            changes.append(key)
            setattr(p, key, value)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "duplicate", "Aynı ada sahip bir proje zaten var.") from exc
    if changes:
        audit.record(db, org_id=ctx.org_id, actor=ctx.user, action="project.updated", target_type="project",
                     target_id=p.id, target_label=f"{p.code} · {p.name}", detail="Değişen alanlar: " + ", ".join(changes))
    db.commit()
    assets, open_h = _counts(db, ctx.org_id)
    return project_row(p, assets.get(p.id, 0), open_h.get(p.id, 0), db.get(User, p.lead_user_id) if p.lead_user_id else None)


@router.get("/{project_id}")
def project_detail(project_id: int, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    p = _get(db, ctx, project_id)
    idx = OrgIndex(db, ctx.org_id, today())
    primary_assets = db.scalars(select(Asset).where(Asset.project_id == p.id).order_by(Asset.code)).all()
    linked = db.scalars(select(Asset).join(AssetProjectLink, AssetProjectLink.asset_id == Asset.id)
                        .where(AssetProjectLink.project_id == p.id).order_by(Asset.code)).all()
    rows = [idx.asset_row(a) for a in primary_assets]
    linked_rows = [idx.asset_row(a) for a in linked]
    people: dict[int, dict] = {}
    for r in rows + linked_rows:
        for ref, kind in [(r["primary_owner"], "primary")] + [(s, "secondary") for s in r["secondary_owners"]]:
            if not ref:
                continue
            entry = people.setdefault(ref["id"], {**ref, "primary": 0, "secondary": 0})
            entry[kind] += 1
    asset_ids = [a.id for a in primary_assets] + [a.id for a in linked]
    handovers = db.scalars(
        select(Handover).join(HandoverItem).where(Handover.org_id == ctx.org_id, HandoverItem.asset_id.in_(asset_ids or [0]))
        .distinct().order_by(Handover.created_at.desc())
    ).all()
    assets, open_h = _counts(db, ctx.org_id)
    return {
        **project_row(p, assets.get(p.id, 0), open_h.get(p.id, 0), db.get(User, p.lead_user_id) if p.lead_user_id else None),
        "assets": rows,
        "linked_assets": linked_rows,
        "people": sorted(people.values(), key=lambda x: (-x["primary"], x["name"])),
        "handovers": [handover_summary(h, idx.today) for h in handovers if can_view(ctx, h)],
    }
