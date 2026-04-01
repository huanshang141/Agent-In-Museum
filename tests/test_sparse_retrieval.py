"""BM25稀疏检索测试（jieba版）.

测试使用jieba进行中文分词的新实现。
"""

from __future__ import annotations

import uuid
from collections import Counter
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.bm25_engine import BM25Document, BM25Engine, BM25Hit
from app.services.bm25_stats import BM25Stats, BM25StatsManager
from app.services.bm25_tokenizer import (
    BM25Tokenizer,
    add_custom_word,
    get_tokenizer,
    tokenize,
)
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
                return_value={"四羊方尊": 5, "商代": 3, "青铜器": 4, "铸造": 2},
            ):
                results = await sparse_retrieve(db, query="四羊方尊", exhibit_id=None, top_k=2)

    assert len(results) <= 2
    assert all(isinstance(r, SparseHit) for r in results)
    # 分数应该是降序
    for i in range(len(results) - 1):
        assert results[i].score >= results[i + 1].score


@pytest.mark.asyncio
async def test_jieba_tokenizer_chinese() -> None:
    """测试jieba中文分词."""
    text = "自然语言处理"
    tokens = tokenize(text)

    # jieba应该识别"自然语言"作为一个词
    assert "自然语言" in tokens or "自然" in tokens or "处理" in tokens
    # 不再只是单字符
    assert len(tokens) < len(text)


@pytest.mark.asyncio
async def test_jieba_tokenizer_artifact_names() -> None:
    """测试jieba对文物名称的识别."""
    # 添加专业词汇
    add_custom_word("四羊方尊", freq=1000)

    text = "四羊方尊是商代青铜器"
    tokens = tokenize(text)

    # 应该识别"四羊方尊"作为一个整体
    assert "四羊方尊" in tokens


@pytest.mark.asyncio
async def test_jieba_tokenizer_english() -> None:
    """测试英文分词."""
    text = "Machine Learning"
    tokens = tokenize(text)

    assert "machine" in tokens
    assert "learning" in tokens


@pytest.mark.asyncio
async def test_jieba_tokenizer_mixed() -> None:
    """测试中英文混合分词."""
    text = "Python编程语言"
    tokens = tokenize(text)

    # Python作为英文被小写化
    assert "python" in tokens
    # 整体有分词结果即可（jieba可能把中英文连在一起处理）
    assert len(tokens) > 0


@pytest.mark.asyncio
async def test_jieba_tokenizer_complex_sentence() -> None:
    """测试复杂句子的分词."""
    text = "北京故宫博物院收藏了大量珍贵文物"
    tokens = tokenize(text)

    # jieba识别了"北京故宫博物院"作为一个整体，这很好
    # 或者可能分成"北京"、"故宫博物院"
    assert len(tokens) > 0
    # 检查是否包含主要内容词
    content = " ".join(tokens)
    assert "北京" in content or "故宫" in content or "博物院" in content
    assert "文物" in content or "珍贵" in content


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

    # 根据文档内容计算doc_freqs
    doc_freqs = {"四羊方尊": 1, "商代": 2, "青铜器": 2, "司母戊鼎": 1}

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


@pytest.mark.asyncio
async def test_tokenizer_singleton() -> None:
    """测试分词器单例."""
    tokenizer1 = get_tokenizer()
    tokenizer2 = get_tokenizer()

    assert tokenizer1 is tokenizer2


@pytest.mark.asyncio
async def test_tokenizer_custom_word() -> None:
    """测试添加自定义词汇."""
    # 添加专业术语
    add_custom_word("博物馆学", freq=1000)

    text = "博物馆学是研究博物馆的科学"
    tokens = tokenize(text)

    # 应该识别"博物馆学"作为一个整体
    assert "博物馆学" in tokens
