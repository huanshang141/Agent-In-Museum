"""BM25统计信息管理.

管理BM25所需的统计信息:
- 词汇表 (bm25_vocab)
- 文档统计 (bm25_doc_stats)
- 全局统计 (总文档数、平均长度)
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.bm25_tokenizer import tokenize


@dataclass(slots=True)
class BM25Stats:
    """BM25全局统计信息."""

    total_docs: int
    avg_doc_length: float


class BM25StatsManager:
    """BM25统计信息管理器."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_total_docs(self, exhibit_id: str | None = None) -> int:
        """获取总文档数.

        Args:
            exhibit_id: 可选的展品ID过滤

        Returns:
            总文档数
        """
        from app.models.document import Document

        stmt = select(func.count(Document.id)).where(Document.level == 2)
        if exhibit_id is not None:
            from uuid import UUID

            stmt = stmt.where(Document.exhibit_id == UUID(exhibit_id))

        result = await self.db.execute(stmt)
        return result.scalar() or 0

    async def get_avg_doc_length(self, exhibit_id: str | None = None) -> float:
        """获取平均文档长度.

        Args:
            exhibit_id: 可选的展品ID过滤

        Returns:
            平均文档长度
        """
        from sqlalchemy import text

        exhibit_filter = ""
        params: dict[str, str] = {}
        if exhibit_id is not None:
            exhibit_filter = "AND d.exhibit_id = CAST(:exhibit_id AS uuid)"
            params["exhibit_id"] = exhibit_id

        stmt = text(
            f"""
            SELECT COALESCE(AVG(ds.term_count), 0.0) as avg_length
            FROM bm25_doc_stats ds
            JOIN documents d ON ds.document_id = d.id
            WHERE d.level = 2 {exhibit_filter}
            """
        )

        result = await self.db.execute(stmt, params)
        row = result.mappings().first()
        return float(row["avg_length"]) if row else 0.0

    async def get_doc_freq(self, term: str, exhibit_id: str | None = None) -> int:
        """获取包含该词的文档数.

        Args:
            term: 词项
            exhibit_id: 可选的展品ID过滤

        Returns:
            文档频率
        """
        from sqlalchemy import text

        params: dict[str, str] = {"term": term}

        stmt = text(
            """
            SELECT COALESCE(SUM(v.doc_freq), 0) as freq
            FROM bm25_vocab v
            WHERE v.term = :term
            """
        )

        result = await self.db.execute(stmt, params)
        row = result.mappings().first()
        return int(row["freq"]) if row else 0

    async def get_doc_freqs(self, terms: list[str], exhibit_id: str | None = None) -> dict[str, int]:
        """批量获取文档频率.

        Args:
            terms: 词项列表
            exhibit_id: 可选的展品ID过滤

        Returns:
            词到文档频率的映射
        """
        if not terms:
            return {}

        from sqlalchemy import text

        params: dict[str, list[str]] = {"terms": terms}

        stmt = text(
            """
            SELECT v.term, v.doc_freq
            FROM bm25_vocab v
            WHERE v.term = ANY(:terms)
            """
        )

        result = await self.db.execute(stmt, params)
        rows = result.mappings().all()
        return {str(row["term"]): int(row["doc_freq"]) for row in rows}

    async def get_doc_length(self, document_id: str) -> int:
        """获取文档长度.

        Args:
            document_id: 文档ID

        Returns:
            文档长度（token数）
        """
        from sqlalchemy import text

        stmt = text(
            "SELECT COALESCE(term_count, 0) as length FROM bm25_doc_stats WHERE document_id = CAST(:doc_id AS uuid)"
        )
        result = await self.db.execute(stmt, {"doc_id": document_id})
        row = result.mappings().first()
        return int(row["length"]) if row else 0

    async def update_document_stats(self, document_id: str, content: str) -> None:
        """更新文档统计信息.

        Args:
            document_id: 文档ID
            content: 文档内容
        """
        from uuid import UUID

        tokens = tokenize(content)
        term_count = len(tokens)
        term_freq = Counter(tokens)

        # 更新文档长度统计
        from app.models.bm25 import BM25DocStats

        stmt = pg_insert(BM25DocStats).values(
            document_id=UUID(document_id),
            term_count=term_count,
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["document_id"],
            set_={"term_count": term_count, "updated_at": func.now()},
        )
        await self.db.execute(stmt)

        # 更新词汇表和词频
        from app.models.bm25 import BM25Vocab

        for term, _freq in term_freq.items():
            # 增加词汇表中的文档频率
            vocab_stmt = pg_insert(BM25Vocab).values(term=term, doc_freq=1)
            vocab_stmt = vocab_stmt.on_conflict_do_update(
                index_elements=["term"],
                set_={"doc_freq": BM25Vocab.doc_freq + 1, "updated_at": func.now()},
            )
            await self.db.execute(vocab_stmt)

    async def delete_document_stats(self, document_id: str) -> None:
        """删除文档统计信息.

        Args:
            document_id: 文档ID
        """
        from uuid import UUID

        from app.models.bm25 import BM25DocStats

        # 删除文档统计
        stmt = delete(BM25DocStats).where(BM25DocStats.document_id == UUID(document_id))
        await self.db.execute(stmt)

    async def get_stats(self, exhibit_id: str | None = None) -> BM25Stats:
        """获取全局统计信息.

        Args:
            exhibit_id: 可选的展品ID过滤

        Returns:
            BM25全局统计
        """
        total_docs = await self.get_total_docs(exhibit_id)
        avg_length = await self.get_avg_doc_length(exhibit_id)
        return BM25Stats(total_docs=total_docs, avg_doc_length=avg_length)

    async def search_candidate_documents(
        self,
        query_terms: list[str],
        exhibit_id: str | None,
        top_k: int = 100,
    ) -> list[tuple[str, str]]:
        """搜索包含查询词的候选文档.

        使用PostgreSQL全文检索快速筛选候选集，然后用BM25精排.

        Args:
            query_terms: 查询词列表
            exhibit_id: 可选的展品ID过滤
            top_k: 最大候选数

        Returns:
            (document_id, content)列表
        """
        from sqlalchemy import text

        if not query_terms:
            return []

        # 构建查询条件: 至少包含一个查询词
        # 使用简单的OR匹配来快速筛选
        term_patterns = [f"%{term}%" for term in query_terms[:10]]  # 限制词数避免过慢

        exhibit_filter = ""
        params: dict[str, str | int | list[str]] = {"top_k": top_k, "patterns": term_patterns}

        if exhibit_id is not None:
            exhibit_filter = "AND exhibit_id = CAST(:exhibit_id AS uuid)"
            params["exhibit_id"] = exhibit_id

        # 使用LIKE进行快速筛选（PostgreSQL会使用索引）
        conditions = " OR ".join([f"content ILIKE :pattern_{i}" for i in range(len(term_patterns))])
        for i, pattern in enumerate(term_patterns):
            params[f"pattern_{i}"] = pattern

        stmt = text(
            f"""
            SELECT id::text as document_id, content
            FROM documents
            WHERE level = 2
              {exhibit_filter}
              AND ({conditions})
            ORDER BY created_at DESC
            LIMIT :top_k
            """
        )

        result = await self.db.execute(stmt, params)
        rows = result.mappings().all()
        return [(str(row["document_id"]), str(row["content"])) for row in rows]
