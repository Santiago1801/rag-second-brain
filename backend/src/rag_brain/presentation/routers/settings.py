"""HTTP router for dynamic runtime AI provider settings (LM Studio / OpenAI / NVIDIA NIM)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from rag_brain.application.use_cases.settings import (
    GetAISettingsUseCase,
    ResetAISettingsUseCase,
    TestAIConnectionUseCase,
    UpdateAISettingsUseCase,
)
from rag_brain.presentation.dependencies import (
    get_ai_settings_use_case,
    get_reset_ai_settings_use_case,
    get_test_ai_connection_use_case,
    get_update_ai_settings_use_case,
)
from rag_brain.presentation.schemas.settings import (
    AISettingsResponse,
    TestAIConnectionRequest,
    TestAIConnectionResponse,
    UpdateAISettingsRequest,
)

router = APIRouter(prefix="/api/v1/settings/ai", tags=["settings"])


@router.get("", response_model=AISettingsResponse)
def get_ai_settings(
    use_case: Annotated[GetAISettingsUseCase, Depends(get_ai_settings_use_case)],
) -> AISettingsResponse:
    """Return active AI provider settings (with masked API keys) and quick-fill presets."""
    return AISettingsResponse.from_domain(use_case.execute())


@router.put("", response_model=AISettingsResponse)
def update_ai_settings(
    payload: UpdateAISettingsRequest,
    use_case: Annotated[UpdateAISettingsUseCase, Depends(get_update_ai_settings_use_case)],
) -> AISettingsResponse:
    """Validate and save a local runtime AI provider override to `data/settings.json`."""
    updated = use_case.execute(payload.to_domain_input())
    return AISettingsResponse.from_domain(updated)


@router.post("/test", response_model=TestAIConnectionResponse)
def test_ai_connection(
    use_case: Annotated[TestAIConnectionUseCase, Depends(get_test_ai_connection_use_case)],
    payload: TestAIConnectionRequest | None = None,
) -> TestAIConnectionResponse:
    """Probe connectivity and list discovered models for submitted or active AI config."""
    health = use_case.execute(payload.to_domain_input() if payload is not None else None)
    return TestAIConnectionResponse.from_domain(health)


@router.delete("", response_model=AISettingsResponse)
def reset_ai_settings(
    use_case: Annotated[ResetAISettingsUseCase, Depends(get_reset_ai_settings_use_case)],
) -> AISettingsResponse:
    """Delete local runtime AI override and restore `.env` defaults immediately."""
    reset_view = use_case.execute()
    return AISettingsResponse.from_domain(reset_view)
