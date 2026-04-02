"""Debug API routes."""

import logging
import uuid
from time import perf_counter

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.core.deps import CurrentUser, DBSession
from app.models.chat import ChatMessage, ChatSession
from app.schemas.chat import ChatDebugResponse, ChatRequest, ChatTracePayload
from app.schemas.debug import TokenizeRequest, TokenizeResponse
from app.services.bm25_tokenizer import tokenize
from app.services.rag import generate_answer, retrieve_context_with_trace

router = APIRouter(prefix="/debug", tags=["debug"])
logger = logging.getLogger(__name__)


@router.post("/tokenize", response_model=TokenizeResponse, status_code=status.HTTP_200_OK)
async def tokenize_text(request: TokenizeRequest) -> TokenizeResponse:
    """分词测试API.

    使用jieba分词器对文本进行分词，支持精确模式和全模式。

    - precise (精确模式): 试图将句子最精确地切开，适合文本分析
    - full (全模式): 把句子中所有可以成词的词语都扫描出来，速度快但可能有冗余
    """
    tokens = tokenize(request.text, mode=request.mode)

    return TokenizeResponse(
        tokens=tokens,
        token_count=len(tokens),
        mode=request.mode,
    )


async def _get_owned_session(db: DBSession, user_id: uuid.UUID, session_id: uuid.UUID) -> ChatSession | None:
    result = await db.execute(select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == user_id))
    return result.scalar_one_or_none()


@router.post("/ask-debug", response_model=ChatDebugResponse)
async def ask_chat_debug(request: ChatRequest, db: DBSession, current_user: CurrentUser):
    session = await _get_owned_session(db, current_user.id, request.session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    session_id = session.id
    exhibit_id = session.exhibit_id

    user_message = ChatMessage(session_id=session_id, role="user", content=request.message)
    db.add(user_message)
    await db.commit()

    start = perf_counter()
    try:
        contexts, trace = await retrieve_context_with_trace(
            db=db,
            query=request.message,
            exhibit_id=exhibit_id,
            rerank_provider=request.rerank_provider,
            rerank_model=request.rerank_model,
            rerank_top_n=request.rerank_top_n,
            rerank_timeout_ms=request.rerank_timeout_ms,
        )
        answer = await generate_answer(request.message, contexts)

        assistant_message = ChatMessage(session_id=session_id, role="assistant", content=answer)
        db.add(assistant_message)
        await db.commit()
    except Exception as exc:
        logger.exception("chat_ask_debug_failed", extra={"session_id": str(session_id)})
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to generate answer") from exc

    latency_ms = int((perf_counter() - start) * 1000)
    trace_payload = ChatTracePayload.model_validate(trace)
    return ChatDebugResponse(
        session_id=session_id,
        answer=answer,
        latency_ms=latency_ms,
        trace=trace_payload,
    )
