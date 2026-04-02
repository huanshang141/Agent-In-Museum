import pytest
from sqlalchemy import select

from app.models.document import Document
from app.models.exhibit import Exhibit
from app.services.rag import generate_answer, retrieve_context, retrieve_context_with_trace
from app.services.retrieval_types import RetrievalCandidate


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
async def test_retrieve_context_returns_empty_when_retriever_times_out(monkeypatch):
    async def failing_retrieve_candidates(*_args, **_kwargs):
        raise TimeoutError("retriever timeout")

    monkeypatch.setattr("app.services.rag.retrieve_candidates", failing_retrieve_candidates)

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


@pytest.mark.asyncio
async def test_retrieve_context_uses_hybrid_candidates(monkeypatch, db_session):
    exhibit = Exhibit(name="四羊方尊", hall="青铜馆", description="展品")
    db_session.add(exhibit)
    await db_session.commit()
    await db_session.refresh(exhibit)

    parent = Document(exhibit_id=exhibit.id, level=1, parent_id=None, content="商代晚期青铜礼器背景。")
    db_session.add(parent)
    await db_session.flush()

    child = Document(exhibit_id=exhibit.id, level=2, parent_id=parent.id, content="四羊方尊是商代晚期青铜礼器。")
    db_session.add(child)
    await db_session.commit()
    await db_session.refresh(child)

    child_content = child.content
    parent_content = parent.content
    child_id = str(child.id)

    async def fake_retrieve_candidates(db, query: str, exhibit_id, reranker=None, rerank_provider=None, **kwargs):
        del db, query, exhibit_id, reranker, rerank_provider, kwargs
        return [
            RetrievalCandidate(document_id=child_id, source="rrf", rank=1, score=0.9),
        ]

    monkeypatch.setattr("app.services.rag.retrieve_candidates", fake_retrieve_candidates)

    contexts = await retrieve_context(db=db_session, query="请介绍四羊方尊", exhibit_id=exhibit.id)

    assert child_content in contexts
    assert parent_content in contexts
    assert contexts.count(parent_content) == 1

    result = await db_session.execute(select(Document).where(Document.id == child.id))
    assert result.scalars().all()


@pytest.mark.asyncio
async def test_retrieve_context_with_trace_includes_parent_context(monkeypatch, db_session):
    exhibit = Exhibit(name="曾侯乙编钟", hall="青铜馆", description="展品")
    db_session.add(exhibit)
    await db_session.commit()
    await db_session.refresh(exhibit)

    parent = Document(exhibit_id=exhibit.id, level=1, parent_id=None, content="编钟体现先秦礼乐制度。")
    db_session.add(parent)
    await db_session.flush()

    child = Document(exhibit_id=exhibit.id, level=2, parent_id=parent.id, content="曾侯乙编钟可演奏完整音阶。")
    db_session.add(child)
    await db_session.commit()
    await db_session.refresh(child)

    child_content = child.content
    parent_content = parent.content
    child_id = str(child.id)
    parent_id = str(parent.id)

    async def fake_retrieve_candidates_with_trace(
        db, query: str, exhibit_id, reranker=None, rerank_provider=None, **kwargs
    ):
        del db, query, exhibit_id, reranker, rerank_provider, kwargs
        return (
            [RetrievalCandidate(document_id=child_id, source="rrf", rank=1, score=0.9)],
            {"dense": [], "sparse": [], "rrf": [], "rerank": [], "final_context": []},
        )

    monkeypatch.setattr("app.services.rag.retrieve_candidates_with_trace", fake_retrieve_candidates_with_trace)

    contexts, trace = await retrieve_context_with_trace(db=db_session, query="请介绍曾侯乙编钟", exhibit_id=exhibit.id)

    assert child_content in contexts
    assert parent_content in contexts
    assert contexts.count(parent_content) == 1
    assert [row["document_id"] for row in trace["final_context"]] == [child_id, parent_id]
