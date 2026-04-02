"""BM25数据库初始化.

在应用启动时创建BM25相关的表和索引.
"""

from __future__ import annotations

from sqlalchemy import text

from app.database import Base, engine


async def init_bm25_tables() -> None:
    """初始化BM25相关的表.

    创建:
    - bm25_vocab: 词汇表
    - bm25_doc_stats: 文档统计表
    - bm25_term_freq: 文档词频表
    - 必要的索引
    """
    from app.models.bm25 import BM25DocStats, BM25TermFreq, BM25Vocab  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))

        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS idx_documents_l2_content_trgm
                ON documents
                USING gin (content gin_trgm_ops)
                WHERE level = 2
                """
            )
        )

        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS idx_bm25_vocab_term
                ON bm25_vocab (term)
                """
            )
        )

        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS idx_bm25_doc_stats_document_id
                ON bm25_doc_stats (document_id)
                """
            )
        )

        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS idx_bm25_term_freq_document_id
                ON bm25_term_freq (document_id)
                """
            )
        )

        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS idx_bm25_term_freq_term
                ON bm25_term_freq (term)
                """
            )
        )

        await conn.execute(
            text(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_bm25_term_freq_doc_term
                ON bm25_term_freq (document_id, term)
                """
            )
        )
