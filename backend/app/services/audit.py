"""Eklemeli denetim günlüğü (İ-19, V-04, K-04)."""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..db import SessionLocal
from ..models import AuditEvent, User

ACTION_LABELS: dict[str, str] = {
    "auth.login": "Oturum açtı",
    "auth.login_failed": "Başarısız giriş denemesi",
    "auth.logout": "Oturumu kapattı",
    "auth.switch_org": "Kurum değiştirdi",
    "member.created": "Üye ekledi",
    "member.role_changed": "Üye rolünü değiştirdi",
    "member.deactivated": "Üyeliği pasifleştirdi",
    "member.reactivated": "Üyeliği yeniden etkinleştirdi",
    "project.created": "Proje oluşturdu",
    "project.updated": "Projeyi güncelledi",
    "project.entry_added": "Proje bilgisi ekledi",
    "project.entry_updated": "Proje bilgisini güncelledi",
    "project.entry_deleted": "Proje bilgisini sildi",
    "project.lead_changed": "Proje sorumlusu değişti",
    "asset.created": "Varlık oluşturdu",
    "asset.updated": "Varlığı güncelledi",
    "asset.owner_changed": "Sorumluyu değiştirdi",
    "asset.verified": "Sahipliği doğruladı",
    "handover.created": "Devir paketi oluşturdu",
    "handover.closed": "Devir paketini kapattı",
    "handover.close_blocked": "Kapanış engellendi",
    "handover.report": "Devir raporu indirdi",
    "item.delivered": "Teslim beyanı verdi",
    "item.redelivered": "Düzeltme ile yeniden teslim etti",
    "item.accepted": "Teslimi doğruladı",
    "item.missing": "Eksik bildirdi",
    "item.it_removal": "Eski erişim kaldırma onayı verdi (manuel)",
    "item.auditor": "Denetçi onayı verdi",
    "item.approved": "Madde onaylandı",
    "item.auditor_required": "Denetçi onayı zorunlu hale geldi",
    "item.context_changed": "Proje bilgisi değişti, yeniden teslim gerekli",
    "item.action_denied": "Yetkisiz madde işlemi reddedildi",
    "system.seed": "Demo verisi oluşturuldu",
}

OUTCOME_LABELS = {"success": "Başarılı", "blocked": "Engellendi", "denied": "Reddedildi"}


def record(
    db: Session,
    *,
    org_id: int,
    actor: User | None,
    action: str,
    target_type: str,
    target_id: int | None,
    target_label: str = "",
    outcome: str = "success",
    detail: str = "",
    handover_id: int | None = None,
    asset_id: int | None = None,
) -> AuditEvent:
    """Olayı çağıranın transaction'ına ekler; işlem geri alınırsa olay da geri alınır."""
    ev = AuditEvent(
        org_id=org_id,
        actor_id=actor.id if actor else None,
        actor_name=actor.display_name if actor else "Sistem",
        action=action,
        target_type=target_type,
        target_id=target_id,
        target_label=target_label[:200],
        outcome=outcome,
        detail=detail,
        handover_id=handover_id,
        asset_id=asset_id,
    )
    db.add(ev)
    return ev


def record_separately(**kwargs) -> None:
    """Ana işlem reddedildiğinde (409/403) olayı ayrı transaction'da kalıcı yazar."""
    actor: User | None = kwargs.pop("actor", None)
    with SessionLocal() as s:
        if actor is not None:
            actor = s.get(User, actor.id)
        record(s, actor=actor, **kwargs)
        s.commit()
