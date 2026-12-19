"""Kimlik doğrulama, oturum ve CSRF yardımcıları (İ-01, K-05)."""
from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, Request
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .config import CSRF_HEADER, SESSION_COOKIE, settings
from .db import get_db
from .errors import ApiError
from .models import (
    Asset,
    AssetOwnership,
    Handover,
    HandoverItem,
    Organization,
    Project,
    RoleMembership,
    User,
    UserSession,
)

_hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
# Kullanıcı bulunamadığında da aynı süreyi harcamak için sabit sahte özet
_DUMMY_HASH = _hasher.hash("devirizi-timing-guard")

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def hash_password(raw: str) -> str:
    return _hasher.hash(raw)


def verify_password(raw: str, hashed: str | None) -> bool:
    try:
        return _hasher.verify(hashed or _DUMMY_HASH, raw) and hashed is not None
    except (VerificationError, InvalidHashError):
        return False


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


@dataclass
class Ctx:
    user: User
    membership: RoleMembership
    org: Organization
    session: UserSession

    @property
    def role(self) -> str:
        return self.membership.role

    @property
    def org_id(self) -> int:
        return self.org.id

    @property
    def is_admin(self) -> bool:
        return self.membership.role == "admin"

    @property
    def manages_inventory(self) -> bool:
        """Kurum yöneticisi ve proje yöneticisi proje, varlık ve devir paketi oluşturabilir."""
        return self.membership.role in ("admin", "manager")


def create_session(db: Session, user: User, org_id: int, user_agent: str = "") -> tuple[str, str, UserSession]:
    token, csrf = new_token(), new_token()
    sess = UserSession(
        token_hash=digest(token),
        csrf_hash=digest(csrf),
        user_id=user.id,
        org_id=org_id,
        expires_at=utcnow() + timedelta(hours=settings.session_hours),
        user_agent=user_agent[:200],
    )
    db.add(sess)
    return token, csrf, sess


def _check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin not in settings.allowed_origins:
        host = request.headers.get("host", "")
        # Aynı köken (proxy arkasında) kabul edilir
        if not origin.split("://", 1)[-1] == host:
            raise ApiError(403, "origin_rejected", "İstek kaynağı doğrulanamadı.")


def current_ctx(request: Request, db: Session = Depends(get_db)) -> Ctx:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise ApiError(401, "unauthenticated", "Oturum açmanız gerekiyor.")
    sess = db.scalar(select(UserSession).where(UserSession.token_hash == digest(token)))
    if not sess or sess.revoked_at is not None or sess.expires_at <= utcnow():
        raise ApiError(401, "session_invalid", "Oturumunuz sona erdi. Lütfen yeniden giriş yapın.")
    user = db.get(User, sess.user_id)
    if not user or not user.active:
        raise ApiError(401, "session_invalid", "Oturumunuz sona erdi. Lütfen yeniden giriş yapın.")
    membership = db.scalar(
        select(RoleMembership).where(RoleMembership.user_id == user.id, RoleMembership.org_id == sess.org_id)
    )
    if not membership or not membership.active:
        raise ApiError(403, "membership_inactive", "Bu kurumdaki üyeliğiniz aktif değil. Kurum adına işlem yapamazsınız.")
    if request.method in UNSAFE_METHODS:
        _check_origin(request)
        sent = request.headers.get(CSRF_HEADER, "")
        if not sent or not hmac.compare_digest(digest(sent), sess.csrf_hash):
            raise ApiError(403, "csrf_failed", "Güvenlik doğrulaması başarısız. Sayfayı yenileyip tekrar deneyin.")
    return Ctx(user=user, membership=membership, org=membership.organization, session=sess)


def require_roles(ctx: Ctx, *roles: str, message: str | None = None) -> None:
    if ctx.role not in roles:
        raise ApiError(403, "forbidden", message or "Bu işlem için yetkiniz yok.")


def visible_asset_ids(db: Session, ctx: Ctx) -> set[int] | None:
    """Ekip üyesi yalnız sorumlusu olduğu veya devrine taraf olduğu varlıkları görür.

    Diğer roller kurumdaki bütün varlıkları görür; bu durumda None döner.
    """
    if ctx.role != "member":
        return None
    owned = db.scalars(select(AssetOwnership.asset_id).where(
        AssetOwnership.org_id == ctx.org_id, AssetOwnership.user_id == ctx.user.id,
        AssetOwnership.valid_until.is_(None)))
    in_handover = db.scalars(select(HandoverItem.asset_id).join(Handover).where(
        Handover.org_id == ctx.org_id, HandoverItem.asset_id.is_not(None),
        or_(Handover.from_user_id == ctx.user.id, Handover.to_user_id == ctx.user.id)))
    return set(owned) | set(in_handover)


def visible_project_ids(db: Session, ctx: Ctx) -> set[int] | None:
    """Ekip üyesi sorumlusu olduğu, varlığını gördüğü veya devrine taraf olduğu projeleri görür."""
    asset_ids = visible_asset_ids(db, ctx)
    if asset_ids is None:
        return None
    led = db.scalars(select(Project.id).where(Project.org_id == ctx.org_id, Project.lead_user_id == ctx.user.id))
    via_assets = db.scalars(select(Asset.project_id).where(Asset.id.in_(asset_ids or {0})))
    in_handover = db.scalars(select(HandoverItem.project_id).join(Handover).where(
        Handover.org_id == ctx.org_id, HandoverItem.project_id.is_not(None),
        or_(Handover.from_user_id == ctx.user.id, Handover.to_user_id == ctx.user.id)))
    return set(led) | set(via_assets) | set(in_handover)
