"""
A.B.S.O.L.U.T.E. — Vector Knowledge Base API Routes

Provides CRUD operations and semantic search for the knowledge base.
Integrates with pgvector for fast cosine similarity search.

Endpoints:
  POST   /api/v1/kb/add          - Add knowledge entry (auto-embedding)
  POST   /api/v1/kb/search       - Semantic search with filters
  POST   /api/v1/kb/bulk-add     - Bulk add entries (batch embedding)
  GET    /api/v1/kb/{id}         - Get single entry
  PUT    /api/v1/kb/{id}         - Update entry (re-embed if content changed)
  DELETE /api/v1/kb/{id}         - Delete entry
  GET    /api/v1/kb/stats        - Knowledge base statistics

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: April 30, 2026
"""

import logging
import time
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from core.embedding_service import get_embedding_service
from api.db.database import get_db_context

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Request/Response Models ──────────────────────────────────────────────────

class KBAddRequest(BaseModel):
    title: str = Field(..., max_length=500,
                       description="Title of knowledge entry")
    content: str = Field(..., min_length=10,
                         description="Full text content for embedding")
    content_type: str = Field(...,
                              description="training_result|report|analytics|insight|error_log")
    source_id: Optional[int] = Field(
        None, description="Foreign key to ai_training_jobs.id")
    metadata: Optional[dict] = Field(
        None, description="Additional context, tags, model info")
    tags: Optional[List[str]] = Field(None, description="Searchable tags")


class KBAddResponse(BaseModel):
    success: bool
    id: int
    embedding_generated: bool
    execution_time_ms: float


class KBSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Search query text")
    top_k: int = Field(
        10, ge=1, le=100, description="Number of results to return")
    content_type: Optional[str] = Field(
        None, description="Filter by content type")
    tags: Optional[List[str]] = Field(
        None, description="Filter by tags (OR logic)")
    date_from: Optional[datetime] = Field(
        None, description="Filter by created_at >= date_from")
    date_to: Optional[datetime] = Field(
        None, description="Filter by created_at <= date_to")


class KBSearchResult(BaseModel):
    id: int
    title: str
    content: str
    content_type: str
    source_id: Optional[int]
    metadata: Optional[dict]
    tags: Optional[List[str]]
    created_at: datetime
    similarity: float


class KBSearchResponse(BaseModel):
    results: List[KBSearchResult]
    total: int
    query: str
    execution_time_ms: float


class KBStatsResponse(BaseModel):
    total_entries: int
    entries_by_type: dict
    total_tags: int
    unique_tags: List[str]
    date_range: dict
    avg_embedding_dimension: int


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.post("/kb/add", response_model=KBAddResponse)
async def add_knowledge(request: Request, body: KBAddRequest):
    """
    Add knowledge entry to database with automatic embedding generation.

    The embedding is generated using sentence-transformers (all-mpnet-base-v2)
    and stored in PostgreSQL pgvector column for semantic search.
    """
    start = time.perf_counter()

    try:
        # Generate embedding
        embedding_service = get_embedding_service()
        embedding = embedding_service.embed_text(body.content)

        # Insert into PostgreSQL
        async with get_db_context() as session:
            result = await session.execute(text("""
                INSERT INTO knowledge_base (
                    title, content, embedding, content_type,
                    source_id, metadata, tags
                ) VALUES (
                    :title, :content, :embedding, :content_type,
                    :source_id, :metadata, :tags
                )
                RETURNING id
            """), {
                'title': body.title,
                'content': body.content,
                'embedding': embedding,
                'content_type': body.content_type,
                'source_id': body.source_id,
                'metadata': body.metadata,
                'tags': body.tags
            })

            kb_id = result.scalar()
            await session.commit()

        execution_time = (time.perf_counter() - start) * 1000

        return KBAddResponse(
            success=True,
            id=kb_id,
            embedding_generated=True,
            execution_time_ms=execution_time
        )

    except Exception as e:
        logger.error(f"Failed to add knowledge entry: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/kb/search", response_model=KBSearchResponse)
async def search_knowledge(request: Request, body: KBSearchRequest):
    """
    Semantic search using cosine similarity on embeddings.

    Uses HNSW index for fast approximate nearest neighbor search.
    Supports filtering by content_type, tags, and date range.
    """
    start = time.perf_counter()

    try:
        # Generate query embedding
        embedding_service = get_embedding_service()
        query_embedding = embedding_service.embed_text(body.query)

        # SQL with cosine similarity + filters
        async with get_db_context() as session:
            result = await session.execute(text("""
                SELECT 
                    id, title, content, content_type, source_id,
                    metadata, tags, created_at,
                    1 - (embedding <=> :query_embedding) as similarity
                FROM knowledge_base
                WHERE 
                    (:content_type IS NULL OR content_type = :content_type)
                    AND (:date_from IS NULL OR created_at >= :date_from)
                    AND (:date_to IS NULL OR created_at <= :date_to)
                    AND (:tags IS NULL OR tags && :tags::text[])
                ORDER BY embedding <=> :query_embedding
                LIMIT :top_k
            """), {
                'query_embedding': query_embedding,
                'content_type': body.content_type,
                'top_k': body.top_k,
                'date_from': body.date_from,
                'date_to': body.date_to,
                'tags': body.tags
            })

            rows = result.fetchall()

            results = [
                KBSearchResult(
                    id=row[0],
                    title=row[1],
                    content=row[2],
                    content_type=row[3],
                    source_id=row[4],
                    metadata=row[5],
                    tags=row[6],
                    created_at=row[7],
                    similarity=float(row[8])
                )
                for row in rows
            ]

        execution_time = (time.perf_counter() - start) * 1000

        return KBSearchResponse(
            results=results,
            total=len(results),
            query=body.query,
            execution_time_ms=execution_time
        )

    except Exception as e:
        logger.error(f"Failed to search knowledge base: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/kb/bulk-add")
async def bulk_add_knowledge(request: Request, entries: List[KBAddRequest]):
    """
    Add multiple knowledge entries with batch embedding generation.

    More efficient than individual calls for large datasets.
    """
    start = time.perf_counter()

    try:
        # Generate embeddings in batch
        embedding_service = get_embedding_service()
        contents = [entry.content for entry in entries]
        embeddings = embedding_service.embed_batch(contents)

        # Insert all entries
        inserted_ids = []
        async with get_db_context() as session:
            for i, entry in enumerate(entries):
                result = await session.execute(text("""
                    INSERT INTO knowledge_base (
                        title, content, embedding, content_type,
                        source_id, metadata, tags
                    ) VALUES (
                        :title, :content, :embedding, :content_type,
                        :source_id, :metadata, :tags
                    )
                    RETURNING id
                """), {
                    'title': entry.title,
                    'content': entry.content,
                    'embedding': embeddings[i],
                    'content_type': entry.content_type,
                    'source_id': entry.source_id,
                    'metadata': entry.metadata,
                    'tags': entry.tags
                })

                inserted_ids.append(result.scalar())

            await session.commit()

        execution_time = (time.perf_counter() - start) * 1000

        return {
            "success": True,
            "inserted": len(inserted_ids),
            "ids": inserted_ids,
            "execution_time_ms": execution_time
        }

    except Exception as e:
        logger.error(f"Failed to bulk add knowledge entries: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/kb/stats", response_model=KBStatsResponse)
async def get_knowledge_stats_early():
    """Get knowledge base statistics."""
    return await get_knowledge_stats()


@router.get("/kb/{kb_id}")
async def get_knowledge_entry(kb_id: int):
    """Get single knowledge base entry by ID."""
    try:
        async with get_db_context() as session:
            result = await session.execute(text("""
                SELECT 
                    id, title, content, content_type, source_id,
                    metadata, tags, created_at
                FROM knowledge_base
                WHERE id = :kb_id
            """), {'kb_id': kb_id})

            row = result.fetchone()

            if not row:
                raise HTTPException(
                    status_code=404, detail=f"Запис бази знань {kb_id} не знайдено")

            return {
                "id": row[0],
                "title": row[1],
                "content": row[2],
                "content_type": row[3],
                "source_id": row[4],
                "metadata": row[5],
                "tags": row[6],
                "created_at": row[7]
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get knowledge entry: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/kb/{kb_id}")
async def update_knowledge_entry(kb_id: int, request: Request, body: KBAddRequest):
    """
    Update knowledge entry.

    If content changed, automatically re-generates embedding.
    """
    start = time.perf_counter()

    try:
        # Check if entry exists
        async with get_db_context() as session:
            result = await session.execute(text("""
                SELECT content FROM knowledge_base WHERE id = :kb_id
            """), {'kb_id': kb_id})

            existing = result.fetchone()
            if not existing:
                raise HTTPException(
                    status_code=404, detail=f"Запис бази знань {kb_id} не знайдено")

            # Re-generate embedding if content changed
            embedding = None
            if existing[0] != body.content:
                embedding_service = get_embedding_service()
                embedding = embedding_service.embed_text(body.content)

            # Update entry
            if embedding:
                await session.execute(text("""
                    UPDATE knowledge_base
                    SET title = :title, content = :content, embedding = :embedding,
                        content_type = :content_type, source_id = :source_id,
                        metadata = :metadata, tags = :tags
                    WHERE id = :kb_id
                """), {
                    'title': body.title,
                    'content': body.content,
                    'embedding': embedding,
                    'content_type': body.content_type,
                    'source_id': body.source_id,
                    'metadata': body.metadata,
                    'tags': body.tags,
                    'kb_id': kb_id
                })
            else:
                await session.execute(text("""
                    UPDATE knowledge_base
                    SET title = :title, content_type = :content_type,
                        source_id = :source_id, metadata = :metadata, tags = :tags
                    WHERE id = :kb_id
                """), {
                    'title': body.title,
                    'content_type': body.content_type,
                    'source_id': body.source_id,
                    'metadata': body.metadata,
                    'tags': body.tags,
                    'kb_id': kb_id
                })

            await session.commit()

        execution_time = (time.perf_counter() - start) * 1000

        return {
            "success": True,
            "id": kb_id,
            "embedding_regenerated": embedding is not None,
            "execution_time_ms": execution_time
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update knowledge entry: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/kb/{kb_id}")
async def delete_knowledge_entry(kb_id: int):
    """Delete knowledge base entry."""
    try:
        async with get_db_context() as session:
            result = await session.execute(text("""
                DELETE FROM knowledge_base WHERE id = :kb_id
            """), {'kb_id': kb_id})

            await session.commit()

            if result.rowcount == 0:
                raise HTTPException(
                    status_code=404, detail=f"Запис бази знань {kb_id} не знайдено")

        return {
            "success": True,
            "deleted_id": kb_id
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete knowledge entry: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/kb/stats", response_model=KBStatsResponse)
async def get_knowledge_stats():
    """Get knowledge base statistics."""
    try:
        async with get_db_context() as session:
            # Total entries
            result = await session.execute(text("SELECT COUNT(*) FROM knowledge_base"))
            total_entries = result.scalar()

            # Entries by type
            result = await session.execute(text("""
                SELECT content_type, COUNT(*) as count
                FROM knowledge_base
                GROUP BY content_type
            """))
            entries_by_type = {row[0]: row[1] for row in result.fetchall()}

            # Unique tags
            result = await session.execute(text("""
                SELECT COUNT(DISTINCT tag) as total_tags,
                       array_agg(DISTINCT tag) as unique_tags
                FROM knowledge_base,
                     unnest(tags) as tag
            """))
            row = result.fetchone()
            total_tags = row[0] or 0
            unique_tags = row[1] or []

            # Date range
            result = await session.execute(text("""
                SELECT 
                    MIN(created_at) as earliest,
                    MAX(created_at) as latest
                FROM knowledge_base
            """))
            row = result.fetchone()
            date_range = {
                "earliest": row[0],
                "latest": row[1]
            }

            return KBStatsResponse(
                total_entries=total_entries,
                entries_by_type=entries_by_type,
                total_tags=total_tags,
                unique_tags=unique_tags[:100],  # Limit to first 100
                date_range=date_range,
                avg_embedding_dimension=768
            )

    except Exception as e:
        logger.error(f"Failed to get knowledge stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))
