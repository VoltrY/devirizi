from __future__ import annotations

import re
from datetime import date

from fastapi import APIRouter, Depends, Query
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..errors import ApiError
from ..models import (
    AccountEmail,
    Asset,
    AssetOwnership,
    AssetProjectLink,
    AuditEvent,
    HandoverItem,
    Project,
)
from ..security import Ctx, current_ctx, require_roles, utcnow
from ..services import audit
from ..services.handover import (
    STATE_LABELS,
    active_member,
    can_view,
    escalate_open_items_for_asset,
    primary_owner_id,
    today,
)
from ..views import KIND_LABELS, OrgIndex, audit_view, iso, user_ref

router = APIRouter(prefix="/assets", tags=["Dijital varlıklar"])

# Gizli bilgi girişini engelleyen basit koruma (V-05): parola, token, anahtar biçimindeki değerler reddedilir.
SECRET_PATTERN = re.compile(
    r"(?i)(parola|şifre|sifre|password|passwd|token|api[\s_-]?key|secret|gizli\s*anahtar)\s*[:=]\s*\S+"
    r"|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,}"
)


def _no_secret(value: str | None) -> str | None:
    if value and SECRET_PATTERN.search(value):
        raise ValueError("Parola, erişim anahtarı veya token kaydedilemez.")
    return value


def _email(v: str | None) -> str | None:
    if v is None or not v.strip():
        return None
    v = v.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
        raise ValueError("Geçerli bir e-posta adresi girin.")
    return v


SafeName = Annotated[str, Field(min_length=2, max_length=140), AfterValidator(_no_secret)]
SafeShort = Annotated[str, Field(max_length=200), AfterValidator(_no_secret)]
SafeNotes = Annotated[str, Field(max_length=2000), AfterValidator(_no_secret)]
EmailOpt = Annotated[str | None, Field(max_length=180), AfterValidator(_email)]
Kind = Annotated[str, Field(pattern="^(email|social|code|storage|domain|document|service)$")]


class AssetIn(BaseModel):
    name: SafeName
    kind: Kind
    platform: SafeShort = ""
    identifier: SafeShort = ""
    project_id: int
    account_email: EmailOpt = None
    primary_owner_id: int
    secondary_owner_ids: list[int] = Field(default_factory=list, max_length=5)
    privileged: bool = False
    last_verified_at: date | None = None
    notes: SafeNotes = ""
    linked_project_ids: list[int] = Field(default_factory=list, max_length=10)


class AssetPatch(BaseModel):
    name: SafeName | None = None
    kind: Kind | None = None
    platform: SafeShort | None = None
    identifier: SafeShort | None = None
    project_id: int | None = None
    account_email: EmailOpt = None
    primary_owner_id: int | None = None
    secondary_owner_ids: list[int] | None = Field(default=None, max_length=5)
    privileged: bool | None = None
    last_verified_at: date | None = None
    notes: SafeNotes | None = None
    linked_project_ids: list[int] | None = Field(default=None, max_length=10)


OWNER_EDITABLE = {"name", "platform", "identifier", "account_email", "notes", "last_verified_at"}


def _get(db: Session, ctx: Ctx, asset_id: int, lock: bool = False) -> Asset:
    stmt = select(Asset).where(Asset.id == asset_id, Asset.org_id == ctx.org_id)
    if lock:
        stmt = stmt.with_for_update(of=Asset)
    a = db.scalar(stmt)
    if not a:
        raise ApiError(404, "not_found", "Varlık bulunamadı.")
    return a


def _project(db: Session, ctx: Ctx, pid: int) -> Project:
    p = db.scalar(select(Project).where(Project.id == pid, Project.org_id == ctx.org_id))
    if not p:
        raise ApiError(422, "invalid_project", "Seçilen proje bu kuruma ait değil.")
    return p


def _account_email(db: Session, ctx: Ctx, address: str | None) -> int | None:
    if not address:
        return None
    rec = db.scalar(select(AccountEmail).where(AccountEmail.org_id == ctx.org_id, AccountEmail.address == address))
    if not rec:
        rec = AccountEmail(org_id=ctx.org_id, address=address)
        db.add(rec)
        db.flush()
    return rec.id


def _check_people(db: Session, ctx: Ctx, primary: int, secondary: list[int]) -> None:
    for uid in [primary, *secondary]:
        if not active_member(db, ctx.org_id, uid):
            raise ApiError(422, "invalid_member", "Sorumlu bu kurumun aktif üyesi olmalıdır.")
    if primary in secondary:
        raise ApiError(422, "duplicate_owner", "Birincil sorumlu aynı zamanda ikinci sorumlu olamaz.")
    if len(set(secondary)) != len(secondary):
        raise ApiError(422, "duplicate_owner", "Aynı kişi iki kez ikinci sorumlu olarak eklenemez.")


def _next_code(db: Session, org_id: int) -> str:
    last = db.scalar(select(func.max(Asset.code)).where(Asset.org_id == org_id))
    seq = int(last.split("-")[1]) + 1 if last else 1
    return f"VRL-{seq:04d}"


def _set_links(db: Session, ctx: Ctx, asset: Asset, ids: list[int]) -> None:
    for pid in ids:
        _project(db, ctx, pid)
    for link in db.scalars(select(AssetProjectLink).where(AssetProjectLink.asset_id == asset.id)):
        db.delete(link)
    db.flush()
    for pid in sorted(set(ids) - {asset.project_id}):
        db.add(AssetProjectLink(org_id=ctx.org_id, asset_id=asset.id, project_id=pid))


@router.get("")
def list_assets(
    q: str = "",
    kind: str = "",
    project_id: int | None = None,
    owner_id: int | None = None,
    risk: str = Query(default="", pattern="^(|low|medium|high)$"),
    handover: str = Query(default="", pattern="^(|active|none)$"),
    sort: str = Query(default="code", pattern="^(code|name|kind|project|owner|risk|last_verified_at)$"),
    order: str = Query(default="asc", pattern="^(asc|desc)$"),
    ctx: Ctx = Depends(current_ctx),
    db: Session = Depends(get_db),
):
    stmt = select(Asset).where(Asset.org_id == ctx.org_id)
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.outerjoin(AccountEmail, AccountEmail.id == Asset.account_email_id).where(
            or_(Asset.name.ilike(like), Asset.code.ilike(like), Asset.platform.ilike(like),
                Asset.identifier.ilike(like), AccountEmail.address.ilike(like)))
    if kind:
        stmt = stmt.where(Asset.kind == kind)
    if project_id:
        stmt = stmt.where(Asset.project_id == project_id)
    idx = OrgIndex(db, ctx.org_id, today())
    rows = [idx.asset_row(a) for a in db.scalars(stmt)]
    if owner_id:
        rows = [r for r in rows if (r["primary_owner"] and r["primary_owner"]["id"] == owner_id)
                or any(s["id"] == owner_id for s in r["secondary_owners"])]
    if risk:
        rows = [r for r in rows if r["risk"]["level"] == risk]
    if handover == "active":
        rows = [r for r in rows if r["active_handover"]]
    elif handover == "none":
        rows = [r for r in rows if not r["active_handover"]]
    keys = {
        "code": lambda r: r["code"],
        "name": lambda r: r["name"].lower(),
        "kind": lambda r: r["kind_label"],
        "project": lambda r: r["project"]["name"],
        "owner": lambda r: (r["primary_owner"] or {}).get("name", ""),
        "risk": lambda r: r["risk"]["score"],
        "last_verified_at": lambda r: r["last_verified_at"] or "",
    }
    rows.sort(key=keys[sort], reverse=order == "desc")
    return {"items": rows, "total": len(rows), "kinds": KIND_LABELS}


@router.post("", status_code=201)
def create_asset(data: AssetIn, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    require_roles(ctx, "admin", message="Varlık eklemek için organizasyon yöneticisi olmalısınız.")
    _project(db, ctx, data.project_id)
    _check_people(db, ctx, data.primary_owner_id, data.secondary_owner_ids)
    if data.last_verified_at and data.last_verified_at > today():
        raise ApiError(422, "future_date", "Son doğrulama tarihi gelecekte olamaz.")
    a = Asset(org_id=ctx.org_id, code=_next_code(db, ctx.org_id), name=data.name.strip(), kind=data.kind,
              platform=data.platform.strip(), identifier=data.identifier.strip(), project_id=data.project_id,
              account_email_id=_account_email(db, ctx, data.account_email), privileged=data.privileged,
              last_verified_at=data.last_verified_at, notes=data.notes.strip())
    db.add(a)
    db.flush()
    db.add(AssetOwnership(org_id=ctx.org_id, asset_id=a.id, user_id=data.primary_owner_id, kind="primary"))
    for uid in data.secondary_owner_ids:
        db.add(AssetOwnership(org_id=ctx.org_id, asset_id=a.id, user_id=uid, kind="secondary"))
    _set_links(db, ctx, a, data.linked_project_ids)
    audit.record(db, org_id=ctx.org_id, actor=ctx.user, action="asset.created", target_type="asset", target_id=a.id,
                 target_label=f"{a.code} · {a.name}", asset_id=a.id)
    db.commit()
    return OrgIndex(db, ctx.org_id, today()).asset_row(a)


@router.patch("/{asset_id}")
def update_asset(asset_id: int, data: AssetPatch, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    a = _get(db, ctx, asset_id, lock=True)
    fields = data.model_dump(exclude_unset=True)
    is_owner = primary_owner_id(db, a.id) == ctx.user.id
    if not ctx.is_admin:
        if not is_owner:
            raise ApiError(403, "forbidden", "Bu varlığı yalnızca yönetici veya birincil sorumlu düzenleyebilir.")
        forbidden = set(fields) - OWNER_EDITABLE
        if forbidden:
            raise ApiError(403, "forbidden", "Sorumlu, sahiplik, proje, tür ve ayrıcalık alanlarını yalnızca yönetici değiştirebilir.")
    changes: list[str] = []
    if "last_verified_at" in fields and fields["last_verified_at"] and fields["last_verified_at"] > today():
        raise ApiError(422, "future_date", "Son doğrulama tarihi gelecekte olamaz.")
    if "project_id" in fields and fields["project_id"] is not None:
        _project(db, ctx, fields["project_id"])
    if "account_email" in fields:
        new_id = _account_email(db, ctx, fields.pop("account_email"))
        if new_id != a.account_email_id:
            a.account_email_id = new_id
            changes.append("hesap e-postası")
    owner_change = "primary_owner_id" in fields or "secondary_owner_ids" in fields
    if owner_change:
        open_item = db.scalar(select(HandoverItem).where(HandoverItem.asset_id == a.id, HandoverItem.is_open))
        cur_primary = primary_owner_id(db, a.id)
        new_primary = fields.pop("primary_owner_id", None) or cur_primary
        cur_secondary = set(db.scalars(select(AssetOwnership.user_id).where(
            AssetOwnership.asset_id == a.id, AssetOwnership.kind == "secondary", AssetOwnership.valid_until.is_(None))))
        new_secondary = fields.pop("secondary_owner_ids", None)
        new_secondary = list(cur_secondary) if new_secondary is None else new_secondary
        if open_item and new_primary != cur_primary:
            raise ApiError(409, "asset_in_open_handover",
                           f"Varlık {open_item.handover.code} paketinde açık devirde; birincil sorumlu ancak devir kapanışıyla değişir.")
        _check_people(db, ctx, new_primary, new_secondary)
        stamp = utcnow()
        if new_primary != cur_primary:
            for own in db.scalars(select(AssetOwnership).where(AssetOwnership.asset_id == a.id, AssetOwnership.valid_until.is_(None),
                                                               AssetOwnership.kind == "primary")):
                own.valid_until, own.ended_reason = stamp, "Yönetici tarafından değiştirildi"
            db.flush()
            for own in db.scalars(select(AssetOwnership).where(AssetOwnership.asset_id == a.id, AssetOwnership.valid_until.is_(None),
                                                               AssetOwnership.user_id == new_primary)):
                own.valid_until, own.ended_reason = stamp, "Birincil sorumluluğa geçti"
            db.flush()
            db.add(AssetOwnership(org_id=ctx.org_id, asset_id=a.id, user_id=new_primary, kind="primary", valid_from=stamp))
            changes.append("birincil sorumlu")
        if set(new_secondary) != cur_secondary or new_primary != cur_primary:
            for own in db.scalars(select(AssetOwnership).where(
                    AssetOwnership.asset_id == a.id, AssetOwnership.valid_until.is_(None), AssetOwnership.kind == "secondary",
                    AssetOwnership.user_id.not_in(new_secondary or [0]))):
                own.valid_until, own.ended_reason = stamp, "İkinci sorumluluktan çıkarıldı"
            db.flush()
            existing = set(db.scalars(select(AssetOwnership.user_id).where(
                AssetOwnership.asset_id == a.id, AssetOwnership.valid_until.is_(None))))
            for uid in new_secondary:
                if uid not in existing:
                    db.add(AssetOwnership(org_id=ctx.org_id, asset_id=a.id, user_id=uid, kind="secondary", valid_from=stamp))
            if set(new_secondary) != cur_secondary:
                changes.append("ikinci sorumlular")
    links = fields.pop("linked_project_ids", None)
    if links is not None:
        _set_links(db, ctx, a, links)
        changes.append("bağlantılı projeler")
    for key, value in fields.items():
        if isinstance(value, str):
            value = value.strip()
        if value is None and key in {"name", "kind", "project_id", "privileged"}:
            continue
        if getattr(a, key) != value:
            setattr(a, key, value)
            changes.append({"name": "ad", "kind": "tür", "platform": "platform", "identifier": "tanımlayıcı",
                            "project_id": "proje", "privileged": "ayrıcalık", "last_verified_at": "son doğrulama",
                            "notes": "notlar"}.get(key, key))
    if changes:
        audit.record(db, org_id=ctx.org_id, actor=ctx.user,
                     action="asset.owner_changed" if "birincil sorumlu" in changes else "asset.updated",
                     target_type="asset", target_id=a.id, target_label=f"{a.code} · {a.name}",
                     detail="Değişen alanlar: " + ", ".join(changes), asset_id=a.id)
        escalate_open_items_for_asset(db, ctx, a, "Varlık güncellemesi sonrası")
    db.commit()
    return OrgIndex(db, ctx.org_id, today()).asset_row(a)


@router.post("/{asset_id}/verify")
def verify_asset(asset_id: int, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    """Birincil sorumlu veya yönetici, varlığın sahiplik/erişim bilgisinin güncel olduğunu beyan eder."""
    a = _get(db, ctx, asset_id, lock=True)
    if not ctx.is_admin and primary_owner_id(db, a.id) != ctx.user.id:
        raise ApiError(403, "forbidden", "Sahipliği yalnızca birincil sorumlu veya yönetici doğrulayabilir.")
    a.last_verified_at = today()
    audit.record(db, org_id=ctx.org_id, actor=ctx.user, action="asset.verified", target_type="asset", target_id=a.id,
                 target_label=f"{a.code} · {a.name}", detail="Sahiplik ve erişim bilgisi güncel olarak beyan edildi (insan beyanı).",
                 asset_id=a.id)
    db.commit()
    return OrgIndex(db, ctx.org_id, today()).asset_row(a)


@router.get("/{asset_id}")
def asset_detail(asset_id: int, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    a = _get(db, ctx, asset_id)
    idx = OrgIndex(db, ctx.org_id, today())
    row = idx.asset_row(a)
    linked = db.scalars(select(Project).join(AssetProjectLink, AssetProjectLink.project_id == Project.id)
                        .where(AssetProjectLink.asset_id == a.id).order_by(Project.code)).all()
    ownerships = db.scalars(select(AssetOwnership).where(AssetOwnership.asset_id == a.id)
                            .order_by(AssetOwnership.valid_from.desc(), AssetOwnership.id.desc())).all()
    items = db.scalars(select(HandoverItem).where(HandoverItem.asset_id == a.id).order_by(HandoverItem.id.desc())).all()
    can_audit = ctx.role in ("admin", "auditor")
    events = db.scalars(select(AuditEvent).where(AuditEvent.org_id == ctx.org_id, AuditEvent.asset_id == a.id)
                        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc()).limit(50)).all() if can_audit else []
    return {
        **row,
        "notes": a.notes,
        "created_at": iso(a.created_at),
        "updated_at": iso(a.updated_at),
        "projects": [{"id": a.project.id, "code": a.project.code, "name": a.project.name, "primary": True}]
        + [{"id": p.id, "code": p.code, "name": p.name, "primary": False} for p in linked],
        "ownership_history": [
            {"id": o.id, "user": idx.member_ref(o.user), "kind": o.kind, "from": iso(o.valid_from), "until": iso(o.valid_until),
             "reason": o.ended_reason, "handover_id": o.source_handover_id}
            for o in ownerships
        ],
        "handovers": [
            {"id": i.handover.id, "code": i.handover.code, "title": i.handover.title, "status": i.handover.status,
             "item_status": i.status, "item_status_label": STATE_LABELS[i.status], "revision": i.revision,
             "from_user": user_ref(i.handover.from_user), "to_user": user_ref(i.handover.to_user),
             "due_date": iso(i.handover.due_date), "closed_at": iso(i.handover.closed_at),
             "visible": can_view(ctx, i.handover)}
            for i in items
        ],
        "audit": [audit_view(e) for e in events],
        "audit_visible": can_audit,
        "permissions": {
            "edit": ctx.is_admin or row["primary_owner"] is not None and row["primary_owner"]["id"] == ctx.user.id,
            "edit_all": ctx.is_admin,
            "verify": ctx.is_admin or row["primary_owner"] is not None and row["primary_owner"]["id"] == ctx.user.id,
        },
    }
