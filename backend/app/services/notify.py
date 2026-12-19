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


# --- E-posta -------------------------------------------------------------------------

MAX_EMAIL_ATTEMPTS = 5


def _message(to: str, subject: str, body: str) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = settings.mail_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body + "\n\nDevirİzi bildirimi. Bu mesaj üçüncü taraf hesaplarda işlem yapmaz.")
    return msg


def write_to_outbox(to: str, subject: str, body: str) -> None:
    """Yerel test kutusu: her mesaj .eml dosyası olarak yazılır."""
    directory = Path(settings.outbox_dir)
    directory.mkdir(parents=True, exist_ok=True)
    name = f"{len(list(directory.glob('*.eml'))) + 1:05d}.eml"
    (directory / name).write_bytes(bytes(_message(to, subject, body)))


def send_smtp(to: str, subject: str, body: str) -> None:
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(_message(to, subject, body))


def send_email(to: str, subject: str, body: str) -> None:
    if settings.mail_adapter == "smtp":
        send_smtp(to, subject, body)
    else:
        write_to_outbox(to, subject, body)


def flush_emails(db: Session, limit: int = 50) -> None:
    """Bekleyen ve daha önce başarısız olan e-postaları gönderir (A-04).

    Commit sonrası çağrılır. Gönderim hatası devir verisini geri almaz; bildirim 'failed' kalır ve
    sonraki çağrıda en çok MAX_EMAIL_ATTEMPTS kez yeniden denenir.
    """
    try:
        rows = db.execute(
            select(Notification, User.email)
            .join(User, User.id == Notification.user_id)
            .where(Notification.email_status.in_(("pending", "failed")),
                   Notification.email_attempts < MAX_EMAIL_ATTEMPTS)
            .order_by(Notification.id)
            .limit(limit)
        ).all()
        for note, email in rows:
            note.email_attempts += 1
            try:
                send_email(email, f"[Devirİzi] {note.title}", note.body)
                note.email_status = "sent"
            except Exception as exc:  # noqa: BLE001 - e-posta hatası ana işlemi etkilemez
                log.warning("Bildirim e-postası gönderilemedi (bildirim %s, deneme %s): %s",
                            note.id, note.email_attempts, type(exc).__name__)
                note.email_status = "failed"
        db.commit()
    except Exception as exc:  # noqa: BLE001
        log.warning("E-posta kuyruğu işlenemedi: %s", type(exc).__name__)
        db.rollback()
