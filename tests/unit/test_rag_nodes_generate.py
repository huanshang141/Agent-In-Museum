import pytest
from unittest.mock import AsyncMock, patch

from app.services.rag_state import RAGState
from app.services.rag_nodes.generate import generate_node
from app.services.retrieval_types import RetrievalCandidate


@pytest.mark.asyncio
async def test_generate_node():
    mock_candidates = [
        RetrievalCandidate(document_id="doc1", source="dense", rank=1, score=0.9, content="故宫位于北京", level=2)
    ]
    
    state: RAGState = {
        "original_query": "故宫在哪里?",
        "retrieved_docs": mock_candidates,
    }
    
    with patch("app.services.rag_nodes.generate.generate_answer", new_callable=AsyncMock) as mock_gen:
        mock_gen.return_value = "故宫位于北京中心。"
        result = await generate_node(state)
    
    assert "final_answer" in result
    assert "北京" in result["final_answer"]
