"""Create graph_semantic_edges table for cached document-level semantic similarity.

Revision ID: 0005_create_graph_semantic_edges
Revises: 0004_create_learning_tables
Create Date: 2026-04-15 00:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_create_graph_semantic_edges"
down_revision: str | None = "0004_create_learning_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "graph_semantic_edges",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "source_document_id",
            sa.String(length=36),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "target_document_id",
            sa.String(length=36),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("similarity", sa.Float(), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "source_document_id",
            "target_document_id",
            name="uq_graph_semantic_edges_pair",
        ),
    )
    op.create_index(
        "ix_graph_semantic_edges_similarity",
        "graph_semantic_edges",
        ["similarity"],
        unique=False,
    )
    op.create_index(
        "ix_graph_semantic_edges_source_document_id",
        "graph_semantic_edges",
        ["source_document_id"],
        unique=False,
    )
    op.create_index(
        "ix_graph_semantic_edges_target_document_id",
        "graph_semantic_edges",
        ["target_document_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_graph_semantic_edges_target_document_id", table_name="graph_semantic_edges")
    op.drop_index("ix_graph_semantic_edges_source_document_id", table_name="graph_semantic_edges")
    op.drop_index("ix_graph_semantic_edges_similarity", table_name="graph_semantic_edges")
    op.drop_table("graph_semantic_edges")
