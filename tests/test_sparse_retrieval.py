from __future__ import annotations

import uuid

import pytest

from app.services.sparse_retrieval import SparseHit, sparse_retrieve


class _FakeResult:
    def __init__(self, rows: list[dict]) -> None:
        self._rows = rows

    def mappings(self) -> _FakeResult:
        return self

    def all(self) -> list[dict]:
        return self._rows


class _FakeSession:
    def __init__(self, rows: list[dict]) -> None:
        self.rows = rows
        self.statement = None
        self.params = None

    async def execute(self, statement, params):
        self.statement = statement
        self.params = params
        return _FakeResult(self.rows)


@pytest.mark.asyncio
async def test_sparse_retrieve_returns_ranked_l2_docs() -> None:
    exhibit_id = uuid.uuid4()
    rows = [
        {
            "document_id": str(uuid.uuid4()),
            "level": 2,
            "parent_id": str(uuid.uuid4()),
            "content": "四羊方尊是商代晚期青铜礼器。",
            "score": 0.79,
        },
        {
            "document_id": str(uuid.uuid4()),
            "level": 2,
            "parent_id": str(uuid.uuid4()),
            "content": "四羊方尊体现高超铸造工艺。",
            "score": 0.61,
        },
    ]
    db = _FakeSession(rows)

    results = await sparse_retrieve(db, query="四羊方尊", exhibit_id=str(exhibit_id), top_k=5)

    assert results
    assert all(isinstance(item, SparseHit) for item in results)
    assert all(item.level == 2 for item in results)
    assert results[0].score >= results[-1].score
    assert db.params["query"] == "四羊方尊"
    assert db.params["top_k"] == 5


@pytest.mark.asyncio
async def test_sparse_retrieve_skips_blank_query() -> None:
    db = _FakeSession([])

    results = await sparse_retrieve(db, query="   ", exhibit_id=None, top_k=5)

    assert results == []
    assert db.statement is None


@pytest.mark.asyncio
async def test_sparse_retrieve_omits_exhibit_filter_when_exhibit_id_missing() -> None:
    db = _FakeSession([])

    await sparse_retrieve(db, query="四羊方尊", exhibit_id=None, top_k=5)

    statement_text = str(db.statement)
    assert ":exhibit_id IS NULL" not in statement_text
    assert "exhibit_id = CAST(:exhibit_id AS uuid)" not in statement_text
    assert "exhibit_id" not in db.params
