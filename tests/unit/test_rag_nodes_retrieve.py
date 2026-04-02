import pytest
from unittest.mock import AsyncMock, patch

from app.services.rag_state import RAGState
from app.services.rag_nodes.retrieve import retrieve_node
from app.services.retrieval_types import RetrievalCandidate


@pytest.mark.asyncio
async def test_retrieve_node_increments_attempt():
    mock_candidates = [
        RetrievalCandidate(document_id="doc1", source="dense", rank=1, score=0.9, content="test", level=2)
    ]

    state: RAGState = {
        "current_query": "test query",
        "attempt_count": 0,
        "max_attempts": 2,
    }

    with patch("app.services.rag_nodes.retrieve.retrieve_candidates", new_callable=AsyncMock) as mock_retrieve:
        mock_retrieve.return_value = mock_candidates
        result = await retrieve_node(state, db=None, exhibit_id=None)

    assert result["attempt_count"] == 1
    assert len(result["retrieved_docs"]) == 1
    assert result["rerank_scores"] == [0.9]
