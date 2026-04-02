"""BM25统计信息管理.

管理BM25所需的统计信息:
- 词汇表 (bm25_vocab)
- 文档统计 (bm25_doc_stats)
- 文档词频 (bm25_term_freq)
- 全局统计 (总文档数、平均长度)
"""

from __future__ import annotations

import uuid
from collections import Counter

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bm25 import BM25DocStats, BM25TermFreq, BM25Vocab
from app.services.bm25_tokenizer import tokenize


class BM25Stats:
    """BM25全局统计信息."""

    __slots__ = ("total_docs", "avg_doc_length")

    def __init__(self, total_docs: int, avg_doc_length: float) -> None:
        self.total_docs = total_docs
        self.avg_doc_length = avg_doc_length


class BM25StatsManager:
    """BM25统计信息管理器."""

    def __init__(self, db: AsyncSession) -> None:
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
            stmt = stmt.where(Document.exhibit_id == uuid.UUID(exhibit_id))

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
        stmt = select(BM25Vocab.doc_freq).where(BM25Vocab.term == term)
        result = await self.db.execute(stmt)
        row = result.scalar_one_or_none()
        return row if row is not None else 0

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

        stmt = select(BM25Vocab.term, BM25Vocab.doc_freq).where(BM25Vocab.term.in_(terms))
        result = await self.db.execute(stmt)
        rows = result.all()
        return {row[0]: row[1] for row in rows}

    async def get_doc_length(self, document_id: str) -> int:
        """获取文档长度.

        Args:
            document_id: 文档ID

        Returns:
            文档长度（token数）
        """
        stmt = select(BM25DocStats.term_count).where(BM25DocStats.document_id == uuid.UUID(document_id))
        result = await self.db.execute(stmt)
        row = result.scalar_one_or_none()
        return row if row is not None else 0

    async def _get_existing_terms_for_doc(self, document_id: uuid.UUID) -> set[str]:
        """获取文档已有的词项集合.

        Args:
            document_id: 文档ID

        Returns:
            词项集合
        """
        stmt = select(BM25TermFreq.term).where(BM25TermFreq.document_id == document_id)
        result = await self.db.execute(stmt)
        rows = result.all()
        return {row[0] for row in rows}

    async def _update_vocab_doc_freq(self, term: str, delta: int) -> None:
        """更新词汇表中的文档频率.

        Args:
            term: 词项
            delta: 变化量（正数递增，负数递减）
        """
        if delta > 0:
            insert_stmt = pg_insert(BM25Vocab).values(term=term, doc_freq=delta)
            insert_stmt = insert_stmt.on_conflict_do_update(
                index_elements=["term"],
                set_={"doc_freq": BM25Vocab.doc_freq + delta, "updated_at": func.now()},
            )
            await self.db.execute(insert_stmt)
        else:
            select_stmt = select(BM25Vocab).where(BM25Vocab.term == term).with_for_update()
            result = await self.db.execute(select_stmt)
            vocab = result.scalar_one_or_none()
            if vocab:
                new_freq = vocab.doc_freq + delta
                if new_freq <= 0:
                    await self.db.execute(delete(BM25Vocab).where(BM25Vocab.term == term))
                else:
                    vocab.doc_freq = new_freq

    async def update_document_stats(self, document_id: str, content: str) -> None:
        """更新文档统计信息（幂等操作）.

        Args:
            document_id: 文档ID
            content: 文档内容
        """
        doc_uuid = uuid.UUID(document_id)
        tokens = tokenize(content)
        term_count = len(tokens)
        new_term_freq = Counter(tokens)
        new_terms = set(new_term_freq.keys())

        existing_terms = await self._get_existing_terms_for_doc(doc_uuid)

        terms_to_add = new_terms - existing_terms
        terms_to_remove = existing_terms - new_terms

        for term in terms_to_remove:
            await self._update_vocab_doc_freq(term, -1)

        for term in terms_to_add:
            await self._update_vocab_doc_freq(term, 1)

        await self.db.execute(delete(BM25TermFreq).where(BM25TermFreq.document_id == doc_uuid))

        if new_term_freq:
            term_freq_records = [
                BM25TermFreq(document_id=doc_uuid, term=term, freq=freq) for term, freq in new_term_freq.items()
            ]
            self.db.add_all(term_freq_records)

        stmt = pg_insert(BM25DocStats).values(
            document_id=doc_uuid,
            term_count=term_count,
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["document_id"],
            set_={"term_count": term_count, "updated_at": func.now()},
        )
        await self.db.execute(stmt)

    async def delete_document_stats(self, document_id: str) -> None:
        """删除文档统计信息并递减doc_freq.

        Args:
            document_id: 文档ID
        """
        doc_uuid = uuid.UUID(document_id)

        existing_terms = await self._get_existing_terms_for_doc(doc_uuid)

        for term in existing_terms:
            await self._update_vocab_doc_freq(term, -1)

        await self.db.execute(delete(BM25TermFreq).where(BM25TermFreq.document_id == doc_uuid))

        await self.db.execute(delete(BM25DocStats).where(BM25DocStats.document_id == doc_uuid))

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

        term_patterns = [f"%{term}%" for term in query_terms[:10]]

        exhibit_filter = ""
        params: dict[str, str | int | list[str]] = {"top_k": top_k, "patterns": term_patterns}

        if exhibit_id is not None:
            exhibit_filter = "AND exhibit_id = CAST(:exhibit_id AS uuid)"
            params["exhibit_id"] = exhibit_id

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
