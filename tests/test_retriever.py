import uuid

import pytest

from app.services.dense_retrieval import DenseHit
from app.services.retrieval_types import RetrievalCandidate
from app.services.retriever import retrieve_candidates
from app.services.sparse_retrieval import SparseHit


class _IdentityReranker:
    def rerank(self, query: str, candidates: list[RetrievalCandidate], top_n: int) -> list[RetrievalCandidate]:
        del query
        return candidates[:top_n]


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
