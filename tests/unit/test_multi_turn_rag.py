from unittest.mock import AsyncMock, patch

import pytest

from app.services.multi_turn_rag import should_continue


def test_should_continue_relevant():
    from app.services.rag_state import RAGState

    state: RAGState = {
        "is_relevant": True,
        "attempt_count": 1,
        "max_attempts": 2,
    }
    assert should_continue(state) == "generate"


def test_should_continue_max_attempts():
    from app.services.rag_state import RAGState

    state: RAGState = {
        "is_relevant": False,
        "attempt_count": 2,
        "max_attempts": 2,
    }
    assert should_continue(state) == "generate"


def test_should_continue_transform():
    from app.services.rag_state import RAGState

    state: RAGState = {
        "is_relevant": False,
        "attempt_count": 1,
        "max_attempts": 3,
    }
    assert should_continue(state) == "transform_query"


@pytest.mark.asyncio
async def test_run_multi_turn_rag_fallback():
    from app.services.multi_turn_rag import run_multi_turn_rag

    with patch("app.services.multi_turn_rag.retrieve_context", new_callable=AsyncMock) as mock_retrieve:
        with patch("app.services.multi_turn_rag.generate_answer", new_callable=AsyncMock) as mock_gen:
            mock_retrieve.return_value = ["context"]
            mock_gen.return_value = "answer"
            result = await run_multi_turn_rag(
                db=None,
                query="test",
                chat_history=[],
                max_attempts=1,
            )

    assert "answer" in result


@pytest.mark.asyncio
async def test_run_multi_turn_rag_success():
    from app.services.multi_turn_rag import run_multi_turn_rag
    from app.services.retrieval_types import RetrievalCandidate

    mock_candidates = [
        RetrievalCandidate(document_id="doc1", source="dense", rank=1, score=0.9, content="test content", level=2)
    ]

    with patch("app.services.multi_turn_rag.rewrite_question_node", new_callable=AsyncMock) as mock_rewrite:
        with patch("app.services.multi_turn_rag.retrieve_node", new_callable=AsyncMock) as mock_retrieve:
            with patch("app.services.multi_turn_rag.grade_documents_node", new_callable=AsyncMock) as mock_grade:
                with patch("app.services.multi_turn_rag.generate_node", new_callable=AsyncMock) as mock_gen:
                    mock_rewrite.return_value = {"current_query": "test"}
                    mock_retrieve.return_value = {
                        "retrieved_docs": mock_candidates,
                        "rerank_scores": [0.9],
                        "attempt_count": 1,
                    }
                    mock_grade.return_value = {"is_relevant": True, "relevance_score": 0.8, "grade_reason": "relevant"}
                    mock_gen.return_value = {"final_answer": "test answer"}

                    result = await run_multi_turn_rag(
                        db=None,
                        query="test",
                        chat_history=[],
                        max_attempts=2,
                    )

    assert result["answer"] == "test answer"
    assert result["attempts_used"] == 1
