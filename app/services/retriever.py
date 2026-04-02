from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.services.dense_retrieval import dense_retrieve
from app.services.fusion import rrf_fuse
from app.services.rerank import NoopReranker, Reranker, RerankProvider, create_reranker
from app.services.retrieval_types import RetrievalCandidate
from app.services.sparse_retrieval import sparse_retrieve

settings = get_settings()
logger = logging.getLogger(__name__)


async def _rollback_if_in_transaction(db: AsyncSession) -> None:
    rollback = getattr(db, "rollback", None)
    if not callable(rollback):
        return

    try:
        await rollback()
    except Exception as exc:
        logger.warning("hybrid_retrieve_rollback_failed", extra={"error": str(exc)})


def _as_dense_candidates(hits: list[Any]) -> list[RetrievalCandidate]:
    candidates: list[RetrievalCandidate] = []
    for index, hit in enumerate(hits, start=1):
        document_id = getattr(hit, "document_id", None)
        score = getattr(hit, "score", 0.0)
        if document_id is None:
            continue
        candidates.append(
            RetrievalCandidate(
                document_id=str(document_id),
                source="dense",
                rank=index,
                score=float(score),
                content=str(getattr(hit, "content", "")),
                level=2,
            )
        )
    return candidates


def _as_sparse_candidates(hits: list[Any]) -> list[RetrievalCandidate]:
    candidates: list[RetrievalCandidate] = []
    for index, hit in enumerate(hits, start=1):
        document_id = getattr(hit, "document_id", None)
        score = getattr(hit, "score", 0.0)
        if document_id is None:
            continue
        candidates.append(
            RetrievalCandidate(
                document_id=str(document_id),
                source="sparse",
                rank=index,
                score=float(score),
                content=str(getattr(hit, "content", "")),
                parent_id=getattr(hit, "parent_id", None),
                level=int(getattr(hit, "level", 2)),
            )
        )
    return candidates


async def retrieve_candidates(
    db: AsyncSession,
    query: str,
    exhibit_id: UUID | None,
    reranker: Reranker | None = None,
    rerank_provider: RerankProvider | None = None,
    rerank_model: str | None = None,
    rerank_top_n: int | None = None,
    rerank_timeout_ms: int | None = None,
) -> list[RetrievalCandidate]:
    total_start = time.perf_counter()

    dense_start = time.perf_counter()
    sparse_start = dense_start

    dense_task = dense_retrieve(
        query=query,
        exhibit_id=str(exhibit_id) if exhibit_id else None,
        top_k=settings.rag_dense_top_k,
    )
    sparse_task = sparse_retrieve(
        db=db,
        query=query,
        exhibit_id=str(exhibit_id) if exhibit_id else None,
        top_k=settings.rag_sparse_top_k,
    )
    dense_result, sparse_result = await asyncio.gather(dense_task, sparse_task, return_exceptions=True)

    dense_ms = int((time.perf_counter() - dense_start) * 1000)
    sparse_ms = int((time.perf_counter() - sparse_start) * 1000)

    dense_candidates: list[RetrievalCandidate] = []
    sparse_candidates: list[RetrievalCandidate] = []

    if not isinstance(dense_result, Exception):
        dense_candidates = _as_dense_candidates(dense_result)
    else:
        logger.warning("hybrid_retrieve_dense_failed", extra={"error": str(dense_result)})
        await _rollback_if_in_transaction(db)

    if not isinstance(sparse_result, Exception):
        sparse_candidates = _as_sparse_candidates(sparse_result)
    else:
        logger.warning("hybrid_retrieve_sparse_failed", extra={"error": str(sparse_result)})
        await _rollback_if_in_transaction(db)

    rrf_start = time.perf_counter()
    fused = rrf_fuse(dense_candidates, sparse_candidates, k=60)[: settings.rag_fusion_top_k]
    rrf_ms = int((time.perf_counter() - rrf_start) * 1000)

    rerank_start = time.perf_counter()
    selected_provider = rerank_provider or settings.rerank_provider
    effective_top_n = rerank_top_n if rerank_top_n is not None else settings.rag_rerank_top_n
    try:
        current_reranker = reranker or create_reranker(
            settings,
            provider=rerank_provider,
            model_override=rerank_model,
            timeout_ms_override=rerank_timeout_ms,
        )
        reranked = await asyncio.to_thread(
            current_reranker.rerank,
            query,
            fused,
            effective_top_n,
        )
    except Exception as exc:
        logger.warning(
            "hybrid_retrieve_rerank_failed",
            extra={"error": str(exc), "rerank_provider": selected_provider},
        )
        reranked = await asyncio.to_thread(
            NoopReranker().rerank,
            query,
            fused,
            effective_top_n,
        )
    rerank_ms = int((time.perf_counter() - rerank_start) * 1000)

    total_ms = int((time.perf_counter() - total_start) * 1000)
    metrics = {
        "dense_ms": dense_ms,
        "sparse_ms": sparse_ms,
        "rrf_ms": rrf_ms,
        "rerank_ms": rerank_ms,
        "total_ms": total_ms,
        "dense_hit": len(dense_candidates),
        "sparse_hit": len(sparse_candidates),
        "rrf_size": len(fused),
        "rerank_in": len(fused),
        "rerank_out": len(reranked),
        "query_hash": hashlib.sha1(query.encode("utf-8")).hexdigest()[:12],
        "exhibit_id": str(exhibit_id) if exhibit_id else "",
        "rerank_provider": selected_provider,
    }

    logger.info("hybrid_retrieval", extra=metrics)

    return reranked


def build_retrieval_trace(
    dense_candidates: list[RetrievalCandidate],
    sparse_candidates: list[RetrievalCandidate],
    rrf_candidates: list[RetrievalCandidate],
    rerank_candidates: list[RetrievalCandidate],
) -> dict[str, list[dict[str, Any]]]:
    def _serialize(candidates: list[RetrievalCandidate], use_rrf_score: bool = False) -> list[dict[str, Any]]:
        return [
            {
                "document_id": candidate.document_id,
                "rank": candidate.rank,
                "score": float(candidate.rrf_score if use_rrf_score else candidate.score),
                "source": candidate.source,
                "content": candidate.content or None,
            }
            for candidate in candidates
        ]

    return {
        "dense": _serialize(dense_candidates),
        "sparse": _serialize(sparse_candidates),
        "rrf": _serialize(rrf_candidates, use_rrf_score=True),
        "rerank": _serialize(rerank_candidates),
        "final_context": _serialize(rerank_candidates),
    }


async def retrieve_candidates_with_trace(
    db: AsyncSession,
    query: str,
    exhibit_id: UUID | None,
    reranker: Reranker | None = None,
    rerank_provider: RerankProvider | None = None,
    rerank_model: str | None = None,
    rerank_top_n: int | None = None,
    rerank_timeout_ms: int | None = None,
) -> tuple[list[RetrievalCandidate], dict[str, list[dict[str, Any]]]]:
    dense_task = dense_retrieve(
        query=query,
        exhibit_id=str(exhibit_id) if exhibit_id else None,
        top_k=settings.rag_dense_top_k,
    )
    sparse_task = sparse_retrieve(
        db=db,
        query=query,
        exhibit_id=str(exhibit_id) if exhibit_id else None,
        top_k=settings.rag_sparse_top_k,
    )
    dense_result, sparse_result = await asyncio.gather(dense_task, sparse_task, return_exceptions=True)

    dense_candidates: list[RetrievalCandidate] = []
    sparse_candidates: list[RetrievalCandidate] = []
    if not isinstance(dense_result, Exception):
        dense_candidates = _as_dense_candidates(dense_result)
    else:
        logger.warning("hybrid_retrieve_dense_failed", extra={"error": str(dense_result)})
        await _rollback_if_in_transaction(db)
    if not isinstance(sparse_result, Exception):
        sparse_candidates = _as_sparse_candidates(sparse_result)
    else:
        logger.warning("hybrid_retrieve_sparse_failed", extra={"error": str(sparse_result)})
        await _rollback_if_in_transaction(db)

    fused = rrf_fuse(dense_candidates, sparse_candidates, k=60)[: settings.rag_fusion_top_k]

    selected_provider = rerank_provider or settings.rerank_provider
    effective_top_n = rerank_top_n if rerank_top_n is not None else settings.rag_rerank_top_n
    try:
        current_reranker = reranker or create_reranker(
            settings,
            provider=rerank_provider,
            model_override=rerank_model,
            timeout_ms_override=rerank_timeout_ms,
        )
        reranked = await asyncio.to_thread(
            current_reranker.rerank,
            query,
            fused,
            effective_top_n,
        )
    except Exception as exc:
        logger.warning(
            "hybrid_retrieve_rerank_failed",
            extra={"error": str(exc), "rerank_provider": selected_provider},
        )
        reranked = await asyncio.to_thread(
            NoopReranker().rerank,
            query,
            fused,
            effective_top_n,
        )

    trace = build_retrieval_trace(
        dense_candidates=dense_candidates,
        sparse_candidates=sparse_candidates,
        rrf_candidates=fused,
        rerank_candidates=reranked,
    )
    return reranked, trace
