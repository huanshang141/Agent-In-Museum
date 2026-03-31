# Phase 2 Industrial RAG Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 在现有 Phase 1 基础上落地三级滑窗分块、PostgreSQL L1/L2 级联存储、BM25 稀疏检索 + 稠密检索双路召回、RRF 融合与可插拔 Rerank，显著提升专有名词命中与回答信息密度。

**Architecture:** 索引阶段将展品文本切成 L1/L2/L3 三层，L1/L2 持久化在 PostgreSQL `documents` 表并维护父子关系，L3 仅向量化后存入 Milvus 且挂到 L2。查询阶段并行执行 dense 与 sparse 检索，在应用层通过 RRF 融合，再进入可插拔 Rerank 接口，最终返回高相关上下文给 `generate_answer`。

**Tech Stack:** FastAPI, SQLAlchemy Async, PostgreSQL Full-Text Search, Milvus, LangChain, Pytest, Ruff, uv

---

### Task 1: 三层滑窗分块器与配置参数

**Files:**
- Modify: `app/config.py`
- Create: `app/services/chunking.py`
- Test: `tests/test_chunking.py`

**Step 1: Write the failing test**

```python
from app.services.chunking import ChunkConfig, HierarchicalChunks, build_hierarchical_chunks


def test_build_hierarchical_chunks_returns_three_levels_and_parent_links() -> None:
    text = "四羊方尊" * 600
    config = ChunkConfig(l1_window=1200, l1_overlap=240, l2_window=420, l2_overlap=100, l3_window=160, l3_overlap=40)

    chunks: HierarchicalChunks = build_hierarchical_chunks(text, config)

    assert chunks.l1
    assert chunks.l2
    assert chunks.l3
    l1_ids = {c.chunk_id for c in chunks.l1}
    l2_ids = {c.chunk_id for c in chunks.l2}
    assert all(c.parent_chunk_id in l1_ids for c in chunks.l2)
    assert all(c.parent_chunk_id in l2_ids for c in chunks.l3)
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_chunking.py::test_build_hierarchical_chunks_returns_three_levels_and_parent_links -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.services.chunking'`

**Step 3: Write minimal implementation**

```python
# app/services/chunking.py
from dataclasses import dataclass
import uuid


@dataclass(slots=True)
class ChunkConfig:
    l1_window: int = 1200
    l1_overlap: int = 240
    l2_window: int = 420
    l2_overlap: int = 100
    l3_window: int = 160
    l3_overlap: int = 40


@dataclass(slots=True)
class ChunkUnit:
    chunk_id: str
    text: str
    start: int
    end: int
    parent_chunk_id: str | None = None


@dataclass(slots=True)
class HierarchicalChunks:
    l1: list[ChunkUnit]
    l2: list[ChunkUnit]
    l3: list[ChunkUnit]


def _slide(text: str, window: int, overlap: int) -> list[tuple[int, int, str]]:
    if not text.strip():
        return []
    step = max(window - overlap, 1)
    out: list[tuple[int, int, str]] = []
    i = 0
    n = len(text)
    while i < n:
        j = min(i + window, n)
        piece = text[i:j].strip()
        if piece:
            out.append((i, j, piece))
        if j == n:
            break
        i += step
    return out


def build_hierarchical_chunks(text: str, config: ChunkConfig) -> HierarchicalChunks:
    # minimal, deterministic id generation can be improved later
    l1: list[ChunkUnit] = []
    l2: list[ChunkUnit] = []
    l3: list[ChunkUnit] = []
    for s1, e1, t1 in _slide(text, config.l1_window, config.l1_overlap):
        l1_id = str(uuid.uuid4())
        l1.append(ChunkUnit(chunk_id=l1_id, text=t1, start=s1, end=e1))
        for s2, e2, t2 in _slide(t1, config.l2_window, config.l2_overlap):
            l2_id = str(uuid.uuid4())
            l2.append(ChunkUnit(chunk_id=l2_id, text=t2, start=s1 + s2, end=s1 + e2, parent_chunk_id=l1_id))
            for s3, e3, t3 in _slide(t2, config.l3_window, config.l3_overlap):
                l3.append(
                    ChunkUnit(
                        chunk_id=str(uuid.uuid4()),
                        text=t3,
                        start=s1 + s2 + s3,
                        end=s1 + s2 + e3,
                        parent_chunk_id=l2_id,
                    )
                )
    return HierarchicalChunks(l1=l1, l2=l2, l3=l3)
```

`app/config.py` add knobs:

```python
    rag_l1_window: int = 1200
    rag_l1_overlap: int = 240
    rag_l2_window: int = 420
    rag_l2_overlap: int = 100
    rag_l3_window: int = 160
    rag_l3_overlap: int = 40
```

**Step 4: Run tests to verify pass**

Run: `uv run pytest tests/test_chunking.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/config.py app/services/chunking.py tests/test_chunking.py
git commit -m "feat: add hierarchical sliding window chunking"
```

---

### Task 2: 分层索引写入（L1/L2 -> PostgreSQL, L3 -> Milvus）

**Files:**
- Modify: `app/services/rag.py`
- Test: `tests/test_rag_indexing.py`

**Step 1: Write the failing test**

```python
import uuid

import pytest

from app.services.rag import index_document


@pytest.mark.asyncio
async def test_index_document_writes_l1_l2_and_l3_vectors(monkeypatch, db_session):
    calls = {"insert_vectors": 0}

    async def fake_embed_texts(texts: list[str]) -> list[list[float]]:
        return [[0.1, 0.2, 0.3] for _ in texts]

    async def fake_insert_vectors(**kwargs):
        calls["insert_vectors"] += 1
        assert kwargs["document_ids"]

    monkeypatch.setattr("app.services.rag.embed_texts", fake_embed_texts)
    monkeypatch.setattr("app.services.rag.insert_vectors", fake_insert_vectors)

    exhibit_id = uuid.uuid4()
    await index_document(db_session, exhibit_id=exhibit_id, content="青铜器" * 800)

    assert calls["insert_vectors"] >= 1
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_rag_indexing.py::test_index_document_writes_l1_l2_and_l3_vectors -v`
Expected: FAIL because current `index_document` only writes one flat chunk

**Step 3: Write minimal implementation**

在 `index_document` 中替换单文档写入流程：

```python
chunks = build_hierarchical_chunks(content, ChunkConfig(...from settings...))

# 1) persist L1
# 2) persist L2 with parent_id -> L1
# 3) embed L3 texts in batch
# 4) insert L3 vectors to Milvus with document_id mapped to owning L2.id
```

并保持错误回滚策略：Milvus 或 embedding 失败时，删除本次事务写入的 `documents`。

**Step 4: Run tests to verify pass**

Run: `uv run pytest tests/test_rag_indexing.py tests/test_rag.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/services/rag.py tests/test_rag_indexing.py tests/test_rag.py
git commit -m "feat: index hierarchical chunks into pg and milvus"
```

---

### Task 3: PostgreSQL 稀疏检索（BM25 风格）

**Files:**
- Create: `app/services/sparse_retrieval.py`
- Modify: `app/main.py`
- Test: `tests/test_sparse_retrieval.py`

**Step 1: Write the failing test**

```python
import pytest

from app.services.sparse_retrieval import sparse_retrieve


@pytest.mark.asyncio
async def test_sparse_retrieve_returns_ranked_l2_docs(db_session, seeded_documents):
    results = await sparse_retrieve(db_session, query="四羊方尊", exhibit_id=seeded_documents.exhibit_id, top_k=5)
    assert results
    assert all(item.level == 2 for item in results)
    assert results[0].score >= results[-1].score
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_sparse_retrieval.py::test_sparse_retrieve_returns_ranked_l2_docs -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write minimal implementation**

```python
# app/services/sparse_retrieval.py
from dataclasses import dataclass
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(slots=True)
class SparseHit:
    document_id: str
    level: int
    score: float
    content: str
    parent_id: str | None


async def sparse_retrieve(db: AsyncSession, query: str, exhibit_id: str | None, top_k: int) -> list[SparseHit]:
    sql = text(
        """
        SELECT
            id::text AS document_id,
            level,
            parent_id::text AS parent_id,
            content,
            ts_rank_cd(to_tsvector('simple', content), plainto_tsquery('simple', :query)) AS score
        FROM documents
        WHERE level = 2
          AND (:exhibit_id IS NULL OR exhibit_id = CAST(:exhibit_id AS uuid))
          AND to_tsvector('simple', content) @@ plainto_tsquery('simple', :query)
        ORDER BY score DESC, created_at ASC
        LIMIT :top_k
        """
    )
    rows = (await db.execute(sql, {"query": query, "exhibit_id": exhibit_id, "top_k": top_k})).mappings().all()
    return [SparseHit(**row) for row in rows]
```

在 `app/main.py` 启动时增加索引保障（幂等）：

```python
CREATE INDEX IF NOT EXISTS idx_documents_l2_fts
ON documents
USING GIN (to_tsvector('simple', content))
WHERE level = 2;
```

**Step 4: Run tests to verify pass**

Run: `uv run pytest tests/test_sparse_retrieval.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/services/sparse_retrieval.py app/main.py tests/test_sparse_retrieval.py
git commit -m "feat: add postgres sparse retrieval for level-2 chunks"
```

---

### Task 4: 稠密检索封装与 L3->L2 回溯

**Files:**
- Create: `app/services/dense_retrieval.py`
- Test: `tests/test_dense_retrieval.py`

**Step 1: Write the failing test**

```python
import pytest

from app.services.dense_retrieval import dense_retrieve


@pytest.mark.asyncio
async def test_dense_retrieve_returns_l2_candidates(monkeypatch):
    async def fake_embed_query(_query: str) -> list[float]:
        return [0.1, 0.2, 0.3]

    async def fake_search_vectors(_emb: list[float], top_k: int, exhibit_id: str | None):
        return [{"entity": {"document_id": "l2-doc-id"}, "distance": 0.1}]

    monkeypatch.setattr("app.services.dense_retrieval.embed_query", fake_embed_query)
    monkeypatch.setattr("app.services.dense_retrieval.search_vectors", fake_search_vectors)

    hits = await dense_retrieve(query="商代礼器", exhibit_id="abc", top_k=5)
    assert hits
    assert hits[0].document_id == "l2-doc-id"
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_dense_retrieval.py::test_dense_retrieve_returns_l2_candidates -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write minimal implementation**

```python
# app/services/dense_retrieval.py
from dataclasses import dataclass

from app.services.embedding import embed_query
from app.services.milvus import search_vectors


@dataclass(slots=True)
class DenseHit:
    document_id: str
    score: float


async def dense_retrieve(query: str, exhibit_id: str | None, top_k: int) -> list[DenseHit]:
    emb = await embed_query(query)
    rows = await search_vectors(emb, top_k=top_k, exhibit_id=exhibit_id)
    out: list[DenseHit] = []
    for row in rows:
        entity = row.get("entity") if isinstance(row, dict) else None
        if not isinstance(entity, dict):
            continue
        doc_id = entity.get("document_id")
        if not doc_id:
            continue
        distance = float(row.get("distance", 1.0))
        out.append(DenseHit(document_id=str(doc_id), score=1.0 - distance))
    return out
```

**Step 4: Run tests to verify pass**

Run: `uv run pytest tests/test_dense_retrieval.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/services/dense_retrieval.py tests/test_dense_retrieval.py
git commit -m "feat: add dense retrieval wrapper for milvus hits"
```

---

### Task 5: RRF 融合器与统一候选结构

**Files:**
- Create: `app/services/retrieval_types.py`
- Create: `app/services/fusion.py`
- Test: `tests/test_fusion.py`

**Step 1: Write the failing test**

```python
from app.services.fusion import rrf_fuse
from app.services.retrieval_types import RetrievalCandidate


def test_rrf_fuse_accumulates_scores_across_sources() -> None:
    dense = [
        RetrievalCandidate(document_id="a", source="dense", rank=1, score=0.9),
        RetrievalCandidate(document_id="b", source="dense", rank=2, score=0.8),
    ]
    sparse = [
        RetrievalCandidate(document_id="b", source="sparse", rank=1, score=1.2),
        RetrievalCandidate(document_id="a", source="sparse", rank=2, score=0.7),
    ]

    fused = rrf_fuse(dense, sparse, k=60)

    assert fused[0].document_id in {"a", "b"}
    assert len(fused) == 2
    assert fused[0].rrf_score >= fused[1].rrf_score
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_fusion.py::test_rrf_fuse_accumulates_scores_across_sources -v`
Expected: FAIL with missing module

**Step 3: Write minimal implementation**

```python
# app/services/retrieval_types.py
from dataclasses import dataclass, field


@dataclass(slots=True)
class RetrievalCandidate:
    document_id: str
    source: str
    rank: int
    score: float
    content: str = ""
    parent_id: str | None = None
    rrf_score: float = 0.0
    meta: dict[str, str | int | float] = field(default_factory=dict)
```

```python
# app/services/fusion.py
from app.services.retrieval_types import RetrievalCandidate


def rrf_fuse(*ranked_lists: list[RetrievalCandidate], k: int = 60) -> list[RetrievalCandidate]:
    merged: dict[str, RetrievalCandidate] = {}
    for ranked in ranked_lists:
        for index, item in enumerate(ranked, start=1):
            bonus = 1.0 / (k + index)
            if item.document_id not in merged:
                merged[item.document_id] = RetrievalCandidate(**item.__dict__)
                merged[item.document_id].rrf_score = 0.0
            merged[item.document_id].rrf_score += bonus
    return sorted(merged.values(), key=lambda x: x.rrf_score, reverse=True)
```

**Step 4: Run tests to verify pass**

Run: `uv run pytest tests/test_fusion.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/services/retrieval_types.py app/services/fusion.py tests/test_fusion.py
git commit -m "feat: add rrf fusion for hybrid retrieval results"
```

---

### Task 6: 可插拔 Rerank 接口（Noop + Heuristic）

**Files:**
- Create: `app/services/rerank.py`
- Test: `tests/test_rerank.py`

**Step 1: Write the failing test**

```python
from app.services.rerank import HeuristicReranker, NoopReranker
from app.services.retrieval_types import RetrievalCandidate


def test_noop_reranker_preserves_input_order() -> None:
    reranker = NoopReranker()
    data = [
        RetrievalCandidate(document_id="a", source="rrf", rank=1, score=0.5, content="四羊方尊在商代晚期"),
        RetrievalCandidate(document_id="b", source="rrf", rank=2, score=0.4, content="唐三彩见于唐代"),
    ]
    out = reranker.rerank("四羊方尊", data, top_n=2)
    assert [x.document_id for x in out] == ["a", "b"]


def test_heuristic_reranker_promotes_keyword_overlap() -> None:
    reranker = HeuristicReranker()
    data = [
        RetrievalCandidate(document_id="a", source="rrf", rank=1, score=0.4, content="这是一段泛化描述"),
        RetrievalCandidate(document_id="b", source="rrf", rank=2, score=0.3, content="四羊方尊是商代礼器"),
    ]
    out = reranker.rerank("四羊方尊", data, top_n=2)
    assert out[0].document_id == "b"
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_rerank.py -v`
Expected: FAIL with missing module

**Step 3: Write minimal implementation**

```python
# app/services/rerank.py
from typing import Protocol

from app.services.retrieval_types import RetrievalCandidate


class Reranker(Protocol):
    def rerank(self, query: str, candidates: list[RetrievalCandidate], top_n: int) -> list[RetrievalCandidate]: ...


class NoopReranker:
    def rerank(self, query: str, candidates: list[RetrievalCandidate], top_n: int) -> list[RetrievalCandidate]:
        return candidates[:top_n]


class HeuristicReranker:
    def rerank(self, query: str, candidates: list[RetrievalCandidate], top_n: int) -> list[RetrievalCandidate]:
        tokens = [t for t in query.strip().split() if t]
        if not tokens:
            return candidates[:top_n]

        def score(item: RetrievalCandidate) -> float:
            overlap = sum(1 for t in tokens if t in item.content)
            length_penalty = max(len(item.content), 1) / 5000
            return item.rrf_score + overlap * 0.2 - length_penalty

        return sorted(candidates, key=score, reverse=True)[:top_n]
```

**Step 4: Run tests to verify pass**

Run: `uv run pytest tests/test_rerank.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/services/rerank.py tests/test_rerank.py
git commit -m "feat: add pluggable rerank interface with noop and heuristic"
```

---

### Task 7: 混合检索编排（并行 dense+sparse -> RRF -> Rerank）

**Files:**
- Create: `app/services/retriever.py`
- Modify: `app/services/rag.py`
- Test: `tests/test_retriever.py`
- Modify: `tests/test_rag.py`

**Step 1: Write the failing test**

```python
import pytest

from app.services.retriever import retrieve_candidates


@pytest.mark.asyncio
async def test_retrieve_candidates_runs_hybrid_pipeline(monkeypatch):
    async def fake_dense(*_args, **_kwargs):
        return []

    async def fake_sparse(*_args, **_kwargs):
        return []

    monkeypatch.setattr("app.services.retriever.dense_retrieve", fake_dense)
    monkeypatch.setattr("app.services.retriever.sparse_retrieve", fake_sparse)

    out = await retrieve_candidates(db=None, query="四羊方尊", exhibit_id=None)
    assert out == []
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_retriever.py::test_retrieve_candidates_runs_hybrid_pipeline -v`
Expected: FAIL with missing module

**Step 3: Write minimal implementation**

```python
# app/services/retriever.py
import asyncio

from app.services.dense_retrieval import dense_retrieve
from app.services.fusion import rrf_fuse
from app.services.rerank import HeuristicReranker, Reranker
from app.services.retrieval_types import RetrievalCandidate
from app.services.sparse_retrieval import sparse_retrieve


async def retrieve_candidates(db, query: str, exhibit_id, reranker: Reranker | None = None) -> list[RetrievalCandidate]:
    dense_task = dense_retrieve(query=query, exhibit_id=str(exhibit_id) if exhibit_id else None, top_k=24)
    sparse_task = sparse_retrieve(db=db, query=query, exhibit_id=str(exhibit_id) if exhibit_id else None, top_k=24)
    dense_hits, sparse_hits = await asyncio.gather(dense_task, sparse_task, return_exceptions=True)

    dense_candidates = []
    if not isinstance(dense_hits, Exception):
        dense_candidates = [RetrievalCandidate(document_id=h.document_id, source="dense", rank=i, score=h.score) for i, h in enumerate(dense_hits, start=1)]

    sparse_candidates = []
    if not isinstance(sparse_hits, Exception):
        sparse_candidates = [
            RetrievalCandidate(document_id=h.document_id, source="sparse", rank=i, score=h.score, content=h.content, parent_id=h.parent_id)
            for i, h in enumerate(sparse_hits, start=1)
        ]

    fused = rrf_fuse(dense_candidates, sparse_candidates, k=60)[:30]
    current_reranker = reranker or HeuristicReranker()
    return current_reranker.rerank(query=query, candidates=fused, top_n=12)
```

在 `app/services/rag.py` 的 `retrieve_context` 中改为：

```python
candidates = await retrieve_candidates(db=db, query=query, exhibit_id=exhibit_id)
# batch load candidate documents + parents and return ordered contexts
```

**Step 4: Run tests to verify pass**

Run: `uv run pytest tests/test_retriever.py tests/test_rag.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/services/retriever.py app/services/rag.py tests/test_retriever.py tests/test_rag.py
git commit -m "feat: add hybrid retrieval orchestration with rrf and rerank"
```

---

### Task 8: 可观测性与降级策略验证

**Files:**
- Modify: `app/services/retriever.py`
- Modify: `app/services/rag.py`
- Test: `tests/test_retriever.py`

**Step 1: Write the failing test**

```python
import pytest

from app.services.retriever import retrieve_candidates


@pytest.mark.asyncio
async def test_retrieve_candidates_degrades_when_sparse_fails(monkeypatch):
    async def fake_dense(*_args, **_kwargs):
        return []

    async def fake_sparse(*_args, **_kwargs):
        raise TimeoutError("pg timeout")

    monkeypatch.setattr("app.services.retriever.dense_retrieve", fake_dense)
    monkeypatch.setattr("app.services.retriever.sparse_retrieve", fake_sparse)

    out = await retrieve_candidates(db=None, query="四羊方尊", exhibit_id=None)
    assert out == []
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_retriever.py::test_retrieve_candidates_degrades_when_sparse_fails -v`
Expected: FAIL if exception still bubbles up

**Step 3: Write minimal implementation**

在 `retrieve_candidates` 增加结构化日志和耗时指标：

```python
timing = {
    "dense_ms": ..., "sparse_ms": ..., "rrf_ms": ..., "rerank_ms": ..., "total_ms": ...
}
logger.info("hybrid_retrieval", extra={...})
```

并确保 dense/sparse/rerank 任一失败都触发降级路径，不抛出到 API 层。

**Step 4: Run tests to verify pass**

Run: `uv run pytest tests/test_retriever.py tests/test_rag.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/services/retriever.py app/services/rag.py tests/test_retriever.py
git commit -m "fix: add retrieval degradation and observability metrics"
```

---

### Task 9: 全量验证与文档同步

**Files:**
- Modify: `README.md`
- Modify: `README.zh-CN.md`

**Step 1: Write failing documentation check**

Run: `uv run grep -n "RRF\|BM25\|Rerank" README.md README.zh-CN.md`
Expected: no matched lines or outdated descriptions

**Step 2: Update docs with new retrieval pipeline**

补充内容：

```markdown
- 三层滑窗分块（L1/L2/L3）
- Hybrid retrieval: dense + sparse (PostgreSQL FTS)
- RRF fusion + pluggable rerank
```

并说明默认性能档位参数与可调环境变量。

**Step 3: Run verification suite**

Run:

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest tests/ -v --cov=app --cov-report=term-missing
```

Expected: all PASS

**Step 4: Final commit**

```bash
git add README.md README.zh-CN.md app/ tests/
git commit -m "feat: complete phase2 industrial rag with hybrid retrieval pipeline"
```

---

## Notes

- Rerank 当前默认实现为 `HeuristicReranker`，后续可替换为 CrossEncoder 或 API Reranker，只需实现 `Reranker` 协议。
- PostgreSQL 稀疏检索采用 FTS + `ts_rank_cd`（BM25 风格），在不引入额外搜索基础设施前可稳定支撑 Phase 2。
- 若后续需要更强中文分词和词项控制，可在 Phase 3 引入专门 tokenizer 或搜索引擎（不影响当前接口层）。
