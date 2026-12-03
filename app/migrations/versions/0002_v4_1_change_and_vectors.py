"""0002_v4_1_change_and_vectors

Revision ID: 0002_v4_1_change_and_vectors
Revises: 0001_initial_schema
Create Date: 2026-12-03 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

try:
    from pgvector.sqlalchemy import Vector
except Exception:  # pragma: no cover
    def Vector(_dim: int = 384):  # type: ignore[misc]
        return sa.JSON()

# revision identifiers, used by Alembic.
revision: str = "0002_v4_1_change_and_vectors"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "document_chunks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("chunk_id", sa.String(length=255), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("source", sa.String(length=500), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=False),
        sa.Column("section", sa.String(length=500), nullable=True, default=""),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("search_tokens", sa.Text(), nullable=True, default=""),
        sa.Column("metadata_json", sa.Text(), nullable=True, default="{}"),
        sa.Column("embedding", Vector(384), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_document_chunks_chunk_id"),
        "document_chunks",
        ["chunk_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_document_chunks_category"),
        "document_chunks",
        ["category"],
        unique=False,
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_document_chunks_hnsw "
        "ON document_chunks USING hnsw (embedding vector_cosine_ops) "
        "WITH (m = 16, ef_construction = 64)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_document_chunks_hnsw")
    op.drop_index(op.f("ix_document_chunks_category"), table_name="document_chunks")
    op.drop_index(op.f("ix_document_chunks_chunk_id"), table_name="document_chunks")
    op.drop_table("document_chunks")
