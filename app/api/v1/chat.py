import logging
import uuid
from time import perf_counter

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.core.deps import CurrentUser, DBSession
from app.models.chat import ChatMessage, ChatSession
from app.models.exhibit import Exhibit
from app.schemas.chat import (
    ChatDebugResponse,
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
    ChatSessionCreate,
    ChatSessionResponse,
)
from app.services.rag import generate_answer, retrieve_context, retrieve_context_with_trace

router = APIRouter(prefix="/chat", tags=["chat"])
logger = logging.getLogger(__name__)


async def _get_owned_session(db: DBSession, user_id: uuid.UUID, session_id: uuid.UUID) -> ChatSession | None:
    result = await db.execute(select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == user_id))
    return result.scalar_one_or_none()


@router.post("/sessions", response_model=ChatSessionResponse, status_code=status.HTTP_201_CREATED)
async def create_chat_session(session_in: ChatSessionCreate, db: DBSession, current_user: CurrentUser):
    if session_in.exhibit_id is not None:
        exhibit_result = await db.execute(select(Exhibit).where(Exhibit.id == session_in.exhibit_id))
        exhibit = exhibit_result.scalar_one_or_none()
        if exhibit is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exhibit not found")

    session = ChatSession(user_id=current_user.id, exhibit_id=session_in.exhibit_id, title=session_in.title)
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


@router.get("/sessions", response_model=list[ChatSessionResponse])
async def list_chat_sessions(db: DBSession, current_user: CurrentUser):
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.updated_at.desc(), ChatSession.created_at.desc())
    )
    return result.scalars().all()


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageResponse])
async def get_session_messages(
    session_id: uuid.UUID,
    db: DBSession,
    current_user: CurrentUser,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
):
    session = await _get_owned_session(db, current_user.id, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at, ChatMessage.id)
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all()


@router.post("/ask", response_model=ChatResponse)
async def ask_chat(request: ChatRequest, db: DBSession, current_user: CurrentUser):
    session = await _get_owned_session(db, current_user.id, request.session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    session_id = session.id
    exhibit_id = session.exhibit_id

    user_message = ChatMessage(session_id=session_id, role="user", content=request.message)
    db.add(user_message)
    await db.commit()

    try:
        contexts = await retrieve_context(
            db=db,
            query=request.message,
            exhibit_id=exhibit_id,
            rerank_provider=request.rerank_provider,
        )
        answer = await generate_answer(request.message, contexts)

        assistant_message = ChatMessage(session_id=session_id, role="assistant", content=answer)
        db.add(assistant_message)
        await db.commit()
    except Exception as exc:
        logger.exception("chat_ask_failed", extra={"session_id": str(session_id)})
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to generate answer") from exc

    return ChatResponse(session_id=session_id, answer=answer)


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
    return ChatDebugResponse(session_id=session_id, answer=answer, latency_ms=latency_ms, trace=trace)
