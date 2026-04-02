import pytest

from app.services.multi_turn_rag import run_multi_turn_rag


@pytest.mark.asyncio
@pytest.mark.integration
async def test_multi_turn_rag_full_flow(db_session):
    """Test full multi-turn RAG flow."""
    result = await run_multi_turn_rag(
        db=db_session,
        query="测试问题",
        chat_history=[],
        max_attempts=2,
    )

    assert "answer" in result
    assert result["attempts_used"] >= 1
    assert result["attempts_used"] <= 2


@pytest.mark.asyncio
@pytest.mark.integration
async def test_multi_turn_rag_with_history(db_session):
    """Test multi-turn RAG with chat history."""
    history = [
        {"role": "user", "content": "故宫在哪里?"},
        {"role": "assistant", "content": "故宫位于北京中心。"},
    ]

    result = await run_multi_turn_rag(
        db=db_session,
        query="它是什么时候建的?",
        chat_history=history,
        max_attempts=2,
    )

    assert "answer" in result
