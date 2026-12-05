"""PostgreSQL adapter implementing DocumentVectorReadPort and SemanticEdgeCachePort."""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from rag_brain.domain.entities.graph import EdgeKind, GraphEdge
from rag_brain.infrastructure.db.models import DocumentChunkModel, GraphSemanticEdgeModel


def _parse_embedding_vector(raw_value: Any) -> tuple[float, ...]:
    """Safely coerce a pgvector value (list, numpy ndarray, or text literal) to tuple[float]."""
    if raw_value is None:
        return ()

    if isinstance(raw_value, str):
        cleaned = raw_value.strip()
        if cleaned.startswith("[") and cleaned.endswith("]"):
            cleaned = cleaned[1:-1].strip()
        if not cleaned:
            return ()
        return tuple(float(part.strip()) for part in cleaned.split(",") if part.strip())

    to_list = getattr(raw_value, "tolist", None)
    if callable(to_list):
        raw_value = to_list()

    if isinstance(raw_value, Iterable):
        return tuple(float(val) for val in raw_value)

    return ()


class PostgresGraphRepository:
    """PostgreSQL adapter for reading chunk vectors and persisting cached semantic edges."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def list_document_chunk_embeddings(self) -> dict[str, list[tuple[float, ...]]]:
        """Read all stored chunk embeddings grouped by document_id."""
        stmt = select(
            DocumentChunkModel.document_id,
            DocumentChunkModel.embedding,
        ).order_by(DocumentChunkModel.document_id.asc(), DocumentChunkModel.chunk_index.asc())

        grouped: dict[str, list[tuple[float, ...]]] = defaultdict(list)
        with self._session_factory() as session:
            rows = session.execute(stmt).all()
            for document_id, raw_embedding in rows:
                vector = _parse_embedding_vector(raw_embedding)
                if vector:
                    grouped[str(document_id)].append(vector)

        return dict(grouped)

    def replace_semantic_edges(self, edges: Sequence[GraphEdge]) -> int:
        """Atomically replace all rows in graph_semantic_edges with deduplicated semantic edges."""
        now = datetime.now(UTC)
        deduped: dict[tuple[str, str], float] = {}
        for edge in edges:
            if edge.source_id == edge.target_id:
                continue
            pair = (
                (edge.source_id, edge.target_id)
                if edge.source_id < edge.target_id
                else (edge.target_id, edge.source_id)
            )
            weight = float(edge.weight)
            if pair not in deduped or weight > deduped[pair]:
                deduped[pair] = weight

        with self._session_factory() as session:
            try:
                session.execute(delete(GraphSemanticEdgeModel))
                for (source_id, target_id), similarity in deduped.items():
                    session.add(
                        GraphSemanticEdgeModel(
                            id=str(uuid.uuid4()),
                            source_document_id=source_id,
                            target_document_id=target_id,
                            similarity=similarity,
                            computed_at=now,
                        )
                    )
                session.commit()
                return len(deduped)
            except Exception:
                session.rollback()
                raise

    def list_semantic_edges(self, *, min_similarity: float) -> list[GraphEdge]:
        """Return cached semantic edges whose similarity is >= min_similarity."""
        stmt = (
            select(GraphSemanticEdgeModel)
            .where(GraphSemanticEdgeModel.similarity >= min_similarity)
            .order_by(
                GraphSemanticEdgeModel.similarity.desc(),
                GraphSemanticEdgeModel.source_document_id.asc(),
                GraphSemanticEdgeModel.target_document_id.asc(),
            )
        )
        with self._session_factory() as session:
            rows = session.execute(stmt).scalars().all()
            return [
                GraphEdge(
                    source_id=row.source_document_id,
                    target_id=row.target_document_id,
                    kind=EdgeKind.SEMANTIC,
                    weight=round(float(row.similarity), 4),
                    label=f"{round(float(row.similarity) * 100)}% similar",
                    is_semantic=True,
                )
                for row in rows
            ]
