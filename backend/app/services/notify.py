"""Bildirimler ve e-posta adaptörü (İ-18, A-04).

Bildirim kaydı ana işlemle aynı transaction'da oluşur. E-posta gönderimi commit'ten SONRA
yapılır; adaptör hatası devir verisini geri almaz, yalnızca bildirimin e-posta durumunu
'failed' olarak işaretler.
"""
from __future__ import annotations

import logging
import smtplib
from datetime import date
from email.message import EmailMessage
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Handover, Notification, RoleMembership, User

log = logging.getLogger("devirizi.notify")

KIND_LABELS = {
    "assigned": "Devir ataması",
    "pending_approval": "Bekleyen onay",
    "missing": "Eksik bildirimi",
    "overdue": "Gecikme",
    "approved": "Madde onaylandı",
    "closed": "Paket kapandı",
    "membership": "Üyelik",
}


def push(
    db: Session,
    *,
    org_id: int,
    user_ids: set[int] | list[int],
    kind: str,
    title: str,
    body: str,
    target_type: str,
    target_id: int,
    dedupe_key: str | None = None,
    exclude: int | None = None,
) -> None:
    for uid in sorted(set(user_ids)):
        if uid == exclude:
            continue
        stmt = (
            insert(Notification)
            .values(
                org_id=org_id,
                user_id=uid,
                kind=kind,
                title=title,
                body=body,
                target_type=target_type,
                target_id=target_id,
                dedupe_key=dedupe_key,
            )
            .on_conflict_do_nothing(constraint="uq_notification_dedupe")
        )
        db.execute(stmt)


def role_user_ids(db: Session, org_id: int, *roles: str) -> set[int]:
    return set(
        db.scalars(
            select(RoleMembership.user_id).where(
                RoleMembership.org_id == org_id, RoleMembership.role.in_(roles), RoleMembership.active.is_(True)
            )
        )
    )


def sync_overdue(db: Session, org_id: int, today: date) -> int:
    """Son tarihi geçmiş açık paketler için tekil gecikme bildirimi üretir (idempotent)."""
    overdue = db.scalars(
        select(Handover).where(Handover.org_id == org_id, Handover.status == "open", Handover.due_date < today)
    ).all()
    if not overdue:
        return 0
    admins = role_user_ids(db, org_id, "admin")
    for h in overdue:
        days = (today - h.due_date).days
        push(
            db,
            org_id=org_id,
            user_ids=admins | {h.from_user_id, h.to_user_id},
            kind="overdue",
            title=f"{h.code} son tarihi geçti",
            body=f"“{h.title}” paketi {h.due_date.strftime('%d.%m.%Y')} tarihinde kapanmalıydı ({days} gün gecikme).",
            target_type="handover",
            target_id=h.id,
            dedupe_key=f"overdue:{h.id}",
        )
    return len(overdue)


# --- E-posta adaptörü -------------------------------------------------------------------


class MailAdapter:
    def send(self, to: str, subject: str, body: str) -> None:  # pragma: no cover - arayüz
        raise NotImplementedError


class OutboxAdapter(MailAdapter):
    """Yerel test kutusu: her mesaj .eml dosyası olarak yazılır."""

    def __init__(self, directory: str):
        self.dir = Path(directory)

    def send(self, to: str, subject: str, body: str) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        msg = _message(to, subject, body)
        name = f"{len(list(self.dir.glob('*.eml'))) + 1:05d}.eml"
        (self.dir / name).write_bytes(bytes(msg))


class SmtpAdapter(MailAdapter):
    def send(self, to: str, subject: str, body: str) -> None:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=5) as smtp:
            smtp.send_message(_message(to, subject, body))


class FailingAdapter(MailAdapter):
    """Testlerde adaptör arızasını taklit eder."""

    def send(self, to: str, subject: str, body: str) -> None:
        raise ConnectionError("E-posta servisine ulaşılamadı")


def _message(to: str, subject: str, body: str) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = settings.mail_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body + "\n\n— Devirİzi bildirim servisi. Bu mesaj üçüncü taraf hesaplarda işlem yapmaz.")
    return msg


_adapter_override: MailAdapter | None = None


def set_adapter(adapter: MailAdapter | None) -> None:
    global _adapter_override
    _adapter_override = adapter


def adapter() -> MailAdapter:
    if _adapter_override is not None:
        return _adapter_override
    if settings.mail_adapter == "smtp":
        return SmtpAdapter()
    return OutboxAdapter(settings.outbox_dir)


def flush_emails(db: Session, limit: int = 50) -> None:
    """Commit sonrası çağrılır. Hatalar yutulur ve kaydedilir; ana işlem etkilenmez."""
    try:
        pending = db.execute(
            select(Notification, User.email)
            .join(User, User.id == Notification.user_id)
            .where(Notification.email_status == "pending")
            .order_by(Notification.id)
            .limit(limit)
        ).all()
        mail = adapter()
        for note, email in pending:
            try:
                mail.send(email, f"[Devirİzi] {note.title}", note.body)
                note.email_status = "sent"
            except Exception as exc:  # noqa: BLE001 - adaptör hatası ana işlemi etkilemez
                log.warning("Bildirim e-postası gönderilemedi: %s", exc)
                note.email_status = "failed"
        db.commit()
    except Exception as exc:  # noqa: BLE001
        log.warning("E-posta kuyruğu işlenemedi: %s", exc)
        db.rollback()
