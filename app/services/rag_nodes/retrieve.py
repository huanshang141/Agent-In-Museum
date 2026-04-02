import logging
from typing import Any
from uuid import UUID

from app.services.rag_state import RAGState
from app.services.rerank import RerankProvider
from app.services.retriever import retrieve_candidates

logger = logging.getLogger(__name__)


async def retrieve_node(
    state: RAGState,
    db,
    exhibit_id: UUID | None = None,
    rerank_provider: RerankProvider | None = None,
    rerank_model: str | None = None,
    rerank_top_n: int | None = None,
) -> dict[str, Any]:
    query = state["current_query"]
    original_query = state.get("original_query", "")
    attempt = state.get("attempt_count", 0)
    logger.info("retrieve_node_started", extra={"query": query, "original_query": original_query, "attempt": attempt})

    try:
        candidates = await retrieve_candidates(
            db=db,
            query=query,
            exhibit_id=exhibit_id,
            rerank_provider=rerank_provider,
            rerank_model=rerank_model,
            rerank_top_n=rerank_top_n,
        )
    except Exception as e:
        logger.warning("retrieve_failed", extra={"error": str(e), "query": query})
        candidates = []

    scores = [c.score for c in candidates] if candidates else []

    return {
        "retrieved_docs": candidates,
        "rerank_scores": scores,
        "attempt_count": attempt + 1,
    }
