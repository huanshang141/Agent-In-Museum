from uuid import UUID

from pydantic import BaseModel, Field

from app.services.rerank import RerankProvider


class MultiTurnChatRequest(BaseModel):
    session_id: UUID
    message: str
    max_attempts: int = Field(default=2, ge=1, le=5, description="Maximum retrieval attempts")
    rerank_provider: RerankProvider | None = None
    rerank_model: str | None = None
    rerank_top_n: int | None = None


class RetrievalTraceItem(BaseModel):
    attempt: int
    query: str
    original_query: str
    rewritten_query: str | None = None
    transform_type: str | None = None
    retrieved_count: int
    relevance_score: float
    is_relevant: bool
    grade_reason: str


class MultiTurnChatResponse(BaseModel):
    session_id: UUID
    answer: str
    attempts_used: int
    final_relevance_score: float
    trace: list[RetrievalTraceItem]
