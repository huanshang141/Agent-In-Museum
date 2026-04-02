from unittest.mock import AsyncMock, patch

import pytest

from app.services.multi_turn_rag import build_multi_turn_rag_graph, should_continue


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


def test_build_graph():
    graph = build_multi_turn_rag_graph()
    assert graph is not None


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
