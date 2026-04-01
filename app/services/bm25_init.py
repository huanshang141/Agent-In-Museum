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
    - 必要的索引
    """
    from app.models.bm25 import BM25DocStats, BM25Vocab  # noqa: F401

    # 使用SQLAlchemy创建表
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # 创建额外的索引
    async with engine.begin() as conn:
        # 确保pg_trgm扩展存在（用于加速LIKE查询）
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))

        # 创建文档内容的trigram索引（加速稀疏检索候选集筛选）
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

        # 创建词汇表的索引
        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS idx_bm25_vocab_term
                ON bm25_vocab (term)
                """
            )
        )

        # 创建文档统计的外键索引
        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS idx_bm25_doc_stats_document_id
                ON bm25_doc_stats (document_id)
                """
            )
        )
