"""SQLAlchemy engine and session factory helpers."""

from __future__ import annotations

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker


def create_db_engine(database_url: str) -> Engine:
    """Create a pooled SQLAlchemy engine with connection liveness checks."""
    return create_engine(
        database_url,
        pool_pre_ping=True,
    )


def create_session_factory(database_url: str) -> sessionmaker[Session]:
    """Create a configured sessionmaker bound to the PostgreSQL engine."""
    engine = create_db_engine(database_url)
    return sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )
