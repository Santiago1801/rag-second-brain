"""Local JSON adapter persisting runtime AI overrides in `<data_dir>/settings.json`."""

from __future__ import annotations

import json
from pathlib import Path

from rag_brain.domain.entities.ai_config import (
    AIProviderType,
    ChatProviderConfig,
    EmbeddingProviderConfig,
    RuntimeAIProfile,
)
from rag_brain.domain.exceptions import ConfigurationError

SETTINGS_FILENAME = "settings.json"


class LocalRuntimeSettingsStore:
    """Implements RuntimeSettingsStorePort using a Git-ignored JSON file under `data/`."""

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir.resolve()
        self._settings_path = (self._data_dir / SETTINGS_FILENAME).resolve()

    @property
    def settings_path(self) -> Path:
        return self._settings_path

    def load_profile(self) -> RuntimeAIProfile | None:
        """Load persisted runtime AI settings if present; return None otherwise."""
        if not self._settings_path.is_file():
            return None

        try:
            raw = json.loads(self._settings_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ConfigurationError(
                f"Failed to read local AI settings at '{self._settings_path}': {exc}"
            ) from exc

        if not isinstance(raw, dict):
            raise ConfigurationError("Local AI settings file must contain a JSON object.")

        try:
            provider = AIProviderType(str(raw["provider"]).strip().lower())
            chat_raw = raw["chat"]
            embedding_raw = raw["embedding"]
            if not isinstance(chat_raw, dict) or not isinstance(embedding_raw, dict):
                raise ConfigurationError("Local AI settings missing 'chat' or 'embedding' objects.")

            chat_provider = AIProviderType(
                str(chat_raw.get("provider", provider.value)).strip().lower()
            )
            embedding_provider = AIProviderType(
                str(embedding_raw.get("provider", provider.value)).strip().lower()
            )

            chat = ChatProviderConfig(
                provider=chat_provider,
                base_url=str(chat_raw["base_url"]).strip(),
                api_key=str(chat_raw.get("api_key", "")),
                model=str(chat_raw["model"]).strip(),
            )
            embedding = EmbeddingProviderConfig(
                provider=embedding_provider,
                base_url=str(embedding_raw["base_url"]).strip(),
                api_key=str(embedding_raw.get("api_key", "")),
                model=str(embedding_raw["model"]).strip(),
                dimensions=int(embedding_raw["dimensions"]),
            )
            return RuntimeAIProfile(provider=provider, chat=chat, embedding=embedding)
        except ConfigurationError:
            raise
        except (KeyError, TypeError, ValueError) as exc:
            raise ConfigurationError(f"Malformed local AI settings file: {exc}") from exc

    def save_profile(self, profile: RuntimeAIProfile) -> RuntimeAIProfile:
        """Write validated runtime AI settings to `<data_dir>/settings.json`."""
        self._data_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "provider": profile.provider.value,
            "chat": {
                "provider": profile.chat.provider.value,
                "base_url": profile.chat.base_url,
                "api_key": profile.chat.api_key,
                "model": profile.chat.model,
            },
            "embedding": {
                "provider": profile.embedding.provider.value,
                "base_url": profile.embedding.base_url,
                "api_key": profile.embedding.api_key,
                "model": profile.embedding.model,
                "dimensions": profile.embedding.dimensions,
            },
        }
        self._settings_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return profile

    def clear_profile(self) -> None:
        """Delete `<data_dir>/settings.json` if it exists."""
        self._settings_path.unlink(missing_ok=True)
