"""PostgreSQL adapter implementing ChunkRepositoryPort and HybridSearchPort.

Uses pgvector cosine distance (`<=>`) and PostgreSQL full-text search
(`tsvector` + `to_tsquery('simple', ...)` + `ts_rank`, with more weight on section titles).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session, sessionmaker

from rag_brain.domain.entities.chunk import DocumentChunk, SearchHit
from rag_brain.domain.services.search_terms import extract_search_terms
from rag_brain.infrastructure.db.models import DocumentChunkModel


def _format_vector_literal(values: Sequence[float]) -> str:
    return "[" + ",".join(f"{float(v):.8f}" for v in values) + "]"


class PostgresChunkRepository:
    """Unified PostgreSQL adapter for chunk storage, vector search, and lexical search."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def replace_document_chunks(
        self,
        document_id: str,
        chunks: Sequence[DocumentChunk],
    ) -> int:
        with self._session_factory() as session:
            try:
                session.execute(
                    delete(DocumentChunkModel).where(DocumentChunkModel.document_id == document_id)
                )
                for chunk in chunks:
                    session.add(
                        DocumentChunkModel(
                            id=chunk.id,
                            document_id=chunk.document_id,
                            chunk_index=chunk.chunk_index,
                            section_title=chunk.section_title,
                            content=chunk.content,
                            token_estimate=chunk.token_estimate,
                            embedding_model=chunk.embedding_model,
                            embedding_dimensions=chunk.embedding_dimensions,
                            embedding=list(chunk.embedding),
                        )
                    )
                session.commit()
                return len(chunks)
            except Exception:
                session.rollback()
                raise

    def delete_document_chunks(self, document_id: str) -> None:
        with self._session_factory() as session:
            try:
                session.execute(
                    delete(DocumentChunkModel).where(DocumentChunkModel.document_id == document_id)
                )
                session.commit()
            except Exception:
                session.rollback()
                raise

    def delete_all_chunks(self) -> int:
        with self._session_factory() as session:
            try:
                result = session.execute(delete(DocumentChunkModel))
                session.commit()
                return int(result.rowcount or 0)
            except Exception:
                session.rollback()
                raise

    def get_active_embedding_metadata(self) -> tuple[str, int] | None:
        with self._session_factory() as session:
            stmt = select(
                DocumentChunkModel.embedding_model,
                DocumentChunkModel.embedding_dimensions,
            ).limit(1)
            row = session.execute(stmt).first()
            if row is None:
                return None
            return (str(row[0]), int(row[1]))

    def search_vector(
        self,
        query_embedding: Sequence[float],
        *,
        top_k: int,
        group_name: str | None = None,
        document_ids: Sequence[str] | None = None,
    ) -> list[SearchHit]:
        if top_k <= 0 or not query_embedding:
            return []

        filters = ["c.embedding_dimensions = :query_dims"]
        params: dict[str, Any] = {
            "vec": _format_vector_literal(query_embedding),
            "query_dims": len(query_embedding),
            "top_k": top_k,
        }
        if group_name:
            filters.append("d.group_name = :group_name")
            params["group_name"] = group_name
        if document_ids:
            filters.append("d.id = ANY(:document_ids)")
            params["document_ids"] = list(document_ids)

        where_clause = " AND ".join(filters)
        sql = text(
            f"""
            SELECT
                c.id AS chunk_id,
                c.document_id,
                d.title AS document_title,
                d.group_name,
                d.file_path,
                c.section_title,
                c.content,
                (1.0 - (c.embedding <=> CAST(:vec AS vector))) AS score
            FROM document_chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE {where_clause}
            ORDER BY c.embedding <=> CAST(:vec AS vector) ASC
            LIMIT :top_k
            """
        )

        with self._session_factory() as session:
            rows = session.execute(sql, params).mappings().all()
            return [
                SearchHit(
                    chunk_id=str(row["chunk_id"]),
                    document_id=str(row["document_id"]),
                    document_title=str(row["document_title"]),
                    group_name=str(row["group_name"]),
                    file_path=str(row["file_path"]),
                    section_title=str(row["section_title"]),
                    content=str(row["content"]),
                    score=float(row["score"]),
                )
                for row in rows
            ]

    def search_lexical(
        self,
        query_text: str,
        *,
        top_k: int,
        group_name: str | None = None,
        document_ids: Sequence[str] | None = None,
    ) -> list[SearchHit]:
        terms = extract_search_terms(query_text)
        if top_k <= 0 or not terms:
            return []

        extra_filters: list[str] = []
        params: dict[str, Any] = {"top_k": top_k, "q": " | ".join(terms)}
        if group_name:
            extra_filters.append("d.group_name = :group_name")
            params["group_name"] = group_name
        if document_ids:
            extra_filters.append("d.id = ANY(:document_ids)")
            params["document_ids"] = list(document_ids)

        extra_where = (" AND " + " AND ".join(extra_filters)) if extra_filters else ""

        # The generated column finds the rows through its index; the weights only order them.
        sql = text(
            f"""
            SELECT
                c.id AS chunk_id,
                c.document_id,
                d.title AS document_title,
                d.group_name,
                d.file_path,
                c.section_title,
                c.content,
                ts_rank(
                    setweight(to_tsvector('simple', c.section_title), 'A')
                        || setweight(to_tsvector('simple', c.content), 'D'),
                    to_tsquery('simple', :q)
                ) AS score
            FROM document_chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE c.content_tsv @@ to_tsquery('simple', :q){extra_where}
            ORDER BY score DESC, c.id
            LIMIT :top_k
            """
        )

        with self._session_factory() as session:
            rows = session.execute(sql, params).mappings().all()
            return [
                SearchHit(
                    chunk_id=str(row["chunk_id"]),
                    document_id=str(row["document_id"]),
                    document_title=str(row["document_title"]),
                    group_name=str(row["group_name"]),
                    file_path=str(row["file_path"]),
                    section_title=str(row["section_title"]),
                    content=str(row["content"]),
                    score=float(row["score"]),
                )
                for row in rows
            ]
