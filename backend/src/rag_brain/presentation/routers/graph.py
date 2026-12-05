"""HTTP router for the Hybrid Knowledge Graph ("Neural Network View")."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from rag_brain.application.use_cases.graph import (
    GetKnowledgeGraphUseCase,
    RebuildSemanticGraphCacheUseCase,
)
from rag_brain.presentation.dependencies import (
    get_knowledge_graph_use_case,
    get_rebuild_semantic_graph_cache_use_case,
)
from rag_brain.presentation.schemas.graph import (
    KnowledgeGraphResponse,
    RebuildGraphResponse,
)

router = APIRouter(prefix="/api/v1/graph", tags=["graph"])


@router.get("", response_model=KnowledgeGraphResponse)
def get_knowledge_graph(
    use_case: Annotated[GetKnowledgeGraphUseCase, Depends(get_knowledge_graph_use_case)],
    semantic_threshold: Annotated[float, Query(ge=0.0, le=1.0)] = 0.72,
    group: Annotated[str | None, Query()] = None,
    tag: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    include_explicit: Annotated[bool, Query()] = True,
    include_semantic: Annotated[bool, Query()] = True,
    include_group_edges: Annotated[bool, Query()] = False,
) -> KnowledgeGraphResponse:
    """Return the filtered hybrid knowledge graph with explicit and semantic edges."""
    graph = use_case.execute(
        semantic_threshold=semantic_threshold,
        group_filter=group,
        tag_filter=tag,
        search_query=search,
        include_explicit=include_explicit,
        include_semantic=include_semantic,
        include_group_edges=include_group_edges,
    )
    return KnowledgeGraphResponse.from_domain(graph)


@router.post("/rebuild", response_model=RebuildGraphResponse)
def rebuild_semantic_graph(
    use_case: Annotated[
        RebuildSemanticGraphCacheUseCase,
        Depends(get_rebuild_semantic_graph_cache_use_case),
    ],
) -> RebuildGraphResponse:
    """Recompute document centroids and refresh the cached semantic similarity edges."""
    result = use_case.execute()
    return RebuildGraphResponse.from_domain(result)
