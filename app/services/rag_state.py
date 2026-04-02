from typing import Any, TypedDict

from app.services.retrieval_types import RetrievalCandidate


class AttemptTrace(TypedDict):
    """Trace for a single retrieval attempt."""

    attempt: int
    query: str
    original_query: str
    rewritten_query: str | None
    transform_type: str | None
    retrieved_count: int
    relevance_score: float
    is_relevant: bool
    grade_reason: str


class RAGState(TypedDict):
    """State for Multi-Turn RAG Graph."""

    original_query: str
    chat_history: list[dict[str, str]]
    current_query: str
    retrieved_docs: list[RetrievalCandidate]
    rerank_scores: list[float]
    is_relevant: bool
    relevance_score: float
    grade_reason: str
    rewritten_queries: list[str]
    transform_type: str
    attempt_count: int
    max_attempts: int
    final_answer: str
    trace: dict[str, Any]
    attempts: list[AttemptTrace]
