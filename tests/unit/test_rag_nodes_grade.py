import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from app.services.rag_state import RAGState
from app.services.rag_nodes.grade import grade_documents_node, parse_grade_response
from app.services.retrieval_types import RetrievalCandidate


def test_parse_grade_response():
    response = "相关: yes\n分数: 0.8\n理由: 文档包含相关信息"
    is_rel, score, reason = parse_grade_response(response)
    assert is_rel == True
    assert score == 0.8
    assert "相关信息" in reason


@pytest.mark.asyncio
async def test_grade_documents_node_relevant():
    mock_candidates = [
        RetrievalCandidate(document_id="doc1", source="dense", rank=1, score=0.9, content="故宫历史...", level=2)
    ]

    state: RAGState = {
        "current_query": "故宫历史",
        "retrieved_docs": mock_candidates,
        "rerank_scores": [0.85],
        "attempt_count": 1,
        "max_attempts": 2,
    }

    mock_llm_response = MagicMock()
    mock_llm_response.content = "相关: yes\n分数: 0.85\n理由: 文档详细介绍了故宫历史"

    with patch("app.services.rag_nodes.grade.get_llm") as mock_get_llm:
        mock_get_llm.return_value.ainvoke = AsyncMock(return_value=mock_llm_response)
        result = await grade_documents_node(state)

    assert result["is_relevant"] == True
    assert result["relevance_score"] > 0.5


@pytest.mark.asyncio
async def test_grade_documents_node_no_docs():
    state: RAGState = {
        "current_query": "test",
        "retrieved_docs": [],
        "rerank_scores": [],
        "attempt_count": 1,
        "max_attempts": 2,
    }

    result = await grade_documents_node(state)

    assert result["is_relevant"] == False
    assert result["relevance_score"] == 0.0
