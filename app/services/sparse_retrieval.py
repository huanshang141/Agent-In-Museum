"""BM25稀疏检索服务.

使用BM25算法替代简单的PostgreSQL全文搜索.
参考实现: docs/reference/RAG使用指南.md

相比原实现的优势:
1. 使用BM25算法 - TF-IDF加权和文档长度归一化
2. 中英文混合分词 - 中文按字符，英文按单词
3. 全局语料库统计 - IDF基于整个语料库计算
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.database import engine
from app.services.bm25_engine import BM25Document, BM25Engine, BM25Hit
from app.services.bm25_stats import BM25StatsManager
from app.services.bm25_tokenizer import tokenize


@dataclass(slots=True)
class SparseHit:
    """稀疏检索结果."""

    document_id: str
    level: int
    score: float
    content: str
    parent_id: str | None


class BM25SparseRetriever:
    """BM25稀疏检索器."""

    def __init__(self, engine: BM25Engine | None = None):
        self.engine = engine or BM25Engine(k1=1.5, b=0.75)

    async def retrieve(
        self,
        db: AsyncSession,
        query: str,
        exhibit_id: str | None,
        top_k: int,
    ) -> list[SparseHit]:
        """执行BM25稀疏检索.

        Args:
            db: 数据库会话
            query: 查询字符串
            exhibit_id: 可选的展品ID过滤
            top_k: 返回结果数

        Returns:
            稀疏检索结果列表
        """
        if not query.strip():
            return []

        # 分词
        query_terms = tokenize(query)
        if not query_terms:
            return []

        # 获取统计管理器
        stats_manager = BM25StatsManager(db)

        # 获取全局统计
        stats = await stats_manager.get_stats(exhibit_id)
        if stats.total_docs == 0:
            return []

        # 快速筛选候选文档
        candidates = await stats_manager.search_candidate_documents(
            query_terms=query_terms,
            exhibit_id=exhibit_id,
            top_k=max(top_k * 3, 100),  # 多取一些用于精排
        )

        if not candidates:
            return []

        # 获取各词的文档频率
        unique_terms = list(set(query_terms))
        doc_freqs = await stats_manager.get_doc_freqs(unique_terms, exhibit_id)

        # 构建BM25文档对象
        bm25_docs = [BM25Document(document_id=doc_id, content=content) for doc_id, content in candidates]

        # 使用BM25排序
        hits = self.engine.rank_documents(
            query=query,
            documents=bm25_docs,
            total_docs=stats.total_docs,
            avg_doc_length=stats.avg_doc_length,
            doc_freqs=doc_freqs,
        )

        # 转换为SparseHit并返回top_k
        return self._to_sparse_hits(hits[:top_k])

    def _to_sparse_hits(self, hits: list[BM25Hit]) -> list[SparseHit]:
        """转换BM25Hit为SparseHit."""
        return [
            SparseHit(
                document_id=hit.document_id,
                level=2,
                score=hit.score,
                content=hit.content,
                parent_id=None,  # 后续可以从数据库查询
            )
            for hit in hits
        ]


# 全局检索器实例
_retriever: BM25SparseRetriever | None = None


def get_sparse_retriever() -> BM25SparseRetriever:
    """获取全局稀疏检索器实例."""
    global _retriever
    if _retriever is None:
        _retriever = BM25SparseRetriever()
    return _retriever


async def sparse_retrieve(
    db: AsyncSession,
    query: str,
    exhibit_id: str | None,
    top_k: int,
) -> list[SparseHit]:
    """BM25稀疏检索入口函数.

    此函数保持与原接口兼容，但内部使用BM25算法.

    Args:
        db: 数据库会话
        query: 查询字符串
        exhibit_id: 可选的展品ID过滤
        top_k: 返回结果数

    Returns:
        稀疏检索结果列表
    """
    retriever = get_sparse_retriever()
    return await retriever.retrieve(db, query, exhibit_id, top_k)


async def ensure_sparse_index() -> None:
    """确保稀疏检索所需的索引存在.

    创建必要的GIN索引加速LIKE查询.
    """
    if engine.dialect.name != "postgresql":
        return

    from sqlalchemy import text

    # 创建内容搜索的GIN索引（使用trigram扩展）
    async with engine.begin() as connection:
        # 确保pg_trgm扩展存在
        await connection.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))

        # 创建trigram索引加速LIKE查询
        await connection.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS idx_documents_l2_content_trgm
                ON documents
                USING gin (content gin_trgm_ops)
                WHERE level = 2
                """
            )
        )


async def update_document_bm25_stats(
    db: AsyncSession,
    document_id: str,
    content: str,
) -> None:
    """更新文档的BM25统计信息.

    在文档入库时调用，更新词汇表和文档统计.

    Args:
        db: 数据库会话
        document_id: 文档ID
        content: 文档内容
    """
    stats_manager = BM25StatsManager(db)
    await stats_manager.update_document_stats(document_id, content)
