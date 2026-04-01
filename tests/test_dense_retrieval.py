import pytest

from app.services.dense_retrieval import DenseHit, dense_retrieve


@pytest.mark.asyncio
async def test_dense_retrieve_returns_l2_candidates(monkeypatch) -> None:
    async def fake_embed_query(_query: str) -> list[float]:
        return [0.1, 0.2, 0.3]

    async def fake_search_vectors(_embedding: list[float], top_k: int, exhibit_id: str | None):
        assert top_k == 5
        assert exhibit_id == "exhibit-1"
        return [
            {"entity": {"document_id": "l2-doc-id", "content": "商代青铜礼器内容"}, "distance": 0.1},
            {"entity": {"document_id": "l2-doc-id-2", "content": "另一个文档内容"}, "distance": 0.3},
        ]

    monkeypatch.setattr("app.services.dense_retrieval.embed_query", fake_embed_query)
    monkeypatch.setattr("app.services.dense_retrieval.search_vectors", fake_search_vectors)

    hits = await dense_retrieve(query="商代礼器", exhibit_id="exhibit-1", top_k=5)

    assert hits
    assert all(isinstance(item, DenseHit) for item in hits)
    assert hits[0].document_id == "l2-doc-id"
    assert hits[0].content == "商代青铜礼器内容"
    assert hits[0].score > hits[1].score


@pytest.mark.asyncio
async def test_dense_retrieve_skips_malformed_rows(monkeypatch) -> None:
    async def fake_embed_query(_query: str) -> list[float]:
        return [0.1, 0.2]

    async def fake_search_vectors(_embedding: list[float], top_k: int, exhibit_id: str | None):
        return [{"distance": 0.2}, {"entity": {"document_id": "ok"}, "distance": 0.4}]

    monkeypatch.setattr("app.services.dense_retrieval.embed_query", fake_embed_query)
    monkeypatch.setattr("app.services.dense_retrieval.search_vectors", fake_search_vectors)

    hits = await dense_retrieve(query="青铜器", exhibit_id=None, top_k=3)

    assert [hit.document_id for hit in hits] == ["ok"]
