"""Use case: inspect overall backend and PostgreSQL/pgvector health."""

from __future__ import annotations

from rag_brain.domain.entities.ai_config import ChatProviderConfig, EmbeddingProviderConfig
from rag_brain.domain.entities.health import SystemHealth
from rag_brain.domain.ports.health_port import DatabaseHealthPort


class CheckSystemHealthUseCase:
    """Checks database connectivity and reports active AI configuration metadata."""

    def __init__(
        self,
        db_health_port: DatabaseHealthPort,
        chat_config: ChatProviderConfig,
        embedding_config: EmbeddingProviderConfig,
        service_name: str = "rag-brain-backend",
    ) -> None:
        self._db_health_port = db_health_port
        self._chat_config = chat_config
        self._embedding_config = embedding_config
        self._service_name = service_name

    def execute(self) -> SystemHealth:
        db_health = self._db_health_port.check_database()
        is_ready = db_health.connected and db_health.pgvector_enabled
        overall_status = "ok" if is_ready else "degraded"
        return SystemHealth(
            status=overall_status,
            service=self._service_name,
            database=db_health,
            ai_provider=self._chat_config.provider,
            chat_model=self._chat_config.model,
            embedding_model=self._embedding_config.model,
            embedding_dimensions=self._embedding_config.dimensions,
        )
