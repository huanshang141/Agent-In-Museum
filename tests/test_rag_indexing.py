import pytest
from sqlalchemy import select

from app.models.document import Document
from app.models.exhibit import Exhibit
from app.services.rag import index_document


@pytest.mark.asyncio
async def test_index_document_writes_l1_l2_and_l3_vectors(monkeypatch, db_session) -> None:
    vector_calls: list[dict] = []

    async def fake_embed_texts(texts: list[str]) -> list[list[float]]:
        return [[0.1, 0.2, 0.3] for _ in texts]

    async def fake_insert_vectors(
        *,
        ids: list[str],
        document_ids: list[str],
        exhibit_ids: list[str],
        contents: list[str],
        embeddings: list[list[float]],
    ) -> None:
        vector_calls.append(
            {
                "ids": ids,
                "document_ids": document_ids,
                "exhibit_ids": exhibit_ids,
                "contents": contents,
                "embeddings": embeddings,
            }
        )

    async def fake_update_bm25_stats(db, document_id: str, content: str) -> None:
        pass

    monkeypatch.setattr("app.services.embedding.embed_texts", fake_embed_texts)
    monkeypatch.setattr("app.services.rag.insert_vectors", fake_insert_vectors)
    monkeypatch.setattr("app.services.rag.update_document_bm25_stats", fake_update_bm25_stats)

    exhibit = Exhibit(name="四羊方尊", hall="青铜馆", description="展品")
    db_session.add(exhibit)
    await db_session.commit()
    await db_session.refresh(exhibit)

    await index_document(db_session, exhibit_id=exhibit.id, content="四羊方尊" * 800)

    result = await db_session.execute(select(Document).where(Document.exhibit_id == exhibit.id))
    docs = result.scalars().all()
    l1_doc_ids = {str(doc.id) for doc in docs if doc.level == 1}
    l2_doc_ids = {str(doc.id) for doc in docs if doc.level == 2}

    assert any(doc.level == 1 for doc in docs)
    assert any(doc.level == 2 for doc in docs)
    assert vector_calls
    all_insert_document_ids = [
        document_id for vector_call in vector_calls for document_id in vector_call["document_ids"]
    ]

    assert len(all_insert_document_ids) > 1
    assert all(doc_id for doc_id in all_insert_document_ids)
    assert set(all_insert_document_ids).issubset(l2_doc_ids)
    assert set(all_insert_document_ids).isdisjoint(l1_doc_ids)


@pytest.mark.asyncio
async def test_index_document_rolls_back_documents_when_vector_insert_fails(monkeypatch, db_session) -> None:
    async def fake_embed_texts(texts: list[str]) -> list[list[float]]:
        return [[0.1, 0.2, 0.3] for _ in texts]

    async def failing_insert_vectors(**_kwargs) -> None:
        raise RuntimeError("milvus unavailable")

    async def fake_update_bm25_stats(db, document_id: str, content: str) -> None:
        pass

    def fake_delete_vectors_by_id_sync(vector_ids: list[str]) -> None:
        pass

    monkeypatch.setattr("app.services.embedding.embed_texts", fake_embed_texts)
    monkeypatch.setattr("app.services.rag.insert_vectors", failing_insert_vectors)
    monkeypatch.setattr("app.services.rag.update_document_bm25_stats", fake_update_bm25_stats)
    monkeypatch.setattr("app.services.rag._delete_vectors_by_id_sync", fake_delete_vectors_by_id_sync)

    exhibit = Exhibit(name="错金银云纹铜犀尊", hall="青铜馆", description="展品")
    db_session.add(exhibit)
    await db_session.commit()
    await db_session.refresh(exhibit)
    exhibit_id = exhibit.id

    with pytest.raises(RuntimeError, match="milvus unavailable"):
        await index_document(db_session, exhibit_id=exhibit_id, content="铜犀尊" * 600)

    result = await db_session.execute(select(Document).where(Document.exhibit_id == exhibit_id))
    docs = result.scalars().all()
    assert docs == []
