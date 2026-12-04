"""Port for checking relational and vector database readiness."""

from __future__ import annotations

from typing import Protocol

from rag_brain.domain.entities.health import DatabaseHealth


class DatabaseHealthPort(Protocol):
    """Checks database connectivity and pgvector availability."""

    def check_database(self) -> DatabaseHealth:
        """Probe the configured database and return its current health status."""
        ...
