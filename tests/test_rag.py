import pytest

from app.services.rag import generate_answer, retrieve_context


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


@pytest.mark.asyncio
async def test_retrieve_context_returns_empty_when_embed_query_times_out(monkeypatch):
    async def failing_embed_query(_query):
        raise TimeoutError("embedding timeout")

    monkeypatch.setattr("app.services.rag.embed_query", failing_embed_query)

    contexts = await retrieve_context(db=None, query="请介绍青铜器")

    assert contexts == []


@pytest.mark.asyncio
async def test_generate_answer_builds_llm_via_factory(monkeypatch):
    import app.services.rag as rag_module

    class DummyLLM:
        async def ainvoke(self, _prompt):
            class Response:
                content = "factory answer"

            return Response()

    called = {"factory": False}

    def fake_build_llm_client(_settings):
        called["factory"] = True
        return DummyLLM()

    monkeypatch.setattr(rag_module, "_llm", None)
    monkeypatch.setattr("app.services.rag.build_llm_client", fake_build_llm_client)

    answer = await generate_answer("请介绍青铜器", ["青铜器是中国古代重要文物。"])

    assert called["factory"] is True
    assert answer == "factory answer"
