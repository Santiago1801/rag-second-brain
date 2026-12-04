"""Health and AI provider connectivity HTTP endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from rag_brain.application.use_cases.check_ai_provider import CheckAIProviderUseCase
from rag_brain.application.use_cases.check_system_health import CheckSystemHealthUseCase
from rag_brain.presentation.dependencies import (
    get_check_ai_provider_use_case,
    get_check_system_health_use_case,
)
from rag_brain.presentation.schemas.health import (
    AIProviderHealthResponse,
    SystemHealthResponse,
)

router = APIRouter(prefix="/api/v1/health", tags=["health"])


@router.get("", response_model=SystemHealthResponse)
def get_system_health(
    use_case: Annotated[CheckSystemHealthUseCase, Depends(get_check_system_health_use_case)],
) -> SystemHealthResponse:
    """Check backend, PostgreSQL, and pgvector readiness."""
    return SystemHealthResponse.from_domain(use_case.execute())


@router.get("/ai", response_model=AIProviderHealthResponse)
def get_ai_provider_health(
    use_case: Annotated[CheckAIProviderUseCase, Depends(get_check_ai_provider_use_case)],
) -> AIProviderHealthResponse:
    """Verify reachability of the configured OpenAI-compatible AI provider."""
    return AIProviderHealthResponse.from_domain(use_case.execute())
