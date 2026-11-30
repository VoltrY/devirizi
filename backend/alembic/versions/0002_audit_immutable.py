"""audit_events tablosunu eklemeli (append-only) yapar

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-30

Denetim olayları uygulama arayüzünden düzenlenemez veya silinemez (V-04). Bu tetikleyici,
veritabanı düzeyinde de UPDATE ve DELETE işlemlerini reddeder. Yalnızca geliştirme ortamındaki
demo sıfırlama komutu TRUNCATE kullanır (satır tetikleyicisi TRUNCATE ile çalışmaz).
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION audit_events_immutable() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'audit_events kayıtları değiştirilemez veya silinemez'
                USING ERRCODE = 'insufficient_privilege';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_audit_events_immutable
        BEFORE UPDATE OR DELETE ON audit_events
        FOR EACH ROW EXECUTE FUNCTION audit_events_immutable();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_audit_events_immutable ON audit_events")
    op.execute("DROP FUNCTION IF EXISTS audit_events_immutable()")
