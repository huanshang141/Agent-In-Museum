"""BM25检索引擎实现.

参考实现: docs/reference/RAG使用指南.md
使用标准BM25算法:
- k1: 词频饱和参数 (默认1.5)
- b: 文档长度归一化参数 (默认0.75)

公式:
score(D, Q) = Σ IDF(q_i) * [f(q_i, D) * (k1 + 1)] / [f(q_i, D) + k1 * (1 - b + b * |D| / avgdl)]

其中:
- IDF(q_i) = log((N - df(q_i) + 0.5) / (df(q_i) + 0.5) + 1)
- f(q_i, D): 词项在文档中的频率
- |D|: 文档长度（token数）
- avgdl: 平均文档长度
- N: 总文档数
- df(q_i): 包含该词的文档数
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import Protocol

from app.services.bm25_tokenizer import tokenize


class BM25StatsProvider(Protocol):
    """BM25统计信息提供者协议."""

    async def get_total_docs(self) -> int:
        """获取总文档数."""
        ...

    async def get_avg_doc_length(self) -> float:
        """获取平均文档长度."""
        ...

    async def get_doc_freq(self, term: str) -> int:
        """获取包含该词的文档数."""
        ...

    async def get_doc_length(self, document_id: str) -> int:
        """获取文档长度."""
        ...


@dataclass(slots=True)
class BM25Document:
    """BM25文档表示."""

    document_id: str
    content: str
    term_freq: Counter[str] = None  # type: ignore[assignment]
    length: int = 0

    def __post_init__(self):
        if self.term_freq is None:
            tokens = tokenize(self.content)
            self.term_freq = Counter(tokens)
            self.length = len(tokens)


@dataclass(slots=True)
class BM25Hit:
    """BM25检索结果."""

    document_id: str
    score: float
    content: str = ""
    matched_terms: list[str] = None  # type: ignore[assignment]

    def __post_init__(self):
        if self.matched_terms is None:
            self.matched_terms = []


class BM25Engine:
    """BM25检索引擎.

    参数:
        k1: 词频饱和参数，控制词频对评分的影响 (默认1.5)
        b: 文档长度归一化参数，控制文档长度的影响 (默认0.75)
              - b=0: 不进行长度归一化
              - b=1: 完全归一化
    """

    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b

    def calculate_idf(self, term: str, total_docs: int, doc_freq: int) -> float:
        """计算逆文档频率(IDF).

        使用BM25的IDF公式:
        IDF(q_i) = log((N - df(q_i) + 0.5) / (df(q_i) + 0.5) + 1)

        Args:
            term: 词项
            total_docs: 总文档数N
            doc_freq: 包含该词的文档数df

        Returns:
            IDF值
        """
        if doc_freq <= 0:
            # 如果词不在语料库中，给一个小的正IDF
            return math.log((total_docs + 0.5) / 0.5 + 1)

        numerator = total_docs - doc_freq + 0.5
        denominator = doc_freq + 0.5
        return math.log(numerator / denominator + 1)

    def calculate_score(
        self,
        query_terms: list[str],
        doc: BM25Document,
        total_docs: int,
        avg_doc_length: float,
        doc_freqs: dict[str, int],
    ) -> float:
        """计算文档的BM25分数.

        Args:
            query_terms: 查询词列表
            doc: BM25文档
            total_docs: 总文档数
            avg_doc_length: 平均文档长度
            doc_freqs: 各词的文档频率

        Returns:
            BM25分数
        """
        if not query_terms or doc.length == 0:
            return 0.0

        score = 0.0
        query_term_freq = Counter(query_terms)

        for term, query_tf in query_term_freq.items():
            # 获取词频
            term_freq_in_doc = doc.term_freq.get(term, 0)
            if term_freq_in_doc == 0:
                continue

            # 计算IDF
            df = doc_freqs.get(term, 0)
            idf = self.calculate_idf(term, total_docs, df)

            # 计算BM25分数
            # numerator = f(q_i, D) * (k1 + 1)
            numerator = term_freq_in_doc * (self.k1 + 1)

            # denominator = f(q_i, D) + k1 * (1 - b + b * |D| / avgdl)
            length_norm = doc.length / avg_doc_length if avg_doc_length > 0 else 1.0
            denominator = term_freq_in_doc + self.k1 * (1 - self.b + self.b * length_norm)

            # 考虑查询词频（多次出现的查询词增加权重）
            term_score = idf * (numerator / denominator) * query_tf
            score += term_score

        return score

    def rank_documents(
        self,
        query: str,
        documents: list[BM25Document],
        total_docs: int,
        avg_doc_length: float,
        doc_freqs: dict[str, int],
    ) -> list[BM25Hit]:
        """对文档进行BM25排序.

        Args:
            query: 查询字符串
            documents: 候选文档列表
            total_docs: 总文档数
            avg_doc_length: 平均文档长度
            doc_freqs: 各词的文档频率

        Returns:
            按BM25分数排序的结果列表
        """
        query_terms = tokenize(query)
        if not query_terms:
            return []

        hits: list[BM25Hit] = []
        for doc in documents:
            score = self.calculate_score(
                query_terms=query_terms,
                doc=doc,
                total_docs=total_docs,
                avg_doc_length=avg_doc_length,
                doc_freqs=doc_freqs,
            )

            if score > 0:
                matched_terms = [t for t in query_terms if t in doc.term_freq]
                hits.append(
                    BM25Hit(
                        document_id=doc.document_id,
                        score=score,
                        content=doc.content,
                        matched_terms=matched_terms,
                    )
                )

        # 按分数降序排序
        hits.sort(key=lambda x: x.score, reverse=True)
        return hits


# 全局引擎实例
_engine: BM25Engine | None = None


def get_bm25_engine(k1: float = 1.5, b: float = 0.75) -> BM25Engine:
    """获取全局BM25引擎实例."""
    global _engine
    if _engine is None:
        _engine = BM25Engine(k1=k1, b=b)
    return _engine
