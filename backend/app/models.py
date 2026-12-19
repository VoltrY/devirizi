"""Devirİzi veri modeli (IEEE 830 V-01…V-06).

Veri modelinde üçüncü taraf platform parolası, erişim anahtarı veya token alanı bulunmaz (V-05).
Yalnızca uygulama oturumu için parola özeti ve oturum özeti tutulur.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _now_col(**kw):
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, **kw)


class Organization(Base):
    __tablename__ = "organizations"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = _now_col()


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _now_col()


class RoleMembership(Base):
    __tablename__ = "role_memberships"
    __table_args__ = (
        UniqueConstraint("org_id", "user_id", name="uq_membership_org_user"),
        CheckConstraint("role in ('admin','manager','it','auditor','member')", name="ck_membership_role"),
        Index("ix_membership_user", "user_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    joined_at: Mapped[datetime] = _now_col()
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(lazy="joined")
    organization: Mapped[Organization] = relationship(lazy="joined")


class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("org_id", "code", name="uq_project_code"),
        UniqueConstraint("org_id", "name", name="uq_project_name"),
        CheckConstraint("status in ('active','archived')", name="ck_project_status"),
        CheckConstraint(
            "phase in ('planning','development','testing','live','closing')", name="ck_project_phase"
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    lead_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    phase: Mapped[str] = mapped_column(String(20), default="development", nullable=False)
    created_at: Mapped[datetime] = _now_col()
    updated_at: Mapped[datetime] = _now_col(onupdate=func.now())

    lead: Mapped[User | None] = relationship(lazy="joined")
    entries: Mapped[list["ProjectEntry"]] = relationship(order_by="ProjectEntry.id", lazy="selectin")


class ProjectEntry(Base):
    """Projenin devredilecek bilgisi: açık iş, karar notu, kritik tarih veya doküman bağlantısı."""

    __tablename__ = "project_entries"
    __table_args__ = (
        CheckConstraint("kind in ('task','decision','deadline','link')", name="ck_entry_kind"),
        CheckConstraint("kind <> 'link' OR url <> ''", name="ck_entry_link_url"),
        CheckConstraint("kind <> 'deadline' OR due_date IS NOT NULL", name="ck_entry_deadline_date"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(12), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    url: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date)
    done: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = _now_col()
    updated_at: Mapped[datetime] = _now_col(onupdate=func.now())


class AccountEmail(Base):
    __tablename__ = "account_emails"
    __table_args__ = (UniqueConstraint("org_id", "address", name="uq_account_email"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    address: Mapped[str] = mapped_column(String(180), nullable=False)
    label: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    created_at: Mapped[datetime] = _now_col()


class Asset(Base):
    __tablename__ = "assets"
    __table_args__ = (
        UniqueConstraint("org_id", "code", name="uq_asset_code"),
        CheckConstraint(
            "kind in ('email','social','code','storage','domain','document','service')", name="ck_asset_kind"
        ),
        Index("ix_asset_org_project", "org_id", "project_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    platform: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    identifier: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), nullable=False)
    account_email_id: Mapped[int | None] = mapped_column(ForeignKey("account_emails.id"))
    privileged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_verified_at: Mapped[date | None] = mapped_column(Date)
    renewal_date: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = _now_col()
    updated_at: Mapped[datetime] = _now_col(onupdate=func.now())

    project: Mapped[Project] = relationship(lazy="joined")
    account_email: Mapped[AccountEmail | None] = relationship(lazy="joined")


class AssetOwnership(Base):
    __tablename__ = "asset_ownerships"
    __table_args__ = (
        CheckConstraint("kind in ('primary','secondary')", name="ck_ownership_kind"),
        # Aynı anda tek birincil sorumlu
        Index(
            "uq_ownership_active_primary",
            "asset_id",
            unique=True,
            postgresql_where=text("kind = 'primary' AND valid_until IS NULL"),
        ),
        # Aynı kişi aynı varlıkta aynı anda tek aktif sahiplik
        Index(
            "uq_ownership_active_user",
            "asset_id",
            "user_id",
            unique=True,
            postgresql_where=text("valid_until IS NULL"),
        ),
        Index("ix_ownership_user", "user_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    kind: Mapped[str] = mapped_column(String(12), nullable=False)
    valid_from: Mapped[datetime] = _now_col()
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_handover_id: Mapped[int | None] = mapped_column(ForeignKey("handovers.id"))
    ended_reason: Mapped[str] = mapped_column(String(200), default="", nullable=False)

    user: Mapped[User] = relationship(lazy="joined")


class Handover(Base):
    __tablename__ = "handovers"
    __table_args__ = (
        UniqueConstraint("org_id", "code", name="uq_handover_code"),
        CheckConstraint("status in ('open','closed')", name="ck_handover_status"),
        CheckConstraint("from_user_id <> to_user_id", name="ck_handover_distinct_people"),
        Index("ix_handover_org_status", "org_id", "status"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    code: Mapped[str] = mapped_column(String(24), nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    from_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    to_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(10), default="open", nullable=False)
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = _now_col()
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    from_user: Mapped[User] = relationship(foreign_keys=[from_user_id], lazy="joined")
    to_user: Mapped[User] = relationship(foreign_keys=[to_user_id], lazy="joined")
    created_by: Mapped[User] = relationship(foreign_keys=[created_by_id], lazy="joined")
    closed_by: Mapped[User | None] = relationship(foreign_keys=[closed_by_id], lazy="joined")
    items: Mapped[list["HandoverItem"]] = relationship(
        back_populates="handover", order_by="HandoverItem.id", lazy="selectin"
    )


class HandoverItem(Base):
    __tablename__ = "handover_items"
    __table_args__ = (
        UniqueConstraint("handover_id", "asset_id", name="uq_item_handover_asset"),
        UniqueConstraint("handover_id", "project_id", name="uq_item_handover_project"),
        CheckConstraint(
            "status in ('pending','delivered','missing','approved')", name="ck_item_status"
        ),
        # Madde ya bir varlığı ya da bir projenin bilgisini devreder
        CheckConstraint("(asset_id IS NULL) <> (project_id IS NULL)", name="ck_item_asset_or_project"),
        # Aynı varlık veya proje iki açık pakette bulunamaz (İ-09)
        Index("uq_item_asset_open", "asset_id", unique=True, postgresql_where=text("is_open")),
        Index("uq_item_project_open", "project_id", unique=True, postgresql_where=text("is_open")),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    handover_id: Mapped[int] = mapped_column(ForeignKey("handovers.id", ondelete="CASCADE"), nullable=False, index=True)
    asset_id: Mapped[int | None] = mapped_column(ForeignKey("assets.id"))
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id"))
    status: Mapped[str] = mapped_column(String(12), default="pending", nullable=False)
    revision: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_open: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    requires_auditor: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_auditor_reason: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    requires_auditor_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = _now_col(onupdate=func.now())

    handover: Mapped[Handover] = relationship(back_populates="items")
    asset: Mapped[Asset | None] = relationship(lazy="joined")
    project: Mapped[Project | None] = relationship(lazy="joined")
    approvals: Mapped[list["Approval"]] = relationship(order_by="Approval.id", lazy="selectin")


class Approval(Base):
    """Bir maddedeki her insan beyanı/kararı. Geçersiz kılınan kayıt silinmez, işaretlenir."""

    __tablename__ = "approvals"
    __table_args__ = (
        CheckConstraint(
            "kind in ('delivery','acceptance','objection','it_removal','auditor')", name="ck_approval_kind"
        ),
        Index(
            "uq_approval_active_kind",
            "item_id",
            "revision",
            "kind",
            unique=True,
            postgresql_where=text("invalidated_at IS NULL"),
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    item_id: Mapped[int] = mapped_column(ForeignKey("handover_items.id", ondelete="CASCADE"), nullable=False, index=True)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # Proje maddesinde teslim anındaki proje bilgisi (aşama, açık işler, kararlar, tarihler, bağlantılar)
    snapshot: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = _now_col()
    invalidated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    invalidated_reason: Mapped[str] = mapped_column(String(200), default="", nullable=False)

    actor: Mapped[User] = relationship(lazy="joined")


class AuditEvent(Base):
    """Eklemeli denetim günlüğü. Veritabanı tetikleyicisi UPDATE/DELETE işlemlerini reddeder (V-04)."""

    __tablename__ = "audit_events"
    __table_args__ = (
        CheckConstraint("outcome in ('success','blocked','denied')", name="ck_audit_outcome"),
        Index("ix_audit_org_time", "org_id", "created_at"),
        Index("ix_audit_target", "org_id", "target_type", "target_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    actor_name: Mapped[str] = mapped_column(String(120), nullable=False)
    action: Mapped[str] = mapped_column(String(60), nullable=False)
    target_type: Mapped[str] = mapped_column(String(30), nullable=False)
    target_id: Mapped[int | None] = mapped_column(Integer)
    target_label: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    outcome: Mapped[str] = mapped_column(String(10), default="success", nullable=False)
    detail: Mapped[str] = mapped_column(Text, default="", nullable=False)
    handover_id: Mapped[int | None] = mapped_column(Integer, index=True)
    asset_id: Mapped[int | None] = mapped_column(Integer, index=True)
    created_at: Mapped[datetime] = _now_col()


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("user_id", "dedupe_key", name="uq_notification_dedupe"),
        Index("ix_notification_user_org", "user_id", "org_id", "read_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    target_type: Mapped[str] = mapped_column(String(20), nullable=False)
    target_id: Mapped[int] = mapped_column(Integer, nullable=False)
    dedupe_key: Mapped[str | None] = mapped_column(String(120))
    email_status: Mapped[str] = mapped_column(String(12), default="pending", nullable=False)
    email_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = _now_col()
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UserSession(Base):
    __tablename__ = "sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    csrf_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = _now_col()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user_agent: Mapped[str] = mapped_column(String(200), default="", nullable=False)
