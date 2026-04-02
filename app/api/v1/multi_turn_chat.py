import logging
import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.core.deps import CurrentUser, DBSession
from app.models.chat import ChatMessage, ChatSession
from app.schemas.multi_turn_chat import MultiTurnChatRequest, MultiTurnChatResponse, RetrievalTraceItem
from app.services.multi_turn_rag import run_multi_turn_rag

router = APIRouter(prefix="/multi-turn-chat", tags=["multi-turn-chat"])
logger = logging.getLogger(__name__)


async def _get_owned_session(db: DBSession, user_id: uuid.UUID, session_id: uuid.UUID) -> ChatSession | None:
    result = await db.execute(select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == user_id))
    return result.scalar_one_or_none()


async def _get_session_history(db: DBSession, session_id: uuid.UUID, limit: int = 10) -> list[dict[str, str]]:
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.desc())
        .limit(limit)
    )
    messages = list(reversed(result.scalars().all()))
    return [{"role": msg.role, "content": msg.content} for msg in messages]


@router.post("/ask", response_model=MultiTurnChatResponse, status_code=status.HTTP_200_OK)
async def ask_multi_turn_chat(
    request: MultiTurnChatRequest,
    db: DBSession,
    current_user: CurrentUser,
):
    session = await _get_owned_session(db, current_user.id, request.session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    history = await _get_session_history(db, session.id)

    user_message = ChatMessage(session_id=session.id, role="user", content=request.message)
    db.add(user_message)
    await db.commit()

    try:
        result = await run_multi_turn_rag(
            db=db,
            query=request.message,
            chat_history=history,
            exhibit_id=session.exhibit_id,
            max_attempts=request.max_attempts,
            rerank_provider=request.rerank_provider,
            rerank_model=request.rerank_model,
            rerank_top_n=request.rerank_top_n,
        )

        assistant_message = ChatMessage(session_id=session.id, role="assistant", content=result["answer"])
        db.add(assistant_message)
        await db.commit()
    except Exception as exc:
        logger.exception("multi_turn_chat_failed", extra={"session_id": str(session.id)})
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to generate answer") from exc

    trace_data = result.get("trace", {})
    rewrite_info = trace_data.get("rewrite", {})
    attempts_data = result.get("attempts", [])

    if attempts_data:
        trace_items = [
            RetrievalTraceItem(
                attempt=attempt.get("attempt", idx + 1),
                query=attempt.get("query", ""),
                original_query=attempt.get("original_query", ""),
                rewritten_query=attempt.get("rewritten_query"),
                transform_type=attempt.get("transform_type"),
                retrieved_count=attempt.get("retrieved_count", 0),
                relevance_score=attempt.get("relevance_score", 0.0),
                is_relevant=attempt.get("is_relevant", False),
                grade_reason=attempt.get("grade_reason", ""),
            )
            for idx, attempt in enumerate(attempts_data)
        ]
    else:
        rewritten_query = rewrite_info.get("rewritten")
        trace_items = [
            RetrievalTraceItem(
                attempt=result.get("attempts_used", 1),
                query=rewritten_query or request.message,
                original_query=request.message,
                rewritten_query=rewritten_query,
                transform_type=trace_data.get("transform_type"),
                retrieved_count=len(result.get("retrieved_docs", [])),
                relevance_score=result.get("relevance_score", 0.0),
                is_relevant=result.get("relevance_score", 0.0) >= 0.5,
                grade_reason=trace_data.get("grade_reason", ""),
            )
        ]

    return MultiTurnChatResponse(
        session_id=session.id,
        answer=result["answer"],
        attempts_used=result["attempts_used"],
        final_relevance_score=result["relevance_score"],
        trace=trace_items,
    )
