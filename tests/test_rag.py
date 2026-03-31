import pytest

from app.services.rag import generate_answer


@pytest.mark.asyncio
async def test_generate_answer_falls_back_when_llm_fails(monkeypatch):
    class FailingLLM:
        async def ainvoke(self, _prompt):
            raise RuntimeError("llm unavailable")

    monkeypatch.setattr("app.services.rag.get_llm", lambda: FailingLLM())

    contexts = ["青铜器展厅介绍了商周时期的礼器。"]
    answer = await generate_answer("请介绍青铜器", contexts)

    assert isinstance(answer, str)
    assert answer.strip() != ""
    assert "青铜器" in answer
    assert "RuntimeError" not in answer
