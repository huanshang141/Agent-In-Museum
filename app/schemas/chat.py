import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ChatMessageBase(BaseModel):
    content: str


class ChatMessageCreate(ChatMessageBase):
    pass


class ChatMessageResponse(ChatMessageBase):
    id: uuid.UUID
    session_id: uuid.UUID
    role: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatSessionCreate(BaseModel):
    exhibit_id: uuid.UUID | None = None
    title: str | None = None


class ChatSessionResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    exhibit_id: uuid.UUID | None
    title: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ChatRequest(BaseModel):
    session_id: uuid.UUID
    message: str
    rerank_provider: Literal["noop", "heuristic", "vllm", "siliconflow"] | None = None
    rerank_model: str | None = Field(default=None, min_length=1, max_length=255)
    rerank_top_n: int | None = Field(default=None, ge=1, le=100)
    rerank_timeout_ms: int | None = Field(default=None, ge=100, le=10000)


class ChatResponse(BaseModel):
    session_id: uuid.UUID
    answer: str


class ChatTraceItem(BaseModel):
    document_id: str
    rank: int = 0
    score: float = 0.0
    source: str | None = None
    content: str | None = None


class ChatTracePayload(BaseModel):
    dense: list[ChatTraceItem] = Field(default_factory=list)
    sparse: list[ChatTraceItem] = Field(default_factory=list)
    rrf: list[ChatTraceItem] = Field(default_factory=list)
    rerank: list[ChatTraceItem] = Field(default_factory=list)
    final_context: list[ChatTraceItem] = Field(default_factory=list)


class ChatDebugResponse(ChatResponse):
    latency_ms: int
    trace: ChatTracePayload
