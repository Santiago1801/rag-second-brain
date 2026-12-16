"""Pydantic Settings adapter that constructs pure domain configuration objects."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict

from rag_brain.domain.entities.ai_config import (
    AIProviderType,
    ChatProviderConfig,
    EmbeddingProviderConfig,
)
from rag_brain.domain.exceptions import ConfigurationError


class Settings(BaseSettings):
    """Loads environment variables and maps them into validated domain configs."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://rag_user:change_me_local@localhost:5432/rag_brain"

    ai_provider: str = "lmstudio"
    ai_chat_base_url: str = "http://localhost:1234/v1"
    ai_chat_api_key: str = "lm-studio"
    ai_chat_model: str = "local-model"

    ai_embedding_base_url: str = "http://localhost:1234/v1"
    ai_embedding_api_key: str = "lm-studio"
    ai_embedding_model: str = "text-embedding-nomic-embed-text-v1.5"
    ai_embedding_dimensions: int = 768

    data_dir: str = "../data"
    cors_origins: str = "http://localhost:5173"

    max_document_upload_mb: int = 50
    max_backup_upload_mb: int = 500
    max_backup_uncompressed_mb: int = 1024
    max_backup_entries: int = 20_000

    def _resolve_provider(self) -> AIProviderType:
        normalized = self.ai_provider.strip().lower()
        try:
            return AIProviderType(normalized)
        except ValueError as exc:
            valid = ", ".join(item.value for item in AIProviderType)
            raise ConfigurationError(
                f"Unsupported AI_PROVIDER '{self.ai_provider}'. Expected one of: {valid}."
            ) from exc

    def to_chat_config(self) -> ChatProviderConfig:
        """Build a validated pure-domain ChatProviderConfig."""
        return ChatProviderConfig(
            provider=self._resolve_provider(),
            base_url=self.ai_chat_base_url.strip(),
            api_key=self.ai_chat_api_key,
            model=self.ai_chat_model.strip(),
        )

    def to_embedding_config(self) -> EmbeddingProviderConfig:
        """Build a validated pure-domain EmbeddingProviderConfig."""
        return EmbeddingProviderConfig(
            provider=self._resolve_provider(),
            base_url=self.ai_embedding_base_url.strip(),
            api_key=self.ai_embedding_api_key,
            model=self.ai_embedding_model.strip(),
            dimensions=self.ai_embedding_dimensions,
        )

    def cors_origin_list(self) -> list[str]:
        """Split comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
