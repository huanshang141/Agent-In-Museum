import uuid

import pytest
from sqlalchemy import text

from app.services.dense_retrieval import DenseHit
from app.services.retrieval_types import RetrievalCandidate
from app.services.retriever import retrieve_candidates, retrieve_candidates_with_trace
from app.services.sparse_retrieval import SparseHit


class _IdentityReranker:
    def rerank(self, query: str, candidates: list[RetrievalCandidate], top_n: int) -> list[RetrievalCandidate]:
        del query
        return candidates[:top_n]


class _FakeDbSession:
    def __init__(self) -> None:
        self.rollback_calls = 0
        self._in_transaction = True

    def in_transaction(self) -> bool:
        return self._in_transaction

    async def rollback(self) -> None:
        self.rollback_calls += 1
        self._in_transaction = False


@pytest.mark.asyncio
async def test_retrieve_candidates_runs_hybrid_pipeline(monkeypatch) -> None:
    dense_doc_id = str(uuid.uuid4())
    sparse_doc_id = str(uuid.uuid4())

    async def fake_dense_retrieve(query: str, exhibit_id: str | None, top_k: int):
        assert query == "四羊方尊"
        assert top_k > 0
        return [DenseHit(document_id=dense_doc_id, score=0.92)]

    async def fake_sparse_retrieve(db, query: str, exhibit_id: str | None, top_k: int):
        del db
        assert query == "四羊方尊"
        assert top_k > 0
        return [
            SparseHit(
                document_id=sparse_doc_id,
                level=2,
                score=0.81,
                content="四羊方尊是商代礼器。",
                parent_id=str(uuid.uuid4()),
            )
        ]

    monkeypatch.setattr("app.services.retriever.dense_retrieve", fake_dense_retrieve)
    monkeypatch.setattr("app.services.retriever.sparse_retrieve", fake_sparse_retrieve)

    out = await retrieve_candidates(db=None, query="四羊方尊", exhibit_id=None, reranker=_IdentityReranker())

    assert len(out) == 2
    assert {item.document_id for item in out} == {dense_doc_id, sparse_doc_id}


@pytest.mark.asyncio
async def test_retrieve_candidates_degrades_when_sparse_fails(monkeypatch) -> None:
    dense_doc_id = str(uuid.uuid4())

    async def fake_dense_retrieve(query: str, exhibit_id: str | None, top_k: int):
        del query, exhibit_id, top_k
        return [DenseHit(document_id=dense_doc_id, score=0.71)]

    async def fake_sparse_retrieve(db, query: str, exhibit_id: str | None, top_k: int):
        del db, query, exhibit_id, top_k
        raise TimeoutError("pg timeout")

    monkeypatch.setattr("app.services.retriever.dense_retrieve", fake_dense_retrieve)
    monkeypatch.setattr("app.services.retriever.sparse_retrieve", fake_sparse_retrieve)

    out = await retrieve_candidates(db=None, query="四羊方尊", exhibit_id=None, reranker=_IdentityReranker())

    assert len(out) == 1
    assert out[0].document_id == dense_doc_id


@pytest.mark.asyncio
async def test_retrieve_candidates_degrades_when_reranker_fails(monkeypatch) -> None:
    dense_doc_id = str(uuid.uuid4())

    class _FailingReranker:
        def rerank(self, query: str, candidates: list[RetrievalCandidate], top_n: int) -> list[RetrievalCandidate]:
            del query, candidates, top_n
            raise RuntimeError("rerank unavailable")

    async def fake_dense_retrieve(query: str, exhibit_id: str | None, top_k: int):
        del query, exhibit_id, top_k
        return [DenseHit(document_id=dense_doc_id, score=0.95)]

    async def fake_sparse_retrieve(db, query: str, exhibit_id: str | None, top_k: int):
        del db, query, exhibit_id, top_k
        return []

    monkeypatch.setattr("app.services.retriever.dense_retrieve", fake_dense_retrieve)
    monkeypatch.setattr("app.services.retriever.sparse_retrieve", fake_sparse_retrieve)

    out = await retrieve_candidates(db=None, query="四羊方尊", exhibit_id=None, reranker=_FailingReranker())

    assert len(out) == 1
    assert out[0].document_id == dense_doc_id


@pytest.mark.asyncio
async def test_retrieve_candidates_uses_explicit_rerank_provider(monkeypatch) -> None:
    dense_doc_id = str(uuid.uuid4())
    seen_provider: list[str | None] = []

    async def fake_dense_retrieve(query: str, exhibit_id: str | None, top_k: int):
        del query, exhibit_id, top_k
        return [DenseHit(document_id=dense_doc_id, score=0.95)]

    async def fake_sparse_retrieve(db, query: str, exhibit_id: str | None, top_k: int):
        del db, query, exhibit_id, top_k
        return []

    def fake_create_reranker(
        _settings,
        provider: str | None = None,
        model_override: str | None = None,
        timeout_ms_override: int | None = None,
    ):
        del model_override, timeout_ms_override
        seen_provider.append(provider)
        return _IdentityReranker()

    monkeypatch.setattr("app.services.retriever.dense_retrieve", fake_dense_retrieve)
    monkeypatch.setattr("app.services.retriever.sparse_retrieve", fake_sparse_retrieve)
    monkeypatch.setattr("app.services.retriever.create_reranker", fake_create_reranker)

    out = await retrieve_candidates(db=None, query="四羊方尊", exhibit_id=None, rerank_provider="vllm")

    assert len(out) == 1
    assert out[0].document_id == dense_doc_id
    assert seen_provider == ["vllm"]


@pytest.mark.asyncio
async def test_retrieve_candidates_uses_settings_provider_when_missing(monkeypatch) -> None:
    dense_doc_id = str(uuid.uuid4())
    selected_providers: list[str] = []

    async def fake_dense_retrieve(query: str, exhibit_id: str | None, top_k: int):
        del query, exhibit_id, top_k
        return [DenseHit(document_id=dense_doc_id, score=0.95)]

    async def fake_sparse_retrieve(db, query: str, exhibit_id: str | None, top_k: int):
        del db, query, exhibit_id, top_k
        return []

    def fake_create_reranker(
        local_settings,
        provider: str | None = None,
        model_override: str | None = None,
        timeout_ms_override: int | None = None,
    ):
        del model_override, timeout_ms_override
        selected_providers.append(provider or local_settings.rerank_provider)
        return _IdentityReranker()

    monkeypatch.setattr("app.services.retriever.dense_retrieve", fake_dense_retrieve)
    monkeypatch.setattr("app.services.retriever.sparse_retrieve", fake_sparse_retrieve)
    monkeypatch.setattr("app.services.retriever.create_reranker", fake_create_reranker)
    monkeypatch.setattr("app.services.retriever.settings.rerank_provider", "noop")

    out = await retrieve_candidates(db=None, query="四羊方尊", exhibit_id=None)

    assert len(out) == 1
    assert out[0].document_id == dense_doc_id
    assert selected_providers == ["noop"]


@pytest.mark.asyncio
async def test_retrieve_candidates_falls_back_to_noop_when_selected_provider_fails(monkeypatch) -> None:
    dense_doc_id = str(uuid.uuid4())

    class _FailingProviderReranker:
        def rerank(self, query: str, candidates: list[RetrievalCandidate], top_n: int) -> list[RetrievalCandidate]:
            del query, candidates, top_n
            raise RuntimeError("provider rerank failed")

    async def fake_dense_retrieve(query: str, exhibit_id: str | None, top_k: int):
        del query, exhibit_id, top_k
        return [DenseHit(document_id=dense_doc_id, score=0.95)]

    async def fake_sparse_retrieve(db, query: str, exhibit_id: str | None, top_k: int):
        del db, query, exhibit_id, top_k
        return []

    def fake_create_reranker(
        _settings,
        provider: str | None = None,
        model_override: str | None = None,
        timeout_ms_override: int | None = None,
    ):
        del model_override, timeout_ms_override
        assert provider == "vllm"
        return _FailingProviderReranker()

    monkeypatch.setattr("app.services.retriever.dense_retrieve", fake_dense_retrieve)
    monkeypatch.setattr("app.services.retriever.sparse_retrieve", fake_sparse_retrieve)
    monkeypatch.setattr("app.services.retriever.create_reranker", fake_create_reranker)

    out = await retrieve_candidates(db=None, query="四羊方尊", exhibit_id=None, rerank_provider="vllm")

    assert len(out) == 1
    assert out[0].document_id == dense_doc_id


@pytest.mark.asyncio
async def test_retrieve_candidates_falls_back_to_noop_on_invalid_provider_override(monkeypatch) -> None:
    dense_doc_id = str(uuid.uuid4())

    async def fake_dense_retrieve(query: str, exhibit_id: str | None, top_k: int):
        del query, exhibit_id, top_k
        return [DenseHit(document_id=dense_doc_id, score=0.95)]

    async def fake_sparse_retrieve(db, query: str, exhibit_id: str | None, top_k: int):
        del db, query, exhibit_id, top_k
        return []

    monkeypatch.setattr("app.services.retriever.dense_retrieve", fake_dense_retrieve)
    monkeypatch.setattr("app.services.retriever.sparse_retrieve", fake_sparse_retrieve)

    out = await retrieve_candidates(db=None, query="四羊方尊", exhibit_id=None, rerank_provider="invalid-provider")

    assert len(out) == 1
    assert out[0].document_id == dense_doc_id


@pytest.mark.asyncio
async def test_retrieve_candidates_with_trace_logs_warning_when_reranker_fails(monkeypatch) -> None:
    dense_doc_id = str(uuid.uuid4())
    warning_calls: list[tuple[str, dict[str, str | None]]] = []

    class _FailingProviderReranker:
        def rerank(self, query: str, candidates: list[RetrievalCandidate], top_n: int) -> list[RetrievalCandidate]:
            del query, candidates, top_n
            raise RuntimeError("provider rerank failed")

    async def fake_dense_retrieve(query: str, exhibit_id: str | None, top_k: int):
        del query, exhibit_id, top_k
        return [DenseHit(document_id=dense_doc_id, score=0.95)]

    async def fake_sparse_retrieve(db, query: str, exhibit_id: str | None, top_k: int):
        del db, query, exhibit_id, top_k
        return []

    def fake_warning(message: str, *, extra: dict[str, str | None]):
        warning_calls.append((message, extra))

    monkeypatch.setattr("app.services.retriever.dense_retrieve", fake_dense_retrieve)
    monkeypatch.setattr("app.services.retriever.sparse_retrieve", fake_sparse_retrieve)
    monkeypatch.setattr("app.services.retriever.logger.warning", fake_warning)

    reranked, trace = await retrieve_candidates_with_trace(
        db=None,
        query="四羊方尊",
        exhibit_id=None,
        reranker=_FailingProviderReranker(),
        rerank_provider="vllm",
    )

    assert len(reranked) == 1
    assert reranked[0].document_id == dense_doc_id
    assert trace["rerank"][0]["document_id"] == dense_doc_id
    assert warning_calls == [
        (
            "hybrid_retrieve_rerank_failed",
            {"error": "provider rerank failed", "rerank_provider": "vllm"},
        )
    ]


@pytest.mark.asyncio
async def test_retrieve_candidates_rolls_back_session_when_sparse_retrieve_fails(monkeypatch) -> None:
    dense_doc_id = str(uuid.uuid4())
    fake_db = _FakeDbSession()

    async def fake_dense_retrieve(query: str, exhibit_id: str | None, top_k: int):
        del query, exhibit_id, top_k
        return [DenseHit(document_id=dense_doc_id, score=0.75)]

    async def failing_sparse_retrieve(db, query: str, exhibit_id: str | None, top_k: int):
        del db, query, exhibit_id, top_k
        raise RuntimeError("simulated sparse failure")

    monkeypatch.setattr("app.services.retriever.dense_retrieve", fake_dense_retrieve)
    monkeypatch.setattr("app.services.retriever.sparse_retrieve", failing_sparse_retrieve)

    out = await retrieve_candidates(db=fake_db, query="四羊方尊", exhibit_id=None, reranker=_IdentityReranker())

    assert len(out) == 1
    assert out[0].document_id == dense_doc_id
    assert fake_db.rollback_calls == 1


@pytest.mark.asyncio
async def test_retrieve_candidates_with_trace_rolls_back_session_when_sparse_retrieve_fails(monkeypatch) -> None:
    dense_doc_id = str(uuid.uuid4())
    fake_db = _FakeDbSession()

    async def fake_dense_retrieve(query: str, exhibit_id: str | None, top_k: int):
        del query, exhibit_id, top_k
        return [DenseHit(document_id=dense_doc_id, score=0.88)]

    async def failing_sparse_retrieve(db, query: str, exhibit_id: str | None, top_k: int):
        del db, query, exhibit_id, top_k
        raise RuntimeError("simulated sparse failure")

    monkeypatch.setattr("app.services.retriever.dense_retrieve", fake_dense_retrieve)
    monkeypatch.setattr("app.services.retriever.sparse_retrieve", failing_sparse_retrieve)

    reranked, trace = await retrieve_candidates_with_trace(
        db=fake_db,
        query="四羊方尊",
        exhibit_id=None,
        reranker=_IdentityReranker(),
    )

    assert len(reranked) == 1
    assert reranked[0].document_id == dense_doc_id
    assert trace["rerank"][0]["document_id"] == dense_doc_id
    assert fake_db.rollback_calls == 1


@pytest.mark.asyncio
async def test_retrieve_candidates_with_trace_keeps_real_db_session_usable_after_sparse_failure(
    db_session, monkeypatch
) -> None:
    async def fake_dense_retrieve(query: str, exhibit_id: str | None, top_k: int):
        del query, exhibit_id, top_k
        return []

    async def failing_sparse_retrieve(db, query: str, exhibit_id: str | None, top_k: int):
        del query, exhibit_id, top_k
        await db.execute(text("SELECT * FROM definitely_missing_table"))
        return []

    monkeypatch.setattr("app.services.retriever.dense_retrieve", fake_dense_retrieve)
    monkeypatch.setattr("app.services.retriever.sparse_retrieve", failing_sparse_retrieve)

    reranked, trace = await retrieve_candidates_with_trace(
        db=db_session,
        query="四羊方尊",
        exhibit_id=None,
        reranker=_IdentityReranker(),
    )

    assert reranked == []
    assert trace["final_context"] == []

    result = await db_session.execute(text("SELECT 1"))
    assert result.scalar() == 1
