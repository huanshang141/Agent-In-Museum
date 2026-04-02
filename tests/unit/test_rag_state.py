from app.services.rag_state import RAGState


def test_rag_state_has_required_fields():
    state: RAGState = {
        "original_query": "test query",
        "chat_history": [],
        "current_query": "",
        "retrieved_docs": [],
        "rerank_scores": [],
        "is_relevant": False,
        "relevance_score": 0.0,
        "grade_reason": "",
        "rewritten_queries": [],
        "transform_type": "",
        "attempt_count": 0,
        "max_attempts": 2,
        "final_answer": "",
        "trace": {},
    }
    assert state["original_query"] == "test query"
    assert state["max_attempts"] == 2
