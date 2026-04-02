from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.rag_nodes.rewrite import rewrite_question_node
from app.services.rag_state import RAGState


@pytest.mark.asyncio
async def test_rewrite_question_node_no_history():
    state: RAGState = {
        "original_query": "故宫在哪里?",
        "chat_history": [],
        "current_query": "",
        "attempt_count": 0,
        "max_attempts": 2,
    }
    result = await rewrite_question_node(state)
    assert result["current_query"] == "故宫在哪里?"


@pytest.mark.asyncio
async def test_rewrite_question_node_with_history():
    state: RAGState = {
        "original_query": "它是什么时候建的?",
        "chat_history": [
            {"role": "user", "content": "故宫在哪里?"},
            {"role": "assistant", "content": "故宫位于北京中心。"},
        ],
        "current_query": "",
        "attempt_count": 0,
        "max_attempts": 2,
    }

    with patch("app.services.rag_nodes.rewrite.get_llm") as mock_get_llm:
        mock_response = MagicMock()
        mock_response.content = "故宫是什么时候建的?"
        mock_get_llm.return_value.ainvoke = AsyncMock(return_value=mock_response)
        result = await rewrite_question_node(state)

    assert "故宫" in result["current_query"]
    assert "trace" in result


@pytest.mark.asyncio
async def test_rewrite_question_node_llm_failure():
    state: RAGState = {
        "original_query": "它是什么时候建的?",
        "chat_history": [
            {"role": "user", "content": "故宫在哪里?"},
            {"role": "assistant", "content": "故宫位于北京中心。"},
        ],
        "current_query": "",
        "attempt_count": 0,
        "max_attempts": 2,
    }

    with patch("app.services.rag_nodes.rewrite.get_llm") as mock_get_llm:
        mock_get_llm.side_effect = Exception("LLM error")
        result = await rewrite_question_node(state)

    # Should fallback to original query
    assert result["current_query"] == "它是什么时候建的?"
