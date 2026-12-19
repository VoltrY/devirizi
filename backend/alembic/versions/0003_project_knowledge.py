"""proje bilgisi, proje devri maddesi, proje yöneticisi rolü, yenileme tarihi, e-posta yeniden deneme

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-19
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_membership_role", "role_memberships", type_="check")
    op.create_check_constraint(
        "ck_membership_role", "role_memberships", "role in ('admin','manager','it','auditor','member')"
    )

    op.add_column("projects", sa.Column("phase", sa.String(20), nullable=False, server_default="development"))
    op.create_check_constraint(
        "ck_project_phase", "projects", "phase in ('planning','development','testing','live','closing')"
    )
    op.create_table(
        "project_entries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("org_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(12), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False, server_default=""),
        sa.Column("url", sa.String(500), nullable=False, server_default=""),
        sa.Column("due_date", sa.Date()),
        sa.Column("done", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("kind in ('task','decision','deadline','link')", name="ck_entry_kind"),
        sa.CheckConstraint("kind <> 'link' OR url <> ''", name="ck_entry_link_url"),
        sa.CheckConstraint("kind <> 'deadline' OR due_date IS NOT NULL", name="ck_entry_deadline_date"),
    )
    op.create_index("ix_project_entries_project_id", "project_entries", ["project_id"])

    op.add_column("assets", sa.Column("renewal_date", sa.Date()))
    op.drop_table("asset_project_links")

    op.alter_column("handover_items", "asset_id", nullable=True)
    op.add_column("handover_items", sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id")))
    op.create_unique_constraint("uq_item_handover_project", "handover_items", ["handover_id", "project_id"])
    op.create_check_constraint(
        "ck_item_asset_or_project", "handover_items", "(asset_id IS NULL) <> (project_id IS NULL)"
    )
    op.create_index(
        "uq_item_project_open", "handover_items", ["project_id"], unique=True, postgresql_where=sa.text("is_open")
    )
    op.add_column("approvals", sa.Column("snapshot", JSONB()))

    op.add_column("notifications", sa.Column("email_attempts", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("notifications", "email_attempts")
    op.drop_column("approvals", "snapshot")
    op.drop_index("uq_item_project_open", table_name="handover_items")
    op.drop_constraint("ck_item_asset_or_project", "handover_items", type_="check")
    op.drop_constraint("uq_item_handover_project", "handover_items", type_="unique")
    op.drop_column("handover_items", "project_id")
    op.execute("DELETE FROM handover_items WHERE asset_id IS NULL")
    op.alter_column("handover_items", "asset_id", nullable=False)
    op.create_table(
        "asset_project_links",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("org_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("assets.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.UniqueConstraint("asset_id", "project_id", name="uq_asset_project_link"),
    )
    op.drop_column("assets", "renewal_date")
    op.drop_index("ix_project_entries_project_id", table_name="project_entries")
    op.drop_table("project_entries")
    op.drop_constraint("ck_project_phase", "projects", type_="check")
    op.drop_column("projects", "phase")
    op.execute("UPDATE role_memberships SET role = 'member' WHERE role = 'manager'")
    op.drop_constraint("ck_membership_role", "role_memberships", type_="check")
    op.create_check_constraint("ck_membership_role", "role_memberships", "role in ('admin','it','auditor','member')")
