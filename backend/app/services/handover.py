"""Devir paketi iş kuralları ve madde durum makinesi (İ-08 … İ-15, İ-17).

Bir madde ya bir dijital varlığı ya da bir projenin bilgisini (aşama, açık işler, kararlar,
kritik tarihler, bağlantılar) devreder. Proje maddesi için teslim ve devralan kabulü yeterlidir;
BT ve denetçi onayı yalnız varlık maddelerinde aranır.

Durum geçişleri (Ek A.4):
    Bekliyor      → Teslim Edildi   devredenin teslim beyanı
    Teslim Edildi → Eksik           devralanın gerekçeli eksik bildirimi
    Eksik         → Teslim Edildi   devredenin düzeltme açıklamalı yeniden teslimi (yeni revizyon,
                                    önceki kabul ve onaylar geçersiz)
    Teslim Edildi → Onaylandı       devralan kabulü + BT manuel onayı + (gerekirse) denetçi onayı
    Onaylandı     → Eksik           paket açıkken devralanın yeni gerekçeli itirazı; onaylar geçersiz

Tüm yazma işlemleri paket satırını SELECT ... FOR UPDATE ile kilitler; böylece madde işlemleri ve
kapanış aynı paket üzerinde sıralanır, eşzamanlı iki kapanış aynı anda ilerleyemez.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import (
    Approval,
    Asset,
    AssetOwnership,
    Handover,
    HandoverItem,
    Project,
    RoleMembership,
    User,
)
from ..security import Ctx, utcnow
from . import audit, notify
from .risk import RiskContext

STATE_LABELS = {
    "pending": "Bekliyor",
    "delivered": "Teslim Edildi",
    "missing": "Eksik",
    "approved": "Onaylandı",
}
APPROVAL_LABELS = {
    "delivery": "Teslim beyanı",
    "acceptance": "Devralan doğrulaması",
    "objection": "Eksik bildirimi",
    "it_removal": "BT manuel erişim kaldırma onayı",
    "auditor": "Denetçi onayı",
}
ACTIONS = ("deliver", "accept", "missing", "it_removal", "auditor")
MIN_REASON = 5


# --- Ortak sorgular -----------------------------------------------------------------------


def today() -> date:
    return utcnow().date()


def primary_owner_id(db: Session, asset_id: int) -> int | None:
    return db.scalar(
        select(AssetOwnership.user_id).where(
            AssetOwnership.asset_id == asset_id,
            AssetOwnership.kind == "primary",
            AssetOwnership.valid_until.is_(None),
        )
    )


def active_member(db: Session, org_id: int, user_id: int) -> RoleMembership | None:
    return db.scalar(
        select(RoleMembership).where(
            RoleMembership.org_id == org_id, RoleMembership.user_id == user_id, RoleMembership.active.is_(True)
        )
    )


def can_view(ctx: Ctx, h: Handover) -> bool:
    if h.org_id != ctx.org_id:
        return False
    return ctx.role in ("admin", "manager", "it", "auditor") or ctx.user.id in (h.from_user_id, h.to_user_id)


def get_visible(db: Session, ctx: Ctx, handover_id: int, *, lock: bool = False) -> Handover:
    stmt = select(Handover).where(Handover.id == handover_id, Handover.org_id == ctx.org_id)
    if lock:
        stmt = stmt.with_for_update(of=Handover)
    h = db.scalar(stmt)
    # Başka kurumun veya görme yetkisi olmayan paketin varlığı ifşa edilmez
    if not h or not can_view(ctx, h):
        raise ApiError(404, "not_found", "Devir paketi bulunamadı.")
    return h


def active_approvals(item: HandoverItem) -> dict[str, Approval]:
    return {
        a.kind: a for a in item.approvals if a.revision == item.revision and a.invalidated_at is None
    }


def is_overdue(h: Handover, ref: date | None = None) -> bool:
    return h.status == "open" and h.due_date < (ref or today())


def item_label(item: HandoverItem) -> str:
    if item.asset is not None:
        return f"{item.asset.code} · {item.asset.name}"
    return f"{item.project.code} · {item.project.name} (proje bilgisi)"


def required_checks(item: HandoverItem) -> set[str]:
    if item.project_id is not None:
        return {"delivery", "acceptance"}
    return {"delivery", "acceptance", "it_removal"} | ({"auditor"} if item.requires_auditor else set())


def project_snapshot(project: Project) -> dict:
    """Teslim anındaki proje bilgisi. Kapanıştan sonra rapor bu kayda dayanır."""
    return {
        "phase": project.phase,
        "lead": project.lead.display_name if project.lead else None,
        "entries": [
            {"kind": e.kind, "title": e.title, "body": e.body, "url": e.url,
             "due_date": e.due_date.isoformat() if e.due_date else None, "done": e.done}
            for e in project.entries
        ],
    }


# --- Oluşturma ----------------------------------------------------------------------------


@dataclass
class CreateInput:
    title: str
    description: str
    from_user_id: int
    to_user_id: int
    due_date: date
    asset_ids: list[int]
    project_ids: list[int]


def next_code(db: Session, org_id: int) -> str:
    year = today().year
    prefix = f"DVR-{year}-"
    last = db.scalar(
        select(func.max(Handover.code)).where(Handover.org_id == org_id, Handover.code.like(prefix + "%"))
    )
    seq = int(last.rsplit("-", 1)[1]) + 1 if last else 1
    return f"{prefix}{seq:03d}"


def eligible_assets(db: Session, org_id: int, from_user_id: int) -> list[tuple[Asset, str | None]]:
    """Devredenin birincil sorumlu olduğu varlıklar ve (varsa) engel nedeni."""
    assets = db.scalars(
        select(Asset)
        .join(AssetOwnership, AssetOwnership.asset_id == Asset.id)
        .where(
            Asset.org_id == org_id,
            AssetOwnership.user_id == from_user_id,
            AssetOwnership.kind == "primary",
            AssetOwnership.valid_until.is_(None),
        )
        .order_by(Asset.code)
    ).all()
    open_codes = dict(
        db.execute(
            select(HandoverItem.asset_id, Handover.code)
            .join(Handover)
            .where(Handover.org_id == org_id, HandoverItem.is_open.is_(True))
        ).all()
    )
    return [(a, (f"{open_codes[a.id]} paketinde açık devirde" if a.id in open_codes else None)) for a in assets]


def eligible_projects(db: Session, org_id: int, from_user_id: int) -> list[tuple[Project, str | None]]:
    """Devredenin sorumlusu olduğu veya varlığını yönettiği projeler ve (varsa) engel nedeni."""
    owned_projects = select(Asset.project_id).join(AssetOwnership, AssetOwnership.asset_id == Asset.id).where(
        Asset.org_id == org_id, AssetOwnership.user_id == from_user_id, AssetOwnership.kind == "primary",
        AssetOwnership.valid_until.is_(None))
    projects = db.scalars(
        select(Project).where(Project.org_id == org_id,
                              (Project.lead_user_id == from_user_id) | Project.id.in_(owned_projects))
        .order_by(Project.code)
    ).all()
    open_codes = dict(
        db.execute(
            select(HandoverItem.project_id, Handover.code)
            .join(Handover)
            .where(Handover.org_id == org_id, HandoverItem.is_open.is_(True), HandoverItem.project_id.is_not(None))
        ).all()
    )
    return [(p, (f"{open_codes[p.id]} paketinde açık devirde" if p.id in open_codes else None)) for p in projects]


def create(db: Session, ctx: Ctx, data: CreateInput) -> Handover:
    if not ctx.manages_inventory:
        raise ApiError(403, "forbidden", "Devir paketini kurum yöneticisi veya proje yöneticisi oluşturabilir.")
    if data.from_user_id == data.to_user_id:
        raise ApiError(422, "same_person", "Devreden ve devralan aynı kişi olamaz.")
    if data.due_date < today():
        raise ApiError(422, "due_in_past", "Son tarih bugünden önce olamaz.")
    if not data.asset_ids:
        raise ApiError(422, "no_assets", "En az bir varlık seçilmelidir.")
    if len(set(data.asset_ids)) != len(data.asset_ids) or len(set(data.project_ids)) != len(data.project_ids):
        raise ApiError(422, "duplicate_items", "Aynı varlık veya proje pakete iki kez eklenemez.")
    people: dict[int, User] = {}
    for uid, label in ((data.from_user_id, "Devreden"), (data.to_user_id, "Devralan")):
        if not active_member(db, ctx.org_id, uid):
            raise ApiError(422, "invalid_member", f"{label} bu kurumun aktif üyesi değil.")
        people[uid] = db.get(User, uid)

    rc = RiskContext(db, ctx.org_id, today())
    assets: list[Asset] = []
    for aid in data.asset_ids:
        # Varlık satırı kilitlenir: aynı anda iki pakete eklenmesi engellenir
        asset = db.scalar(select(Asset).where(Asset.id == aid, Asset.org_id == ctx.org_id).with_for_update(of=Asset))
        if not asset:
            raise ApiError(422, "invalid_asset", "Seçilen varlıklardan biri bu kuruma ait değil.")
        if primary_owner_id(db, asset.id) != data.from_user_id:
            raise ApiError(
                422,
                "owner_mismatch",
                f"{asset.code} · {asset.name} varlığının birincil sorumlusu devreden kişi değil.",
                asset_id=asset.id,
            )
        open_item = db.scalar(select(HandoverItem).where(HandoverItem.asset_id == asset.id, HandoverItem.is_open))
        if open_item:
            raise ApiError(
                409,
                "asset_in_open_handover",
                f"{asset.code} · {asset.name} başka bir açık devir paketinde ({open_item.handover.code}).",
                asset_id=asset.id,
            )
        assets.append(asset)

    projects: list[Project] = []
    for pid in data.project_ids:
        project = db.scalar(select(Project).where(Project.id == pid, Project.org_id == ctx.org_id)
                            .with_for_update(of=Project))
        if not project:
            raise ApiError(422, "invalid_project", "Seçilen projelerden biri bu kuruma ait değil.")
        open_item = db.scalar(select(HandoverItem).where(HandoverItem.project_id == project.id, HandoverItem.is_open))
        if open_item:
            raise ApiError(409, "project_in_open_handover",
                           f"{project.code} · {project.name} başka bir açık devir paketinde ({open_item.handover.code}).")
        projects.append(project)

    h = Handover(
        org_id=ctx.org_id,
        code=next_code(db, ctx.org_id),
        title=data.title.strip(),
        description=data.description.strip(),
        from_user_id=data.from_user_id,
        to_user_id=data.to_user_id,
        due_date=data.due_date,
        created_by_id=ctx.user.id,
    )
    db.add(h)
    db.flush()
    for asset in assets:
        r = rc.for_asset(asset)
        item = HandoverItem(org_id=ctx.org_id, handover_id=h.id, asset_id=asset.id)
        if r.level == "high":
            item.requires_auditor = True
            item.requires_auditor_reason = f"Paket oluşturulurken risk puanı {r.score} (Yüksek)"
            item.requires_auditor_since = utcnow()
        db.add(item)
    for project in projects:
        db.add(HandoverItem(org_id=ctx.org_id, handover_id=h.id, project_id=project.id))
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "asset_in_open_handover", "Seçilen kayıtlardan biri başka bir açık pakete eklendi.") from exc

    scope = f"{len(assets)} varlık" + (f", {len(projects)} proje bilgisi" if projects else "")

    audit.record(
        db,
        org_id=ctx.org_id,
        actor=ctx.user,
        action="handover.created",
        target_type="handover",
        target_id=h.id,
        target_label=f"{h.code} · {h.title}",
        detail=(
            f"{people[data.from_user_id].display_name} → {people[data.to_user_id].display_name}; "
            f"{scope}; son tarih {data.due_date.strftime('%d.%m.%Y')}"
        ),
        handover_id=h.id,
    )
    notify.push(
        db,
        org_id=ctx.org_id,
        user_ids={data.from_user_id, data.to_user_id},
        kind="assigned",
        title=f"{h.code} devir paketine atandınız",
        body=(
            f"“{h.title}”: {people[data.from_user_id].display_name} → {people[data.to_user_id].display_name}. "
            f"{scope}, son tarih {data.due_date.strftime('%d.%m.%Y')}."
        ),
        target_type="handover",
        target_id=h.id,
    )
    return h


# --- Madde işlemleri ----------------------------------------------------------------------


def _deny(ctx: Ctx, h: Handover, item: HandoverItem, action: str, message: str) -> ApiError:
    audit.record_separately(
        org_id=ctx.org_id,
        actor=ctx.user,
        action="item.action_denied",
        target_type="handover_item",
        target_id=item.id,
        target_label=f"{h.code} · {item_label(item)}",
        outcome="denied",
        detail=f"İstenen işlem: {action}. {message}",
        handover_id=h.id,
        asset_id=item.asset_id,
    )
    return ApiError(403, "forbidden", message)


def _require_reason(note: str, what: str) -> str:
    note = (note or "").strip()
    if len(note) < MIN_REASON:
        raise ApiError(422, "reason_required", f"{what} için en az {MIN_REASON} karakterlik açıklama zorunludur.")
    return note


def _invalidate(item: HandoverItem, kinds: tuple[str, ...], reason: str) -> list[str]:
    stamp = utcnow()
    cleared = []
    for a in item.approvals:
        if a.revision == item.revision and a.invalidated_at is None and a.kind in kinds:
            a.invalidated_at = stamp
            a.invalidated_reason = reason
            cleared.append(APPROVAL_LABELS[a.kind])
    return cleared


def _escalate_if_high(db: Session, ctx: Ctx, h: Handover, item: HandoverItem, cause: str) -> None:
    """Yüksek risk görüldüğünde denetçi onayı zorunluluğu kapanışa kadar korunur (İ-17)."""
    if item.requires_auditor or item.asset is None:
        return
    db.flush()
    r = RiskContext(db, ctx.org_id, today()).for_asset(item.asset)
    if r.level == "high":
        item.requires_auditor = True
        item.requires_auditor_reason = f"{cause}: risk puanı {r.score} (Yüksek)"
        item.requires_auditor_since = utcnow()
        audit.record(
            db,
            org_id=ctx.org_id,
            actor=ctx.user,
            action="item.auditor_required",
            target_type="handover_item",
            target_id=item.id,
            target_label=f"{h.code} · {item_label(item)}",
            detail=item.requires_auditor_reason,
            handover_id=h.id,
            asset_id=item.asset_id,
        )


def escalate_open_items_for_asset(db: Session, ctx: Ctx, asset: Asset, cause: str) -> None:
    item = db.scalar(select(HandoverItem).where(HandoverItem.asset_id == asset.id, HandoverItem.is_open))
    if item:
        _escalate_if_high(db, ctx, item.handover, item, cause)


def project_context_changed(db: Session, ctx: Ctx, project: Project, what: str) -> None:
    """Açık pakette teslim edilmiş proje bilgisi değişirse teslim ve kabul geçersiz olur; madde yeniden teslim bekler."""
    item = db.scalar(select(HandoverItem).where(HandoverItem.project_id == project.id, HandoverItem.is_open)
                     .with_for_update(of=HandoverItem))
    if not item or item.status not in ("delivered", "approved"):
        return
    h = item.handover
    reason = f"Proje bilgisi teslimden sonra değişti ({what})"
    cleared = _invalidate(item, ("delivery", "acceptance"), reason)
    item.revision += 1
    item.status = "pending"
    h.version += 1
    audit.record(db, org_id=ctx.org_id, actor=ctx.user, action="item.context_changed", target_type="handover_item",
                 target_id=item.id, target_label=f"{h.code} · {item_label(item)}",
                 detail=f"{reason}. Geçersiz kılınan: {', '.join(cleared)}. Revizyon {item.revision} teslim bekliyor.",
                 handover_id=h.id)
    notify.push(db, org_id=ctx.org_id, user_ids={h.from_user_id, h.to_user_id}, kind="pending_approval",
                title=f"{project.name} proje bilgisi yeniden teslim bekliyor",
                body=f"{h.code}: {reason}. Devredenin güncel bilgiyi yeniden teslim etmesi gerekiyor.",
                target_type="handover", target_id=h.id, exclude=ctx.user.id)


def _add(db: Session, ctx: Ctx, item: HandoverItem, kind: str, note: str = "") -> Approval:
    ap = Approval(org_id=ctx.org_id, item_id=item.id, revision=item.revision, kind=kind, actor_id=ctx.user.id, note=note)
    if kind == "delivery" and item.project is not None:
        ap.snapshot = project_snapshot(item.project)
    db.add(ap)
    item.approvals.append(ap)
    return ap


def _maybe_approve(db: Session, ctx: Ctx, h: Handover, item: HandoverItem) -> None:
    act = active_approvals(item)
    if item.status == "delivered" and required_checks(item) <= act.keys():
        item.status = "approved"
        audit.record(
            db,
            org_id=ctx.org_id,
            actor=ctx.user,
            action="item.approved",
            target_type="handover_item",
            target_id=item.id,
            target_label=f"{h.code} · {item_label(item)}",
            detail=f"Revizyon {item.revision}: tüm zorunlu kontroller tamamlandı.",
            handover_id=h.id,
            asset_id=item.asset_id,
        )
        notify.push(
            db,
            org_id=ctx.org_id,
            user_ids=notify.role_user_ids(db, ctx.org_id, "admin") | {h.from_user_id, h.to_user_id},
            kind="approved",
            title=f"{item_label(item)} onaylandı",
            body=f"{h.code} paketinde tüm zorunlu kontroller tamamlandı.",
            target_type="handover",
            target_id=h.id,
            exclude=ctx.user.id,
        )


def perform(db: Session, ctx: Ctx, handover_id: int, item_id: int, action: str, note: str) -> Handover:
    if action not in ACTIONS:
        raise ApiError(422, "invalid_action", "Geçersiz işlem.")
    h = get_visible(db, ctx, handover_id, lock=True)
    item = db.scalar(
        select(HandoverItem).where(HandoverItem.id == item_id, HandoverItem.handover_id == h.id).with_for_update(of=HandoverItem)
    )
    if not item:
        raise ApiError(404, "not_found", "Devir maddesi bulunamadı.")
    if h.status != "open":
        raise ApiError(409, "handover_closed", "Kapalı paket üzerinde değişiklik yapılamaz.")

    act = active_approvals(item)
    label = f"{h.code} · {item_label(item)}"
    name = item_label(item)
    common = dict(org_id=ctx.org_id, actor=ctx.user, target_type="handover_item", target_id=item.id,
                  target_label=label, handover_id=h.id, asset_id=item.asset_id)
    admins = notify.role_user_ids(db, ctx.org_id, "admin")

    if action == "deliver":
        if ctx.user.id != h.from_user_id:
            raise _deny(ctx, h, item, action, "Teslim beyanını yalnızca devreden sorumlu verebilir.")
        if item.status == "pending":
            _add(db, ctx, item, "delivery", (note or "").strip())
            item.status = "delivered"
            audit.record(db, action="item.delivered", detail=(note or "").strip(), **common)
        elif item.status == "missing":
            reason = _require_reason(note, "Düzeltme beyanı")
            _invalidate(item, ("delivery", "acceptance", "objection", "it_removal", "auditor"),
                        f"Revizyon {item.revision + 1} ile yeniden teslim edildi")
            item.revision += 1
            _add(db, ctx, item, "delivery", reason)
            item.status = "delivered"
            audit.record(db, action="item.redelivered",
                         detail=f"Revizyon {item.revision}. Düzeltme: {reason}", **common)
        else:
            raise ApiError(409, "invalid_transition",
                           f"Madde “{STATE_LABELS[item.status]}” durumundayken teslim beyanı verilemez.")
        notify.push(db, org_id=ctx.org_id, user_ids={h.to_user_id}, kind="pending_approval",
                    title=f"{name} için doğrulamanız bekleniyor",
                    body=f"{h.code}: {h.from_user.display_name} teslim beyanı verdi (revizyon {item.revision}).",
                    target_type="handover", target_id=h.id, exclude=ctx.user.id)

    elif action == "accept":
        if ctx.user.id != h.to_user_id:
            raise _deny(ctx, h, item, action, "Teslimi yalnızca devralan sorumlu doğrulayabilir.")
        if item.status != "delivered":
            raise ApiError(409, "invalid_transition", "Doğrulama için madde “Teslim Edildi” durumunda olmalıdır.")
        if "acceptance" in act:
            raise ApiError(409, "already_done", "Bu revizyon zaten doğrulandı.")
        _add(db, ctx, item, "acceptance", (note or "").strip())
        audit.record(db, action="item.accepted", detail=(note or "").strip(), **common)
        if item.asset is not None:
            notify.push(db, org_id=ctx.org_id, user_ids=notify.role_user_ids(db, ctx.org_id, "it"),
                        kind="pending_approval", title=f"{name} için BT onayınız bekleniyor",
                        body=f"{h.code}: devralan teslimi doğruladı. Eski erişimin kaldırıldığını kontrol edip beyan edin.",
                        target_type="handover", target_id=h.id, exclude=ctx.user.id)

    elif action == "missing":
        if ctx.user.id != h.to_user_id:
            raise _deny(ctx, h, item, action, "Eksik bildirimini yalnızca devralan sorumlu yapabilir.")
        if item.status not in ("delivered", "approved"):
            raise ApiError(409, "invalid_transition",
                           "Eksik yalnızca teslim edilmiş veya onaylanmış maddede bildirilebilir.")
        reason = _require_reason(note, "Eksik bildirimi")
        previous = STATE_LABELS[item.status]
        cleared = _invalidate(item, ("acceptance", "it_removal", "auditor"), "Eksik bildirimi ile geçersiz kılındı")
        _add(db, ctx, item, "objection", reason)
        item.status = "missing"
        detail = f"{previous} → Eksik. Gerekçe: {reason}"
        if cleared:
            detail += f" Geçersiz kılınan: {', '.join(cleared)}."
        audit.record(db, action="item.missing", detail=detail, **common)
        _escalate_if_high(db, ctx, h, item, "Eksik bildirimi sonrası")
        notify.push(db, org_id=ctx.org_id, user_ids=admins | {h.from_user_id}, kind="missing",
                    title=f"{name} için eksik bildirildi",
                    body=f"{h.code}: {ctx.user.display_name} — “{reason}”",
                    target_type="handover", target_id=h.id, exclude=ctx.user.id)

    elif action in ("it_removal", "auditor") and item.asset is None:
        raise ApiError(409, "not_required", "Proje bilgisi maddesi için BT veya denetçi onayı gerekmez.")

    elif action == "it_removal":
        if ctx.role != "it":
            raise _deny(ctx, h, item, action, "Manuel erişim kaldırma onayını yalnızca BT sorumlusu verebilir.")
        if ctx.user.id == h.from_user_id:
            raise _deny(ctx, h, item, action, "Devreden kişi kendi erişiminin kaldırılmasını onaylayamaz.")
        if item.status != "delivered":
            raise ApiError(409, "invalid_transition", "BT onayı için madde “Teslim Edildi” durumunda olmalıdır.")
        if "acceptance" not in act:
            raise ApiError(409, "acceptance_required", "BT onayı için önce devralanın teslimi doğrulaması gerekir.")
        if "it_removal" in act:
            raise ApiError(409, "already_done", "Bu revizyon için BT onayı zaten verildi.")
        _add(db, ctx, item, "it_removal", (note or "").strip())
        audit.record(db, action="item.it_removal",
                     detail="İnsan beyanı: eski sorumlunun erişiminin kaldırıldığı manuel olarak kontrol edildi. "
                            + (note or "").strip(), **common)
        if item.requires_auditor:
            notify.push(db, org_id=ctx.org_id, user_ids=notify.role_user_ids(db, ctx.org_id, "auditor"),
                        kind="pending_approval", title=f"{name} için denetçi onayınız bekleniyor",
                        body=f"{h.code}: yüksek riskli madde. Devralan doğrulaması ve BT onayı tamamlandı.",
                        target_type="handover", target_id=h.id, exclude=ctx.user.id)

    elif action == "auditor":
        if ctx.role != "auditor":
            raise _deny(ctx, h, item, action, "Ek onayı yalnızca danışman/denetçi verebilir.")
        if not item.requires_auditor:
            raise ApiError(409, "not_required", "Bu madde için denetçi onayı gerekmiyor.")
        if item.status != "delivered":
            raise ApiError(409, "invalid_transition", "Denetçi onayı için madde “Teslim Edildi” durumunda olmalıdır.")
        if not {"acceptance", "it_removal"} <= act.keys():
            raise ApiError(409, "checks_required", "Denetçi onayı için önce devralan doğrulaması ve BT onayı gerekir.")
        if "auditor" in act:
            raise ApiError(409, "already_done", "Bu revizyon için denetçi onayı zaten verildi.")
        _add(db, ctx, item, "auditor", (note or "").strip())
        audit.record(db, action="item.auditor", detail=(note or "").strip(), **common)

    _maybe_approve(db, ctx, h, item)
    h.version += 1
    return h


# --- Kapanış ------------------------------------------------------------------------------


def blockers(db: Session, h: Handover) -> list[dict]:
    """Kapanışı engelleyen her koşulu madde ve kontrol düzeyinde döndürür (İ-14)."""
    out: list[dict] = []
    if h.status != "open":
        out.append({"item_id": None, "asset": None, "code": "closed", "message": "Paket zaten kapalı."})
        return out
    if not h.items:
        out.append({"item_id": None, "asset": None, "code": "no_items", "message": "Pakette madde yok."})
    if not active_member(db, h.org_id, h.to_user_id):
        out.append({"item_id": None, "asset": None, "code": "receiver_inactive",
                    "message": "Devralan kişinin kurum üyeliği aktif değil."})
    for item in h.items:
        act = active_approvals(item)
        base = {"item_id": item.id, "asset": item_label(item)}
        if item.status == "missing":
            objection = act.get("objection")
            out.append({**base, "code": "objection_open",
                        "message": "Eksik bildirimi çözülmedi" + (f": “{objection.note}”" if objection else ".")})
            continue
        if "delivery" not in act:
            out.append({**base, "code": "delivery_missing", "message": "Devredenin teslim beyanı bekleniyor."})
            continue
        if "acceptance" not in act:
            out.append({**base, "code": "acceptance_missing", "message": "Devralanın teslim doğrulaması bekleniyor."})
        if item.asset is None:
            continue
        if "it_removal" not in act:
            out.append({**base, "code": "it_missing", "message": "BT sorumlusunun manuel erişim kaldırma onayı bekleniyor."})
        if item.requires_auditor and "auditor" not in act:
            out.append({**base, "code": "auditor_missing",
                        "message": f"Denetçi onayı zorunlu ({item.requires_auditor_reason})."})
        if primary_owner_id(db, item.asset_id) != h.from_user_id:
            out.append({**base, "code": "owner_changed",
                        "message": "Varlığın birincil sorumlusu paket açıldıktan sonra değişmiş."})
    return out


def close(db: Session, ctx: Ctx, handover_id: int) -> Handover:
    h = get_visible(db, ctx, handover_id, lock=True)
    if not ctx.is_admin:
        raise ApiError(403, "forbidden", "Paketi yalnızca organizasyon yöneticisi kapatabilir.")
    if h.status != "open":
        raise ApiError(409, "handover_closed", "Paket zaten kapalı.", blockers=blockers(db, h))
    # Koşullar paket satırı kilitliyken yeniden okunur; istemciden gelen hiçbir durum kullanılmaz
    found = blockers(db, h)
    if found:
        db.rollback()
        audit.record_separately(
            org_id=ctx.org_id, actor=ctx.user, action="handover.close_blocked", target_type="handover",
            target_id=h.id, target_label=f"{h.code} · {h.title}", outcome="blocked",
            detail="; ".join(f"{b['asset'] or 'Paket'}: {b['message']}" for b in found), handover_id=h.id,
        )
        raise ApiError(409, "close_blocked", "Paket kapatılamaz: zorunlu kontroller tamamlanmadı.", blockers=found)

    stamp = utcnow()
    transferred_projects = 0
    for item in h.items:
        item.is_open = False
        if item.project is not None:
            project = db.scalar(select(Project).where(Project.id == item.project_id).with_for_update(of=Project))
            # Sorumluluk yalnız proje sorumlusu gerçekten devreden ise devralana geçer
            if project.lead_user_id == h.from_user_id:
                project.lead_user_id = h.to_user_id
                transferred_projects += 1
                audit.record(db, org_id=ctx.org_id, actor=ctx.user, action="project.lead_changed",
                             target_type="project", target_id=project.id, target_label=f"{project.code} · {project.name}",
                             detail=f"{h.from_user.display_name} → {h.to_user.display_name} ({h.code})", handover_id=h.id)
            continue
        current = db.scalars(
            select(AssetOwnership)
            .where(AssetOwnership.asset_id == item.asset_id, AssetOwnership.valid_until.is_(None),
                   AssetOwnership.user_id.in_([h.from_user_id, h.to_user_id]))
            .with_for_update(of=AssetOwnership)
        ).all()
        for own in current:
            own.valid_until = stamp
            own.ended_reason = (f"{h.code} ile devredildi" if own.user_id == h.from_user_id
                                else f"{h.code} ile birincil sorumluluğa geçti")
        db.flush()
        db.add(AssetOwnership(org_id=h.org_id, asset_id=item.asset_id, user_id=h.to_user_id, kind="primary",
                              valid_from=stamp, source_handover_id=h.id))
        item.asset.last_verified_at = stamp.date()
        audit.record(db, org_id=ctx.org_id, actor=ctx.user, action="asset.owner_changed", target_type="asset",
                     target_id=item.asset_id, target_label=f"{item.asset.code} · {item.asset.name}",
                     detail=f"{h.from_user.display_name} → {h.to_user.display_name} ({h.code})",
                     handover_id=h.id, asset_id=item.asset_id)
    h.status = "closed"
    h.closed_at = stamp
    h.closed_by_id = ctx.user.id
    h.version += 1
    asset_count = sum(1 for i in h.items if i.asset_id is not None)
    summary = f"{asset_count} varlığın birincil sorumluluğu {h.to_user.display_name} kişisine aktarıldı."
    if transferred_projects:
        summary += f" {transferred_projects} projenin sorumlusu değişti."
    audit.record(db, org_id=ctx.org_id, actor=ctx.user, action="handover.closed", target_type="handover",
                 target_id=h.id, target_label=f"{h.code} · {h.title}", detail=summary, handover_id=h.id)
    notify.push(db, org_id=ctx.org_id, user_ids={h.from_user_id, h.to_user_id} | notify.role_user_ids(db, ctx.org_id, "auditor"),
                kind="closed", title=f"{h.code} kapatıldı",
                body=f"“{h.title}”: {summary}",
                target_type="handover", target_id=h.id, exclude=ctx.user.id)
    return h
