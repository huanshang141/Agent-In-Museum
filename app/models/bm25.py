"""BM25统计信息模型.

存储BM25算法所需的统计信息:
- bm25_vocab: 词汇表和文档频率
- bm25_doc_stats: 文档长度统计
- bm25_term_freq: 文档词频统计
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class BM25Vocab(Base):
    """BM25词汇表.

    存储每个词项的文档频率(DF)。
    """

    __tablename__ = "bm25_vocab"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    term: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    doc_freq: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    def __repr__(self) -> str:
        return f"<BM25Vocab(term='{self.term}', doc_freq={self.doc_freq})>"


class BM25DocStats(Base):
    """BM25文档统计.

    存储每个文档的token数量。
    """

    __tablename__ = "bm25_doc_stats"

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        primary_key=True,
    )
    term_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    def __repr__(self) -> str:
        return f"<BM25DocStats(document_id='{self.document_id}', term_count={self.term_count})>"


class BM25TermFreq(Base):
    """BM25文档词频.

    存储每个文档中每个词的出现频率，用于支持幂等更新。
    """

    __tablename__ = "bm25_term_freq"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    term: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    freq: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    def __repr__(self) -> str:
        return f"<BM25TermFreq(document_id='{self.document_id}', term='{self.term}', freq={self.freq})>"


Vocab = BM25Vocab
DocStats = BM25DocStats
TermFreq = BM25TermFreq
