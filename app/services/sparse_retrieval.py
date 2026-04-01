from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import engine


@dataclass(slots=True)
class SparseHit:
    document_id: str
    level: int
    score: float
    content: str
    parent_id: str | None


async def sparse_retrieve(db: AsyncSession, query: str, exhibit_id: str | None, top_k: int) -> list[SparseHit]:
    if not query.strip():
        return []

    exhibit_filter = ""
    params: dict[str, str | int] = {
        "query": query,
        "top_k": max(top_k, 1),
    }
    if exhibit_id is not None:
        exhibit_filter = "\n          AND exhibit_id = CAST(:exhibit_id AS uuid)"
        params["exhibit_id"] = exhibit_id

    statement = text(
        f"""
        SELECT
            id::text AS document_id,
            level,
            parent_id::text AS parent_id,
            content,
            ts_rank_cd(to_tsvector('simple', content), plainto_tsquery('simple', :query)) AS score
        FROM documents
        WHERE level = 2
          {exhibit_filter}
          AND to_tsvector('simple', content) @@ plainto_tsquery('simple', :query)
        ORDER BY score DESC, created_at ASC
        LIMIT :top_k
        """
    )

    result = await db.execute(statement, params)
    rows = result.mappings().all()
    return [
        SparseHit(
            document_id=str(row["document_id"]),
            level=int(row["level"]),
            score=float(row["score"]),
            content=str(row["content"]),
            parent_id=str(row["parent_id"]) if row["parent_id"] is not None else None,
        )
        for row in rows
    ]


async def ensure_sparse_index() -> None:
    if engine.dialect.name != "postgresql":
        return

    statement = text(
        """
        CREATE INDEX IF NOT EXISTS idx_documents_l2_fts
        ON documents
        USING GIN (to_tsvector('simple', content))
        WHERE level = 2
        """
    )

    async with engine.begin() as connection:
        await connection.execute(statement)
