from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import CSRF_COOKIE, SESSION_COOKIE, settings
from ..db import get_db
from ..errors import ApiError
from ..models import Notification, Organization, RoleMembership, User, UserSession
from ..security import Ctx, create_session, current_ctx, hash_password, utcnow, verify_password
from ..services import audit
from ..views import ROLE_LABELS, iso, user_ref

router = APIRouter(prefix="/auth", tags=["Kimlik"])


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=180)
    password: str = Field(min_length=1, max_length=200)


def _set_cookies(resp: Response, token: str, csrf: str) -> None:
    max_age = settings.session_hours * 3600
    resp.set_cookie(SESSION_COOKIE, token, max_age=max_age, httponly=True, samesite="lax",
                    secure=settings.cookie_secure, path="/")
    resp.set_cookie(CSRF_COOKIE, csrf, max_age=max_age, httponly=False, samesite="strict",
                    secure=settings.cookie_secure, path="/")


def _clear_cookies(resp: Response) -> None:
    resp.delete_cookie(SESSION_COOKIE, path="/")
    resp.delete_cookie(CSRF_COOKIE, path="/")


def me_payload(db: Session, ctx: Ctx) -> dict:
    memberships = db.scalars(
        select(RoleMembership).where(RoleMembership.user_id == ctx.user.id, RoleMembership.active.is_(True))
        .order_by(RoleMembership.org_id)
    ).all()
    unread = db.scalar(
        select(func.count()).select_from(Notification).where(
            Notification.user_id == ctx.user.id, Notification.org_id == ctx.org_id, Notification.read_at.is_(None)
        )
    )
    return {
        "user": user_ref(ctx.user),
        "org": {"id": ctx.org.id, "name": ctx.org.name, "slug": ctx.org.slug, "description": ctx.org.description},
        "role": ctx.role,
        "role_label": ROLE_LABELS[ctx.role],
        "title": ctx.membership.title,
        "organizations": [
            {"id": m.org_id, "name": m.organization.name, "role": m.role, "role_label": ROLE_LABELS[m.role]}
            for m in memberships
        ],
        "unread_notifications": unread or 0,
        "session_expires_at": iso(ctx.session.expires_at),
        "permissions": {
            "manage_members": ctx.is_admin,
            "manage_projects": ctx.is_admin,
            "manage_assets": ctx.is_admin,
            "create_handover": ctx.is_admin,
            "close_handover": ctx.is_admin,
            "view_audit": ctx.role in ("admin", "auditor"),
            "edit_org": ctx.is_admin,
        },
    }


@router.post("/login")
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    email = data.email.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    now = utcnow()
    if user and user.locked_until and user.locked_until > now:
        raise ApiError(429, "locked", "Çok sayıda başarısız deneme. Birkaç dakika sonra tekrar deneyin.")
    ok = verify_password(data.password, user.password_hash if user else None)
    if not user or not ok or not user.active:
        if user:
            user.failed_logins += 1
            if user.failed_logins >= settings.login_max_attempts:
                user.locked_until = now + timedelta(minutes=5)
                user.failed_logins = 0
            first = db.scalar(select(RoleMembership.org_id).where(RoleMembership.user_id == user.id).limit(1))
            if first:
                audit.record(db, org_id=first, actor=user, action="auth.login_failed", target_type="user",
                             target_id=user.id, target_label=user.display_name, outcome="denied")
            db.commit()
        raise ApiError(401, "invalid_credentials", "E-posta veya parola hatalı.")
    membership = db.scalar(
        select(RoleMembership).where(RoleMembership.user_id == user.id, RoleMembership.active.is_(True))
        .order_by(RoleMembership.org_id).limit(1)
    )
    if not membership:
        raise ApiError(403, "no_active_membership", "Hesabınızın aktif bir kurum üyeliği yok.")
    user.failed_logins = 0
    user.locked_until = None
    token, csrf, sess = create_session(db, user, membership.org_id, request.headers.get("user-agent", ""))
    audit.record(db, org_id=membership.org_id, actor=user, action="auth.login", target_type="user",
                 target_id=user.id, target_label=user.display_name)
    db.commit()
    _set_cookies(response, token, csrf)
    ctx = Ctx(user=user, membership=membership, org=membership.organization, session=sess)
    return me_payload(db, ctx)


# --- Demo girişi (yalnız APP_ENV=development/test) -----------------------------------------
# Giriş ekranında sentetik seed hesaplarıyla tek tıkla oturum açmayı sağlar. Canlı ortamda iki uç
# da 404 döner; yalnız ".example" alan adlı (seed.py) hesaplar kabul edilir, parola istemciye gitmez.
DEMO_SUFFIX = ".example"


def _demo_guard() -> None:
    if not settings.is_dev:
        raise ApiError(404, "not_found", "Bulunamadı.")


@router.get("/demo-accounts")
def demo_accounts(db: Session = Depends(get_db)):
    _demo_guard()
    rows = db.execute(
        select(User, RoleMembership, Organization)
        .join(RoleMembership, RoleMembership.user_id == User.id)
        .join(Organization, Organization.id == RoleMembership.org_id)
        .where(User.active.is_(True), RoleMembership.active.is_(True), User.email.like(f"%{DEMO_SUFFIX}"))
        .order_by(Organization.id, RoleMembership.id)
    ).all()
    seen: set[int] = set()
    out = []
    for user, m, org in rows:
        if user.id in seen:  # kullanıcının oturum açacağı ilk kurum
            continue
        seen.add(user.id)
        out.append({"email": user.email, "name": user.display_name, "org": org.name,
                    "role": m.role, "role_label": ROLE_LABELS[m.role], "title": m.title})
    return out


class DemoLoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=180)


@router.post("/demo-login")
def demo_login(data: DemoLoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    _demo_guard()
    email = data.email.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if not email.endswith(DEMO_SUFFIX) or not user or not user.active:
        raise ApiError(404, "not_found", "Demo hesabı bulunamadı.")
    membership = db.scalar(
        select(RoleMembership).where(RoleMembership.user_id == user.id, RoleMembership.active.is_(True))
        .order_by(RoleMembership.org_id).limit(1)
    )
    if not membership:
        raise ApiError(403, "no_active_membership", "Hesabın aktif bir kurum üyeliği yok.")
    token, csrf, sess = create_session(db, user, membership.org_id, request.headers.get("user-agent", ""))
    audit.record(db, org_id=membership.org_id, actor=user, action="auth.login", target_type="user",
                 target_id=user.id, target_label=user.display_name, detail="Demo hesabıyla giriş")
    db.commit()
    _set_cookies(response, token, csrf)
    return me_payload(db, Ctx(user=user, membership=membership, org=membership.organization, session=sess))


@router.post("/logout")
def logout(response: Response, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    ctx.session.revoked_at = utcnow()
    audit.record(db, org_id=ctx.org_id, actor=ctx.user, action="auth.logout", target_type="user",
                 target_id=ctx.user.id, target_label=ctx.user.display_name)
    db.commit()
    _clear_cookies(response)
    return {"ok": True}


class SwitchIn(BaseModel):
    org_id: int


@router.post("/switch-org")
def switch_org(data: SwitchIn, request: Request, response: Response,
               ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    m = db.scalar(select(RoleMembership).where(
        RoleMembership.user_id == ctx.user.id, RoleMembership.org_id == data.org_id, RoleMembership.active.is_(True)))
    if not m:
        raise ApiError(404, "not_found", "Kurum bulunamadı.")
    ctx.session.revoked_at = utcnow()
    token, csrf, sess = create_session(db, ctx.user, m.org_id, request.headers.get("user-agent", ""))
    audit.record(db, org_id=m.org_id, actor=ctx.user, action="auth.switch_org", target_type="organization",
                 target_id=m.org_id, target_label=m.organization.name)
    db.commit()
    _set_cookies(response, token, csrf)
    return me_payload(db, Ctx(user=ctx.user, membership=m, org=m.organization, session=sess))


@router.get("/me")
def me(ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    return me_payload(db, ctx)


class PasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=10, max_length=200)


@router.post("/change-password")
def change_password(data: PasswordIn, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    if not verify_password(data.current_password, ctx.user.password_hash):
        raise ApiError(422, "wrong_password", "Mevcut parola hatalı.")
    ctx.user.password_hash = hash_password(data.new_password)
    # Diğer tüm oturumlar iptal edilir
    for s in db.scalars(select(UserSession).where(
            UserSession.user_id == ctx.user.id, UserSession.revoked_at.is_(None), UserSession.id != ctx.session.id)):
        s.revoked_at = utcnow()
    db.commit()
    return {"ok": True}


@router.get("/sessions")
def sessions(ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    rows = db.scalars(select(UserSession).where(
        UserSession.user_id == ctx.user.id, UserSession.revoked_at.is_(None), UserSession.expires_at > utcnow()
    ).order_by(UserSession.created_at.desc())).all()
    return [{"id": s.id, "created_at": iso(s.created_at), "expires_at": iso(s.expires_at),
             "user_agent": s.user_agent, "current": s.id == ctx.session.id,
             "org": db.get(Organization, s.org_id).name} for s in rows]


@router.delete("/sessions/{session_id}")
def revoke_session(session_id: int, ctx: Ctx = Depends(current_ctx), db: Session = Depends(get_db)):
    s = db.get(UserSession, session_id)
    if not s or s.user_id != ctx.user.id:
        raise ApiError(404, "not_found", "Oturum bulunamadı.")
    s.revoked_at = utcnow()
    db.commit()
    return {"ok": True}
