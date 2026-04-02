import asyncio
import logging
from typing import Any, cast
from uuid import UUID

from app.services.rag import generate_answer, retrieve_context
from app.services.rag_nodes import (
    generate_node,
    grade_documents_node,
    retrieve_node,
    rewrite_question_node,
    transform_query_node,
)
from app.services.rag_state import AttemptTrace, RAGState
from app.services.rerank import RerankProvider

logger = logging.getLogger(__name__)


def should_continue(state: RAGState) -> str:
    if state.get("is_relevant", False):
        return "generate"
    if state.get("attempt_count", 0) >= state.get("max_attempts", 2):
        return "generate"
    return "transform_query"


async def run_multi_turn_rag(
    db,
    query: str,
    chat_history: list[dict[str, str]],
    exhibit_id: UUID | None = None,
    max_attempts: int = 2,
    rerank_provider: RerankProvider | None = None,
    rerank_model: str | None = None,
    rerank_top_n: int | None = None,
) -> dict[str, Any]:
    initial_state: RAGState = {
        "original_query": query,
        "chat_history": chat_history,
        "current_query": query,
        "retrieved_docs": [],
        "rerank_scores": [],
        "is_relevant": False,
        "relevance_score": 0.0,
        "grade_reason": "",
        "rewritten_queries": [],
        "transform_type": "",
        "attempt_count": 0,
        "max_attempts": max_attempts,
        "final_answer": "",
        "trace": {},
        "attempts": [],
    }

    try:
        result = await asyncio.wait_for(
            _run_graph_with_db(
                initial_state,
                db=db,
                exhibit_id=exhibit_id,
                rerank_provider=rerank_provider,
                rerank_model=rerank_model,
                rerank_top_n=rerank_top_n,
            ),
            timeout=60,
        )
    except TimeoutError:
        logger.warning("multi_turn_rag_timeout")
        return await _fallback_single_retrieve(db, query, exhibit_id)
    except Exception as e:
        logger.exception("multi_turn_rag_failed", extra={"error": str(e)})
        return await _fallback_single_retrieve(db, query, exhibit_id)

    return result


def _record_attempt(state: dict[str, Any], rewrite_info: dict[str, Any]) -> AttemptTrace:
    return {
        "attempt": state.get("attempt_count", 1),
        "query": state.get("current_query", ""),
        "original_query": state.get("original_query", ""),
        "rewritten_query": rewrite_info.get("rewritten"),
        "transform_type": state.get("transform_type") or None,
        "retrieved_count": len(state.get("retrieved_docs", [])),
        "relevance_score": state.get("relevance_score", 0.0),
        "is_relevant": state.get("is_relevant", False),
        "grade_reason": state.get("grade_reason", ""),
    }


async def _run_graph_with_db(
    initial_state: RAGState,
    db,
    exhibit_id: UUID | None,
    rerank_provider: RerankProvider | None,
    rerank_model: str | None,
    rerank_top_n: int | None,
) -> dict[str, Any]:
    state: dict[str, Any] = dict(initial_state)

    rewrite_result = await rewrite_question_node(cast(RAGState, state))
    state.update(rewrite_result)
    rewrite_info = rewrite_result.get("trace", {}).get("rewrite", {})

    max_attempts = state.get("max_attempts", 2)
    for attempt in range(max_attempts):
        state["attempt_count"] = attempt + 1

        state.update(
            await retrieve_node(
                cast(RAGState, state),
                db=db,
                exhibit_id=exhibit_id,
                rerank_provider=rerank_provider,
                rerank_model=rerank_model,
                rerank_top_n=rerank_top_n,
            )
        )

        state.update(await grade_documents_node(cast(RAGState, state)))

        attempts = state.get("attempts", [])
        attempts.append(_record_attempt(state, rewrite_info if attempt == 0 else {}))
        state["attempts"] = attempts

        if state.get("is_relevant", False):
            break

        if attempt < max_attempts - 1:
            transform_result = await transform_query_node(cast(RAGState, state))
            state.update(transform_result)

    state.update(await generate_node(cast(RAGState, state)))

    return {
        "answer": state.get("final_answer", ""),
        "attempts_used": state.get("attempt_count", 1),
        "relevance_score": state.get("relevance_score", 0.0),
        "trace": state.get("trace", {}),
        "attempts": state.get("attempts", []),
    }


async def _fallback_single_retrieve(
    db,
    query: str,
    exhibit_id: UUID | None,
) -> dict[str, Any]:
    try:
        contexts = await retrieve_context(db, query, exhibit_id)
        answer = await generate_answer(query, contexts)
    except Exception as e:
        logger.exception("fallback_failed", extra={"error": str(e)})
        answer = "抱歉，系统暂时不可用。"

    return {
        "answer": answer,
        "attempts_used": 1,
        "relevance_score": 0.0,
        "trace": {"fallback": True},
    }
