"""0004_v4_1_hitl_approvals

Revision ID: 0004_v4_1_hitl_approvals
Revises: 0003_v4_1_argocd_changes
Create Date: 2026-12-03 14:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0004_v4_1_hitl_approvals"
down_revision: Union[str, None] = "0003_v4_1_argocd_changes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "agent_approvals",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("approval_id", sa.String(length=100), nullable=False),
        sa.Column("incident_query", sa.Text(), nullable=False, default=""),
        sa.Column("namespace", sa.String(length=100), nullable=False, default="sre-rag"),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("target", sa.String(length=255), nullable=False),
        sa.Column("recommended_command", sa.Text(), nullable=False, default=""),
        sa.Column("root_cause", sa.Text(), nullable=False, default=""),
        sa.Column("description", sa.Text(), nullable=False, default=""),
        sa.Column("parameters_json", sa.Text(), nullable=False, default="{}"),
        sa.Column("suspected_revision", sa.String(length=128), nullable=False, default=""),
        sa.Column("previous_revision", sa.String(length=128), nullable=False, default=""),
        sa.Column("status", sa.String(length=50), nullable=False, default="pending_approval"),
        sa.Column("requested_by", sa.String(length=255), nullable=False, default="sre-agent"),
        sa.Column("approved_by", sa.String(length=255), nullable=True),
        sa.Column("rejected_by", sa.String(length=255), nullable=True),
        sa.Column("decision_note", sa.Text(), nullable=False, default=""),
        sa.Column("execution_result_json", sa.Text(), nullable=False, default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_agent_approvals_approval_id"),
        "agent_approvals",
        ["approval_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_agent_approvals_namespace"),
        "agent_approvals",
        ["namespace"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_approvals_status"),
        "agent_approvals",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_approvals_created_at"),
        "agent_approvals",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        "idx_agent_approvals_status_created",
        "agent_approvals",
        ["status", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("idx_agent_approvals_status_created", table_name="agent_approvals")
    op.drop_index(op.f("ix_agent_approvals_created_at"), table_name="agent_approvals")
    op.drop_index(op.f("ix_agent_approvals_status"), table_name="agent_approvals")
    op.drop_index(op.f("ix_agent_approvals_namespace"), table_name="agent_approvals")
    op.drop_index(op.f("ix_agent_approvals_approval_id"), table_name="agent_approvals")
    op.drop_table("agent_approvals")
