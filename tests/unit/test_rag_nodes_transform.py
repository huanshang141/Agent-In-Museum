import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from app.services.rag_state import RAGState
from app.services.rag_nodes.transform import (
    transform_query_node,
    generate_stepback_query,
    generate_hyde_query,
    generate_multi_queries,
)


@pytest.mark.asyncio
async def test_generate_stepback_query():
    with patch("app.services.rag_nodes.transform.get_llm") as mock_get_llm:
        mock_response = MagicMock()
        mock_response.content = "故宫的门票价格是多少"
        mock_get_llm.return_value.ainvoke = AsyncMock(return_value=mock_response)
        queries = await generate_stepback_query("故宫的门票多少钱?")

    assert len(queries) == 1
    assert "门票" in queries[0]


@pytest.mark.asyncio
async def test_transform_query_node_first_attempt():
    state: RAGState = {
        "original_query": "故宫门票",
        "attempt_count": 1,
        "max_attempts": 3,
    }

    with patch("app.services.rag_nodes.transform.generate_stepback_query") as mock_stepback:
        mock_stepback.return_value = ["故宫门票价格"]
        result = await transform_query_node(state)

    assert result["transform_type"] == "stepback"
    assert len(result["rewritten_queries"]) > 0


@pytest.mark.asyncio
async def test_transform_query_node_second_attempt():
    state: RAGState = {
        "original_query": "故宫门票",
        "attempt_count": 2,
        "max_attempts": 3,
    }

    with patch("app.services.rag_nodes.transform.generate_hyde_query") as mock_hyde:
        mock_hyde.return_value = ["假设文档内容"]
        result = await transform_query_node(state)

    assert result["transform_type"] == "hyde"


@pytest.mark.asyncio
async def test_transform_query_node_hyde():
    state: RAGState = {
        "original_query": "故宫门票",
        "attempt_count": 2,
        "max_attempts": 3,
    }

    with patch("app.services.rag_nodes.transform.generate_hyde_query") as mock_hyde:
        mock_hyde.return_value = ["假设文档内容"]
        result = await transform_query_node(state)

    assert result["transform_type"] == "hyde"


@pytest.mark.asyncio
async def test_transform_query_node_multi_query():
    state: RAGState = {
        "original_query": "故宫门票",
        "attempt_count": 3,
        "max_attempts": 3,
    }

    with patch("app.services.rag_nodes.transform.generate_multi_queries") as mock_multi:
        mock_multi.return_value = ["子问题1", "子问题2"]
        result = await transform_query_node(state)

    assert result["transform_type"] == "multi_query"
