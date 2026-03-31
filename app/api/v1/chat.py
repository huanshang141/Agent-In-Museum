import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.core.deps import CurrentUser, DBSession
from app.models.chat import ChatMessage, ChatSession
from app.schemas.chat import (
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
    ChatSessionCreate,
    ChatSessionResponse,
)
from app.services.rag import generate_answer, retrieve_context

router = APIRouter(prefix="/chat", tags=["chat"])


async def _get_owned_session(db: DBSession, user_id: uuid.UUID, session_id: uuid.UUID) -> ChatSession | None:
    result = await db.execute(select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == user_id))
    return result.scalar_one_or_none()


@router.post("/sessions", response_model=ChatSessionResponse, status_code=status.HTTP_201_CREATED)
async def create_chat_session(session_in: ChatSessionCreate, db: DBSession, current_user: CurrentUser):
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
async def get_session_messages(session_id: uuid.UUID, db: DBSession, current_user: CurrentUser):
    session = await _get_owned_session(db, current_user.id, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    result = await db.execute(
        select(ChatMessage).where(ChatMessage.session_id == session.id).order_by(ChatMessage.created_at, ChatMessage.id)
    )
    return result.scalars().all()


@router.post("/ask", response_model=ChatResponse)
async def ask_chat(request: ChatRequest, db: DBSession, current_user: CurrentUser):
    session = await _get_owned_session(db, current_user.id, request.session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    user_message = ChatMessage(session_id=session.id, role="user", content=request.message)
    db.add(user_message)
    await db.commit()

    contexts = await retrieve_context(db=db, query=request.message, exhibit_id=session.exhibit_id)
    answer = await generate_answer(request.message, contexts)

    assistant_message = ChatMessage(session_id=session.id, role="assistant", content=answer)
    db.add(assistant_message)
    await db.commit()

    return ChatResponse(session_id=session.id, answer=answer)
