"""Segregated domain port for local runtime AI provider profile persistence."""

from __future__ import annotations

from typing import Protocol

from rag_brain.domain.entities.ai_config import RuntimeAIProfile


class RuntimeSettingsStorePort(Protocol):
    """Port for loading, saving, and clearing local runtime AI settings overrides."""

    def load_profile(self) -> RuntimeAIProfile | None:
        """Load the persisted runtime profile, or return None when no override exists."""
        ...

    def save_profile(self, profile: RuntimeAIProfile) -> RuntimeAIProfile:
        """Persist a validated runtime profile and return it."""
        ...

    def clear_profile(self) -> None:
        """Remove any local runtime override so `.env` defaults apply again."""
        ...
