"""Uygulama yapılandırması. Tüm gizli değerler ortam değişkenlerinden okunur."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    env: str = field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    database_url: str = field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL", "postgresql+psycopg://devirizi:devirizi@localhost:5432/devirizi"
        )
    )
    # K-05: oturum en çok 8 saat; ortam değişkeni bu sınırı aşamaz
    session_hours: int = field(default_factory=lambda: max(1, min(8, int(os.getenv("SESSION_HOURS", "8")))))
    cookie_secure: bool = field(default_factory=lambda: _bool("COOKIE_SECURE", False))
    allowed_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            o.strip()
            for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
            if o.strip()
        )
    )
    mail_adapter: str = field(default_factory=lambda: os.getenv("MAIL_ADAPTER", "outbox"))
    smtp_host: str = field(default_factory=lambda: os.getenv("SMTP_HOST", "localhost"))
    smtp_port: int = field(default_factory=lambda: int(os.getenv("SMTP_PORT", "587")))
    smtp_user: str = field(default_factory=lambda: os.getenv("SMTP_USER", ""))
    smtp_password: str = field(default_factory=lambda: os.getenv("SMTP_PASSWORD", ""))
    mail_from: str = field(default_factory=lambda: os.getenv("MAIL_FROM", "bildirim@devirizi.local"))
    outbox_dir: str = field(default_factory=lambda: os.getenv("OUTBOX_DIR", "/tmp/devirizi-outbox"))
    login_max_attempts: int = field(default_factory=lambda: int(os.getenv("LOGIN_MAX_ATTEMPTS", "8")))

    @property
    def is_dev(self) -> bool:
        return self.env in {"development", "test"}


settings = Settings()

SESSION_COOKIE = "devirizi_session"
CSRF_COOKIE = "devirizi_csrf"
CSRF_HEADER = "x-csrf-token"
