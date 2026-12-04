"""PostgreSQL health adapter verifying connectivity and pgvector extension presence."""

from __future__ import annotations

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from rag_brain.domain.entities.health import DatabaseHealth


class PostgresHealthAdapter:
    """Implements DatabaseHealthPort using SQLAlchemy + psycopg."""

    def __init__(self, database_url: str, *, engine: Engine | None = None) -> None:
        self._engine = engine or create_engine(
            database_url,
            pool_pre_ping=True,
            connect_args={"connect_timeout": 3},
        )

    def check_database(self) -> DatabaseHealth:
        try:
            with self._engine.connect() as connection:
                connection.execute(text("SELECT 1"))
                has_vector = bool(
                    connection.execute(
                        text("SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname = 'vector')")
                    ).scalar()
                )
            detail = None if has_vector else "pgvector extension is not enabled yet."
            return DatabaseHealth(
                connected=True,
                pgvector_enabled=has_vector,
                detail=detail,
            )
        except (SQLAlchemyError, OSError) as exc:
            return DatabaseHealth(
                connected=False,
                pgvector_enabled=False,
                detail=f"Database connection failed: {exc}",
            )
