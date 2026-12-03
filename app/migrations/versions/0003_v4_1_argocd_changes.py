"""0003_v4_1_argocd_changes

Revision ID: 0003_v4_1_argocd_changes
Revises: 0002_v4_1_change_and_vectors
Create Date: 2026-12-03 10:25:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0003_v4_1_argocd_changes"
down_revision: Union[str, None] = "0002_v4_1_change_and_vectors"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "deployment_changes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("app_name", sa.String(length=255), nullable=False),
        sa.Column("project", sa.String(length=100), nullable=False, default="default"),
        sa.Column("namespace", sa.String(length=100), nullable=False, default="default"),
        sa.Column("revision", sa.String(length=128), nullable=False),
        sa.Column("previous_revision", sa.String(length=128), nullable=False, default=""),
        sa.Column("author", sa.String(length=255), nullable=False, default="argocd"),
        sa.Column("commit_message", sa.Text(), nullable=False, default=""),
        sa.Column("image_tag", sa.String(length=255), nullable=False, default=""),
        sa.Column("sync_status", sa.String(length=50), nullable=False, default="Synced"),
        sa.Column("health_status", sa.String(length=50), nullable=False, default="Healthy"),
        sa.Column("changed_files", sa.Text(), nullable=False, default="[]"),
        sa.Column("diff_summary", sa.Text(), nullable=False, default=""),
        sa.Column("deployed_at", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_deployment_changes_app_name"),
        "deployment_changes",
        ["app_name"],
        unique=False,
    )
    op.create_index(
        op.f("ix_deployment_changes_namespace"),
        "deployment_changes",
        ["namespace"],
        unique=False,
    )
    op.create_index(
        op.f("ix_deployment_changes_revision"),
        "deployment_changes",
        ["revision"],
        unique=False,
    )
    op.create_index(
        op.f("ix_deployment_changes_deployed_at"),
        "deployment_changes",
        ["deployed_at"],
        unique=False,
    )
    op.create_index(
        "idx_deployment_changes_ns_time",
        "deployment_changes",
        ["namespace", "deployed_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("idx_deployment_changes_ns_time", table_name="deployment_changes")
    op.drop_index(op.f("ix_deployment_changes_deployed_at"), table_name="deployment_changes")
    op.drop_index(op.f("ix_deployment_changes_revision"), table_name="deployment_changes")
    op.drop_index(op.f("ix_deployment_changes_namespace"), table_name="deployment_changes")
    op.drop_index(op.f("ix_deployment_changes_app_name"), table_name="deployment_changes")
    op.drop_table("deployment_changes")
