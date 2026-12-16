"""Create groups catalog table, seed default General category, and backfill existing groups.

Revision ID: 0006_create_groups_table
Revises: 0005_create_graph_semantic_edges
Create Date: 2026-12-15 00:00:00
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision: str = "0006_create_groups_table"
down_revision: str | None = "0005_create_graph_semantic_edges"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFAULT_GROUP_ID = "00000000-0000-0000-0000-000000000001"
DEFAULT_GROUP_NAME = "General"
DEFAULT_GROUP_COLOR = "#64748b"
DEFAULT_GROUP_DESCRIPTION = "Default category for general notes and documents."


def upgrade() -> None:
    op.create_table(
        "groups",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False, unique=True),
        sa.Column("color", sa.String(length=7), nullable=True),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_groups_is_default", "groups", ["is_default"], unique=False)
    op.execute("CREATE UNIQUE INDEX uq_groups_name_lower ON groups (LOWER(name))")

    # Seed protected default 'General' group and backfill any pre-existing group names.
    bind = op.get_bind()
    now = datetime.now(UTC)

    groups_table = sa.table(
        "groups",
        sa.column("id", sa.String(length=36)),
        sa.column("name", sa.String(length=120)),
        sa.column("color", sa.String(length=7)),
        sa.column("description", sa.Text()),
        sa.column("is_default", sa.Boolean()),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )

    rows_to_insert: list[dict[str, object]] = [
        {
            "id": DEFAULT_GROUP_ID,
            "name": DEFAULT_GROUP_NAME,
            "color": DEFAULT_GROUP_COLOR,
            "description": DEFAULT_GROUP_DESCRIPTION,
            "is_default": True,
            "created_at": now,
            "updated_at": now,
        }
    ]
    seen_lower: set[str] = {DEFAULT_GROUP_NAME.lower()}

    existing_names: list[str] = []
    for query in (
        "SELECT DISTINCT group_name FROM documents WHERE group_name IS NOT NULL",
        "SELECT DISTINCT group_filter FROM chat_conversations WHERE group_filter IS NOT NULL",
        "SELECT DISTINCT group_name FROM study_decks WHERE group_name IS NOT NULL",
    ):
        result = bind.execute(sa.text(query))
        for (raw_name,) in result.fetchall():
            if isinstance(raw_name, str):
                cleaned = " ".join(raw_name.split()).strip()
                if cleaned:
                    existing_names.append(cleaned)

    for candidate in sorted(existing_names, key=str.lower):
        key = candidate.lower()
        if key in seen_lower or len(candidate) > 120:
            continue
        seen_lower.add(key)
        rows_to_insert.append(
            {
                "id": str(uuid.uuid4()),
                "name": candidate,
                "color": None,
                "description": "",
                "is_default": False,
                "created_at": now,
                "updated_at": now,
            }
        )

    op.bulk_insert(groups_table, rows_to_insert)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_groups_name_lower")
    op.drop_index("ix_groups_is_default", table_name="groups")
    op.drop_table("groups")
