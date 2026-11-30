"""Kural tabanlı risk motoru (İ-16, İ-17).

Puan bir güvenlik kararı değildir; yalnızca açıklanabilir kontrol önceliği sunar.
Yapay zekâ veya istatistiksel model kullanılmaz.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Asset, AssetOwnership, Handover, HandoverItem, RoleMembership

PRIVILEGED = 30
NO_SECONDARY = 20
STALE_VERIFICATION = 20
OPEN_MISSING = 30
STALE_DAYS = 90


@dataclass
class RiskFactor:
    code: str
    label: str
    points: int
    applies: bool


@dataclass
class RiskResult:
    score: int
    level: str
    factors: list[RiskFactor] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "score": self.score,
            "level": self.level,
            "level_label": LEVEL_LABELS[self.level],
            "factors": [f.__dict__ for f in self.factors],
        }


LEVEL_LABELS = {"low": "Düşük", "medium": "Orta", "high": "Yüksek"}


def level_for(score: int) -> str:
    if score >= 70:
        return "high"
    if score >= 40:
        return "medium"
    return "low"


def compute(
    *, privileged: bool, has_secondary: bool, last_verified: date | None, open_missing: bool, today: date
) -> RiskResult:
    age = (today - last_verified).days if last_verified else None
    stale = age is None or age >= STALE_DAYS
    stale_label = (
        "Sahiplik hiç doğrulanmamış"
        if age is None
        else f"Son doğrulama {age} gün önce (eşik {STALE_DAYS} gün)"
    )
    factors = [
        RiskFactor("privileged", "Ayrıcalıklı (yönetici düzeyi) erişim", PRIVILEGED, privileged),
        RiskFactor("no_secondary", "İkinci sorumlu tanımlı değil", NO_SECONDARY, not has_secondary),
        RiskFactor(
            "stale_verification",
            stale_label if stale else f"Son doğrulama {age} gün önce",
            STALE_VERIFICATION,
            stale,
        ),
        RiskFactor("open_missing", "Açık devirde eksik bildirilmiş kontrol", OPEN_MISSING, open_missing),
    ]
    score = min(100, sum(f.points for f in factors if f.applies))
    return RiskResult(score=score, level=level_for(score), factors=factors)


class RiskContext:
    """Bir kurumdaki varlıklar için toplu risk hesabı (N+1 sorgudan kaçınır)."""

    def __init__(self, db: Session, org_id: int, today: date):
        self.today = today
        rows = db.execute(
            select(AssetOwnership.asset_id)
            .join(
                RoleMembership,
                (RoleMembership.user_id == AssetOwnership.user_id) & (RoleMembership.org_id == AssetOwnership.org_id),
            )
            .where(
                AssetOwnership.org_id == org_id,
                AssetOwnership.kind == "secondary",
                AssetOwnership.valid_until.is_(None),
                RoleMembership.active.is_(True),
            )
        )
        self.with_secondary = {r[0] for r in rows}
        self.open_missing = set(
            db.scalars(
                select(HandoverItem.asset_id)
                .join(Handover)
                .where(Handover.org_id == org_id, Handover.status == "open", HandoverItem.status == "missing")
            )
        )

    def for_asset(self, asset: Asset) -> RiskResult:
        return compute(
            privileged=asset.privileged,
            has_secondary=asset.id in self.with_secondary,
            last_verified=asset.last_verified_at,
            open_missing=asset.id in self.open_missing,
            today=self.today,
        )
