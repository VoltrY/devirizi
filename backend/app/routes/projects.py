from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import AfterValidator, BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..errors import ApiError
from ..models import Asset, Handover, HandoverItem, Project, ProjectEntry
from ..security import Ctx, current_ctx, visible_asset_ids, visible_project_ids
from ..services import audit
from ..services.handover import active_member, can_view, project_context_changed, today
from ..views import ENTRY_KIND_LABELS, PHASE_LABELS, OrgIndex, entry_view, handover_summary, project_row

router = APIRouter(prefix="/projects", tags=["Projeler"])

Phase = Annotated[str, Field(pattern="^(planning|development|testing|live|closing)$")]


def _not_blank(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("Boş bırakılamaz.")
    return value


def _http_url(value: str) -> str:
    value = value.strip()
    if value and not value.lower().startswith(("https://", "http://")):
        raise ValueError("Bağlantı http:// veya https:// ile başlamalıdır.")
    return value


Title = Annotated[str, Field(min_length=1, max_length=200), AfterValidator(_not_blank)]
Url = Annotated[str, Field(max_length=500), AfterValidator(_http_url)]


def _counts(db: Session, org_id: int) -> tuple[dict[int, int], dict[int, int]]:
    assets = dict(db.execute(select(Asset.project_id, func.count()).where(Asset.org_id == org_id)
                             .group_by(Asset.project_id)).all())
    open_h: dict[int, set[int]] = {}
    rows = db.execute(
        select(func.coalesce(HandoverItem.project_id, Asset.project_id), Handover.id)
        .select_from(HandoverItem).join(Handover).outerjoin(Asset, Asset.id == HandoverItem.asset_id)
        .where(Handover.org_id == org_id, Handover.status == "open")
    ).all()
    for project_id, handover_id in rows:
        open_h.setdefault(project_id, set()).add(handover_id)
    return assets, {k: len(v) for k, v in open_h.items()}


def _get(db: Session, ctx: Ctx, project_id: int, lock: bool = False) -> Project:
    stmt = select(Project).where(Project.id == project_id, Project.org_id == ctx.org_id)
    if lock:
        stmt = stmt.with_for_update(of=Project)
    p = db.scalar(stmt)
    visible = visible_project_ids(db, ctx)
    if not p or (visible is not None and p.id not in visible):
        raise ApiError(404, "not_found", "Proje bulunamadı.")
    return p


def _require_edit(ctx: Ctx, p: Project) -> None:
    if not (ctx.manages_inventory or p.lead_user_id == ctx.user.id):
        raise ApiError(403, "forbidden", "Projeyi yönetici, proje yöneticisi veya proje sorumlusu düzenleyebilir.")


def _row(db: Session, ctx: Ctx, p: Project) -> dict:
    assets, open_h = _counts(db, ctx.org_id)
    return {**project_row(p, assets.get(p.id, 0), open_h.get(p.id, 0)),
            "can_edit": ctx.manages_inventory or p.lead_user_id == ctx.user.id}


@router.get("")
def list_projects(q: str = "", ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    stmt = select(Project).where(Project.org_id == ctx.org_id).order_by(Project.code)
    visible = visible_project_ids(db, ctx)
    if visible is not None:
        stmt = stmt.where(Project.id.in_(visible or {0}))
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Project.name.ilike(like), Project.code.ilike(like), Project.description.ilike(like)))
    assets, open_h = _counts(db, ctx.org_id)
    return [project_row(p, assets.get(p.id, 0), open_h.get(p.id, 0)) for p in db.scalars(stmt)]


class ProjectIn(BaseModel):
    code: str = Field(min_length=2, max_length=20, pattern=r"^[A-Z0-9-]+$")
    name: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=2000)
    phase: Phase = "planning"
    lead_user_id: int | None = None


class ProjectPatch(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    phase: Phase | None = None
    lead_user_id: int | None = None
    status: str | None = Field(default=None, pattern="^(active|archived)$")


def _check_lead(db: Session, ctx: Ctx, uid: int | None) -> None:
    if uid is not None and not active_member(db, ctx.org_id, uid):
        raise ApiError(422, "invalid_member", "Proje sorumlusu bu kurumun aktif üyesi olmalıdır.")


@router.post("", status_code=201)
def create_project(data: ProjectIn, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    if not ctx.manages_inventory:
        raise ApiError(403, "forbidden", "Proje oluşturmak için kurum yöneticisi veya proje yöneticisi olmalısınız.")
    _check_lead(db, ctx, data.lead_user_id)
    p = Project(org_id=ctx.org_id, code=data.code, name=data.name.strip(), description=data.description.strip(),
                phase=data.phase, lead_user_id=data.lead_user_id)
    db.add(p)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "duplicate", "Aynı kod veya ada sahip bir proje zaten var.") from exc
    audit.record(db, org_id=ctx.org_id, actor=ctx.user, action="project.created", target_type="project",
                 target_id=p.id, target_label=f"{p.code} · {p.name}")
    db.commit()
    return _row(db, ctx, p)


@router.patch("/{project_id}")
def update_project(project_id: int, data: ProjectPatch, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    p = _get(db, ctx, project_id, lock=True)
    _require_edit(ctx, p)
    fields = data.model_dump(exclude_unset=True)
    if ("lead_user_id" in fields or "status" in fields) and not ctx.manages_inventory:
        raise ApiError(403, "forbidden", "Proje sorumlusunu ve durumunu yalnız yönetici veya proje yöneticisi değiştirebilir.")
    if "lead_user_id" in fields and fields["lead_user_id"] != p.lead_user_id:
        _check_lead(db, ctx, fields["lead_user_id"])
        open_item = db.scalar(select(HandoverItem).where(HandoverItem.project_id == p.id, HandoverItem.is_open))
        if open_item:
            raise ApiError(409, "project_in_open_handover",
                           f"Proje {open_item.handover.code} paketinde açık devirde; sorumlu ancak devir kapanışıyla değişir.")
    changes = []
    for key, value in fields.items():
        if isinstance(value, str):
            value = value.strip()
        if value is None and key in {"name", "phase", "status"}:
            continue
        if getattr(p, key) != value:
            changes.append({"name": "ad", "description": "açıklama", "phase": "aşama", "lead_user_id": "sorumlu",
                            "status": "durum"}[key])
            setattr(p, key, value)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "duplicate", "Aynı ada sahip bir proje zaten var.") from exc
    if changes:
        audit.record(db, org_id=ctx.org_id, actor=ctx.user, action="project.updated", target_type="project",
                     target_id=p.id, target_label=f"{p.code} · {p.name}", detail="Değişen alanlar: " + ", ".join(changes))
        if "aşama" in changes:
            project_context_changed(db, ctx, p, "aşama")
    db.commit()
    db.refresh(p)
    return _row(db, ctx, p)


@router.get("/{project_id}")
def project_detail(project_id: int, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    p = _get(db, ctx, project_id)
    idx = OrgIndex(db, ctx.org_id, today())
    visible_assets = visible_asset_ids(db, ctx)
    assets = db.scalars(select(Asset).where(Asset.project_id == p.id).order_by(Asset.code)).all()
    asset_ids = [a.id for a in assets]
    handovers = db.scalars(
        select(Handover).join(HandoverItem).where(
            Handover.org_id == ctx.org_id,
            or_(HandoverItem.asset_id.in_(asset_ids or [0]), HandoverItem.project_id == p.id))
        .distinct().order_by(Handover.created_at.desc())
    ).all()
    return {
        **_row(db, ctx, p),
        "entries": [entry_view(e) for e in p.entries],
        "assets": [idx.asset_row(a) for a in assets if visible_assets is None or a.id in visible_assets],
        "handovers": [handover_summary(h, idx.today) for h in handovers if can_view(ctx, h)],
        "phases": PHASE_LABELS,
        "entry_kinds": ENTRY_KIND_LABELS,
    }


class EntryIn(BaseModel):
    kind: str = Field(pattern="^(task|decision|deadline|link)$")
    title: Title
    body: str = Field(default="", max_length=2000)
    url: Url = ""
    due_date: date | None = None


class EntryPatch(BaseModel):
    title: Title | None = None
    body: str | None = Field(default=None, max_length=2000)
    url: Url | None = None
    due_date: date | None = None
    done: bool | None = None


def _check_entry(kind: str, url: str, due: date | None) -> None:
    if kind == "link" and not url:
        raise ApiError(422, "url_required", "Doküman bağlantısı için adres zorunludur.")
    if kind == "deadline" and not due:
        raise ApiError(422, "date_required", "Kritik tarih için tarih zorunludur.")


def _entry(db: Session, p: Project, entry_id: int) -> ProjectEntry:
    e = db.scalar(select(ProjectEntry).where(ProjectEntry.id == entry_id, ProjectEntry.project_id == p.id))
    if not e:
        raise ApiError(404, "not_found", "Kayıt bulunamadı.")
    return e


def _entry_audit(db: Session, ctx: Ctx, p: Project, action: str, e: ProjectEntry) -> None:
    audit.record(db, org_id=ctx.org_id, actor=ctx.user, action=action, target_type="project", target_id=p.id,
                 target_label=f"{p.code} · {p.name}", detail=f"{ENTRY_KIND_LABELS[e.kind]}: {e.title}")
    project_context_changed(db, ctx, p, ENTRY_KIND_LABELS[e.kind].lower())


@router.post("/{project_id}/entries", status_code=201)
def add_entry(project_id: int, data: EntryIn, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    p = _get(db, ctx, project_id, lock=True)
    _require_edit(ctx, p)
    _check_entry(data.kind, data.url, data.due_date)
    e = ProjectEntry(org_id=ctx.org_id, project_id=p.id, kind=data.kind, title=data.title, body=data.body.strip(),
                     url=data.url, due_date=data.due_date, created_by_id=ctx.user.id)
    db.add(e)
    db.flush()
    db.refresh(p)
    _entry_audit(db, ctx, p, "project.entry_added", e)
    db.commit()
    return entry_view(e)


@router.patch("/{project_id}/entries/{entry_id}")
def update_entry(project_id: int, entry_id: int, data: EntryPatch, ctx: Ctx = Depends(current_ctx),
                 db: Session = Depends(get_db)):
    p = _get(db, ctx, project_id, lock=True)
    _require_edit(ctx, p)
    e = _entry(db, p, entry_id)
    for key, value in data.model_dump(exclude_unset=True).items():
        if isinstance(value, str):
            value = value.strip()
        if value is None and key in {"title", "body", "url", "done"}:
            continue
        setattr(e, key, value)
    _check_entry(e.kind, e.url, e.due_date)
    db.flush()
    _entry_audit(db, ctx, p, "project.entry_updated", e)
    db.commit()
    return entry_view(e)


@router.delete("/{project_id}/entries/{entry_id}")
def delete_entry(project_id: int, entry_id: int, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    p = _get(db, ctx, project_id, lock=True)
    _require_edit(ctx, p)
    e = _entry(db, p, entry_id)
    db.delete(e)
    db.flush()
    db.refresh(p)
    _entry_audit(db, ctx, p, "project.entry_deleted", e)
    db.commit()
    return {"ok": True}
