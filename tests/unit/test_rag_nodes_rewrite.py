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
    assert result["trace"]["rewrite"]["original"] == "故宫在哪里?"
    assert result["trace"]["rewrite"]["rewritten"] is None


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


@pytest.mark.asyncio
async def test_rewrite_question_node_llm_returns_statement():
    """Test that rewrite falls back to original query when LLM returns a statement instead of a question."""
    state: RAGState = {
        "original_query": "故宫的占地面积有多大",
        "chat_history": [
            {"role": "user", "content": "故宫有什么文物"},
            {"role": "assistant", "content": "虽然您之前提到资料中没有相关信息，但我还是建议您去参观四羊方尊。"},
            {"role": "user", "content": "故宫的占地面积有多大"},
        ],
        "current_query": "",
        "attempt_count": 0,
        "max_attempts": 2,
    }

    with patch("app.services.rag_nodes.rewrite.get_llm") as mock_get_llm:
        # LLM returns a conversational response instead of a question
        mock_response = MagicMock()
        mock_response.content = "虽然您之前提到资料中没有，但我还是建议您查询相关资料。"
        mock_get_llm.return_value.ainvoke = AsyncMock(return_value=mock_response)
        result = await rewrite_question_node(state)

    # Should detect invalid format and fallback to original query
    assert result["current_query"] == "故宫的占地面积有多大"
    assert result["trace"]["rewrite"]["original"] == "故宫的占地面积有多大"
    assert result["trace"]["rewrite"]["rewritten"] == "故宫的占地面积有多大"


@pytest.mark.asyncio
async def test_rewrite_question_node_llm_returns_too_long():
    """Test that rewrite falls back when LLM returns very long response."""
    state: RAGState = {
        "original_query": "故宫有多大",
        "chat_history": [
            {"role": "user", "content": "介绍一下故宫"},
        ],
        "current_query": "",
        "attempt_count": 0,
        "max_attempts": 2,
    }

    with patch("app.services.rag_nodes.rewrite.get_llm") as mock_get_llm:
        # LLM returns a very long response
        mock_response = MagicMock()
        mock_response.content = (
            "故宫是中国明清两代的皇家宫殿，旧称紫禁城，位于北京中轴线的中心。故宫以三大殿为中心，占地面积约72万平方米，建筑面积约15万平方米，有大小宫殿七十多座，房屋九千余间。"
            * 3
        )
        mock_get_llm.return_value.ainvoke = AsyncMock(return_value=mock_response)
        result = await rewrite_question_node(state)

    # Should detect too long response and fallback to original query
    assert result["current_query"] == "故宫有多大"
