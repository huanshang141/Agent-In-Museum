from __future__ import annotations

from dataclasses import dataclass

from app.services.embedding import embed_query
from app.services.milvus import search_vectors


@dataclass(slots=True)
class DenseHit:
    document_id: str
    score: float
    content: str = ""


async def dense_retrieve(query: str, exhibit_id: str | None, top_k: int) -> list[DenseHit]:
    if not query.strip():
        return []

    embedding = await embed_query(query)
    rows = await search_vectors(embedding, top_k=max(top_k, 1), exhibit_id=exhibit_id)

    hits: list[DenseHit] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        entity = row.get("entity")
        if not isinstance(entity, dict):
            continue
        document_id = entity.get("document_id")
        if document_id is None:
            continue
        distance = float(row.get("distance", 1.0))
        content = entity.get("content", "")
        hits.append(DenseHit(document_id=str(document_id), score=1 - distance, content=str(content) if content else ""))

    return hits
