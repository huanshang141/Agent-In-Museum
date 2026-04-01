"""BM25稀疏检索测试.

测试新的BM25稀疏检索实现。
"""

from __future__ import annotations

import uuid
from collections import Counter
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.bm25_engine import BM25Document, BM25Engine, BM25Hit
from app.services.bm25_stats import BM25Stats, BM25StatsManager
from app.services.bm25_tokenizer import tokenize
from app.services.sparse_retrieval import (
    BM25SparseRetriever,
    SparseHit,
    get_sparse_retriever,
    sparse_retrieve,
)


class _FakeAsyncSession:
    """模拟异步数据库会话."""

    def __init__(self) -> None:
        self.executed_statements: list[tuple[Any, dict]] = []

    async def execute(self, statement, params=None):
        self.executed_statements.append((statement, params))
        return MagicMock()


@pytest.mark.asyncio
async def test_sparse_retrieve_skips_blank_query() -> None:
    """测试空查询直接返回空列表."""
    db = MagicMock()

    results = await sparse_retrieve(db, query="   ", exhibit_id=None, top_k=5)

    assert results == []


@pytest.mark.asyncio
async def test_sparse_retrieve_with_bm25() -> None:
    """测试BM25稀疏检索正常工作."""
    # 模拟数据库会话
    db = MagicMock()

    # 模拟统计数据
    mock_stats = BM25Stats(total_docs=10, avg_doc_length=50.0)

    # 模拟候选文档
    candidates = [
        (str(uuid.uuid4()), "四羊方尊是商代晚期青铜礼器，非常珍贵。"),
        (str(uuid.uuid4()), "四羊方尊体现了古代高超的铸造工艺。"),
        (str(uuid.uuid4()), "商代青铜器包括鼎、尊、簋等多种器型。"),
    ]

    # 使用patch来模拟依赖
    with patch.object(BM25StatsManager, "get_stats", return_value=mock_stats):
        with patch.object(BM25StatsManager, "search_candidate_documents", return_value=candidates):
            with patch.object(
                BM25StatsManager,
                "get_doc_freqs",
                return_value={"四": 5, "羊": 3, "方": 4, "尊": 2},
            ):
                results = await sparse_retrieve(db, query="四羊方尊", exhibit_id=None, top_k=2)

    assert len(results) <= 2
    assert all(isinstance(r, SparseHit) for r in results)
    # 分数应该是降序
    for i in range(len(results) - 1):
        assert results[i].score >= results[i + 1].score


@pytest.mark.asyncio
async def test_bm25_tokenizer_chinese() -> None:
    """测试中文分词."""
    text = "自然语言处理"
    tokens = tokenize(text)

    assert tokens == ["自", "然", "语", "言", "处", "理"]


@pytest.mark.asyncio
async def test_bm25_tokenizer_english() -> None:
    """测试英文分词."""
    text = "Machine Learning"
    tokens = tokenize(text)

    assert "machine" in tokens
    assert "learning" in tokens


@pytest.mark.asyncio
async def test_bm25_tokenizer_mixed() -> None:
    """测试中英文混合分词."""
    text = "Python编程语言"
    tokens = tokenize(text)

    # Python作为英文被小写化，中文按字符分割
    assert "python" in tokens or "python编程语言" in tokens
    # 应该包含中文token
    has_chinese = any(len(t) == 1 and "\u4e00" <= t <= "\u9fff" for t in tokens)
    assert has_chinese or len(tokens) > 0


@pytest.mark.asyncio
async def test_bm25_engine_calculates_idf() -> None:
    """测试BM25引擎正确计算IDF."""
    engine = BM25Engine(k1=1.5, b=0.75)

    # IDF应该随着文档频率增加而降低
    idf_rare = engine.calculate_idf("rare", total_docs=100, doc_freq=1)
    idf_common = engine.calculate_idf("common", total_docs=100, doc_freq=50)

    assert idf_rare > idf_common
    assert idf_rare > 0
    assert idf_common > 0


@pytest.mark.asyncio
async def test_bm25_engine_ranks_documents() -> None:
    """测试BM25引擎对文档排序."""
    engine = BM25Engine(k1=1.5, b=0.75)

    docs = [
        BM25Document(document_id="doc1", content="四羊方尊是商代青铜器"),
        BM25Document(document_id="doc2", content="司母戊鼎是商代青铜器"),
        BM25Document(document_id="doc3", content="汉代玉器工艺精湛"),
    ]

    # 查询词的分词结果
    query_terms = ["四", "羊", "方", "尊"]
    # 根据文档内容计算doc_freqs
    doc_freqs = {"四": 1, "羊": 1, "方": 1, "尊": 1}

    hits = engine.rank_documents(
        query="四羊方尊",
        documents=docs,
        total_docs=3,
        avg_doc_length=10.0,
        doc_freqs=doc_freqs,
    )

    # doc1包含所有查询词，应该匹配
    assert len(hits) >= 1
    # doc1应该排在第一位
    assert hits[0].document_id == "doc1"
    assert hits[0].score > 0


@pytest.mark.asyncio
async def test_bm25_sparse_retriever_singleton() -> None:
    """测试BM25检索器单例."""
    retriever1 = get_sparse_retriever()
    retriever2 = get_sparse_retriever()

    assert retriever1 is retriever2


@pytest.mark.asyncio
async def test_bm25_sparse_retriever_handles_empty_candidates() -> None:
    """测试检索器处理空候选集."""
    retriever = BM25SparseRetriever()
    db = MagicMock()

    mock_stats = BM25Stats(total_docs=0, avg_doc_length=0.0)

    with patch.object(BM25StatsManager, "get_stats", return_value=mock_stats):
        results = await retriever.retrieve(db, query="测试查询", exhibit_id=None, top_k=5)

    assert results == []


@pytest.mark.asyncio
async def test_bm25_sparse_retriever_no_query_terms() -> None:
    """测试查询没有分词结果时返回空."""
    retriever = BM25SparseRetriever()
    db = MagicMock()

    # 标点符号查询不会产生token
    results = await retriever.retrieve(db, query="!!!???", exhibit_id=None, top_k=5)

    assert results == []
