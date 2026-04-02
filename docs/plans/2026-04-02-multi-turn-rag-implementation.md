# Multi-Turn RAG Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Implement multi-turn RAG retrieval using LangGraph StateGraph with retrieve → grade → rewrite → re-retrieve flow.

**Architecture:** LangGraph StateGraph orchestrating 5 nodes (rewrite, retrieve, grade, transform, generate). Reuses existing hybrid retrieval (dense + sparse + RRF + rerank). New API endpoint `/multi-turn-chat/ask`.

**Tech Stack:** Python 3.12, LangGraph 1.0+, LangChain 1.0+, FastAPI, Pydantic, SQLAlchemy

---

## Task 1: Add langgraph Dependency

**Files:**
- Modify: `pyproject.toml`

**Step 1: Add langgraph dependency**

```toml
# In pyproject.toml, add to dependencies list:
    "langgraph>=1.0",
```

**Step 2: Sync dependencies**

Run: `uv sync`
Expected: Dependencies installed successfully

**Step 3: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "chore: add langgraph>=1.0 dependency"
```

---

## Task 2: Define RAG State TypedDict

**Files:**
- Create: `app/services/rag_state.py`
- Create: `tests/unit/test_rag_state.py`

**Step 1: Write the failing test**

```python
# tests/unit/test_rag_state.py
from app.services.rag_state import RAGState


def test_rag_state_has_required_fields():
    state: RAGState = {
        "original_query": "test query",
        "chat_history": [],
        "current_query": "",
        "retrieved_docs": [],
        "rerank_scores": [],
        "is_relevant": False,
        "relevance_score": 0.0,
        "grade_reason": "",
        "rewritten_queries": [],
        "transform_type": "",
        "attempt_count": 0,
        "max_attempts": 2,
        "final_answer": "",
        "trace": {},
    }
    assert state["original_query"] == "test query"
    assert state["max_attempts"] == 2
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_rag_state.py -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'app.services.rag_state'"

**Step 3: Write minimal implementation**

```python
# app/services/rag_state.py
from typing import Any

from app.services.retrieval_types import RetrievalCandidate


class RAGState(dict):
    """State for Multi-Turn RAG Graph."""

    original_query: str
    chat_history: list[dict[str, str]]
    current_query: str
    retrieved_docs: list[RetrievalCandidate]
    rerank_scores: list[float]
    is_relevant: bool
    relevance_score: float
    grade_reason: str
    rewritten_queries: list[str]
    transform_type: str
    attempt_count: int
    max_attempts: int
    final_answer: str
    trace: dict[str, Any]
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_rag_state.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/services/rag_state.py tests/unit/test_rag_state.py
git commit -m "feat: add RAGState TypedDict for multi-turn RAG"
```

---

## Task 3: Create rag_nodes Package

**Files:**
- Create: `app/services/rag_nodes/__init__.py`

**Step 1: Create package init file**

```python
# app/services/rag_nodes/__init__.py
"""RAG Graph Nodes for Multi-Turn Retrieval."""

from app.services.rag_nodes.generate import generate_node
from app.services.rag_nodes.grade import grade_documents_node
from app.services.rag_nodes.rewrite import rewrite_question_node
from app.services.rag_nodes.retrieve import retrieve_node
from app.services.rag_nodes.transform import transform_query_node

__all__ = [
    "rewrite_question_node",
    "retrieve_node",
    "grade_documents_node",
    "transform_query_node",
    "generate_node",
]
```

**Step 2: Commit**

```bash
git add app/services/rag_nodes/__init__.py
git commit -m "feat: create rag_nodes package structure"
```

---

## Task 4: Implement rewrite_question_node

**Files:**
- Create: `app/services/rag_nodes/rewrite.py`
- Create: `tests/unit/test_rag_nodes_rewrite.py`

**Step 1: Write the failing test**

```python
# tests/unit/test_rag_nodes_rewrite.py
import pytest

from app.services.rag_state import RAGState
from app.services.rag_nodes.rewrite import rewrite_question_node


@pytest.mark.asyncio
async def test_rewrite_question_node_no_history():
    state: RAGState = {
        "original_query": "故宫在哪里?",
        "chat_history": [],
        "current_query": "",
        "attempt_count": 0,
        "max_attempts": 2,
    }
    result = await rewrite_question_node(state)
    assert result["current_query"] == "故宫在哪里?"


@pytest.mark.asyncio
async def test_rewrite_question_node_with_history():
    state: RAGState = {
        "original_query": "它是什么时候建的?",
        "chat_history": [
            {"role": "user", "content": "故宫在哪里?"},
            {"role": "assistant", "content": "故宫位于北京中心。"},
        ],
        "current_query": "",
        "attempt_count": 0,
        "max_attempts": 2,
    }
    result = await rewrite_question_node(state)
    assert "故宫" in result["current_query"]
    assert "trace" in result
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_rag_nodes_rewrite.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Write minimal implementation**

```python
# app/services/rag_nodes/rewrite.py
import logging
from typing import Any

from app.services.rag_state import RAGState
from app.services.rag import get_llm

logger = logging.getLogger(__name__)


def _format_history(history: list[dict[str, str]]) -> str:
    lines = []
    for msg in history:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        lines.append(f"{role}: {content}")
    return "\n".join(lines)


async def rewrite_question_node(state: RAGState) -> dict[str, Any]:
    query = state["original_query"]
    history = state.get("chat_history", [])

    if not history:
        return {"current_query": query}

    prompt = f"""基于对话历史，重写当前问题使其包含必要的上下文信息。

对话历史:
{ _format_history(history)}

当前问题: {query}

重写后的问题 (仅输出问题本身，不要解释):"""

    try:
        llm = get_llm()
        response = await llm.ainvoke(prompt)
        rewritten = response.content.strip() if response.content else query
    except Exception as e:
        logger.warning("rewrite_failed", extra={"error": str(e)})
        rewritten = query

    return {
        "current_query": rewritten,
        "trace": {"rewrite": {"original": query, "rewritten": rewritten}},
    }
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_rag_nodes_rewrite.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/services/rag_nodes/rewrite.py tests/unit/test_rag_nodes_rewrite.py
git commit -m "feat: implement rewrite_question_node with history context"
```

---

## Task 5: Implement retrieve_node

**Files:**
- Create: `app/services/rag_nodes/retrieve.py`
- Create: `tests/unit/test_rag_nodes_retrieve.py`

**Step 1: Write the failing test**

```python
# tests/unit/test_rag_nodes_retrieve.py
import pytest
from unittest.mock import AsyncMock, patch

from app.services.rag_state import RAGState
from app.services.rag_nodes.retrieve import retrieve_node
from app.services.retrieval_types import RetrievalCandidate


@pytest.mark.asyncio
async def test_retrieve_node_increments_attempt():
    mock_candidates = [
        RetrievalCandidate(document_id="doc1", source="dense", rank=1, score=0.9, content="test", level=2)
    ]
    
    state: RAGState = {
        "current_query": "test query",
        "attempt_count": 0,
        "max_attempts": 2,
    }
    
    with patch("app.services.rag_nodes.retrieve.retrieve_candidates", new_callable=AsyncMock) as mock_retrieve:
        mock_retrieve.return_value = mock_candidates
        result = await retrieve_node(state, db=None, exhibit_id=None)
    
    assert result["attempt_count"] == 1
    assert len(result["retrieved_docs"]) == 1
    assert result["rerank_scores"] == [0.9]
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_rag_nodes_retrieve.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Write minimal implementation**

```python
# app/services/rag_nodes/retrieve.py
import logging
from typing import Any
from uuid import UUID

from app.services.rag_state import RAGState
from app.services.retriever import retrieve_candidates
from app.services.rerank import RerankProvider

logger = logging.getLogger(__name__)


async def retrieve_node(
    state: RAGState,
    db,
    exhibit_id: UUID | None = None,
    rerank_provider: RerankProvider | None = None,
    rerank_model: str | None = None,
    rerank_top_n: int | None = None,
) -> dict[str, Any]:
    query = state["current_query"]
    attempt = state.get("attempt_count", 0)

    try:
        candidates = await retrieve_candidates(
            db=db,
            query=query,
            exhibit_id=exhibit_id,
            rerank_provider=rerank_provider,
            rerank_model=rerank_model,
            rerank_top_n=rerank_top_n,
        )
    except Exception as e:
        logger.warning("retrieve_failed", extra={"error": str(e), "query": query})
        candidates = []

    scores = [c.score for c in candidates] if candidates else []

    return {
        "retrieved_docs": candidates,
        "rerank_scores": scores,
        "attempt_count": attempt + 1,
    }
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_rag_nodes_retrieve.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/services/rag_nodes/retrieve.py tests/unit/test_rag_nodes_retrieve.py
git commit -m "feat: implement retrieve_node reusing hybrid retrieval"
```

---

## Task 6: Implement grade_documents_node

**Files:**
- Create: `app/services/rag_nodes/grade.py`
- Create: `tests/unit/test_rag_nodes_grade.py`

**Step 1: Write the failing test**

```python
# tests/unit/test_rag_nodes_grade.py
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from app.services.rag_state import RAGState
from app.services.rag_nodes.grade import grade_documents_node, parse_grade_response
from app.services.retrieval_types import RetrievalCandidate


def test_parse_grade_response():
    response = "相关: yes\n分数: 0.8\n理由: 文档包含相关信息"
    is_rel, score, reason = parse_grade_response(response)
    assert is_rel == True
    assert score == 0.8
    assert "相关信息" in reason


@pytest.mark.asyncio
async def test_grade_documents_node_relevant():
    mock_candidates = [
        RetrievalCandidate(document_id="doc1", source="dense", rank=1, score=0.9, content="故宫历史...", level=2)
    ]
    
    state: RAGState = {
        "current_query": "故宫历史",
        "retrieved_docs": mock_candidates,
        "rerank_scores": [0.85],
        "attempt_count": 1,
        "max_attempts": 2,
    }
    
    mock_llm_response = MagicMock()
    mock_llm_response.content = "相关: yes\n分数: 0.85\n理由: 文档详细介绍了故宫历史"
    
    with patch("app.services.rag_nodes.grade.get_llm") as mock_get_llm:
        mock_get_llm.return_value.ainvoke = AsyncMock(return_value=mock_llm_response)
        result = await grade_documents_node(state)
    
    assert result["is_relevant"] == True
    assert result["relevance_score"] > 0.5
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_rag_nodes_grade.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Write minimal implementation**

```python
# app/services/rag_nodes/grade.py
import logging
import re
from typing import Any

from app.services.rag_state import RAGState
from app.services.rag import get_llm

logger = logging.getLogger(__name__)


def parse_grade_response(response: str) -> tuple[bool, float, str]:
    is_relevant = "yes" in response.lower() or "相关" in response
    score_match = re.search(r"分数[：:]\s*([\d.]+)", response)
    score = float(score_match.group(1)) if score_match else 0.5
    reason_match = re.search(r"理由[：:]\s*(.+)", response)
    reason = reason_match.group(1).strip() if reason_match else "无法解析理由"
    return is_relevant, score, reason


def _format_docs_summary(docs: list, max_docs: int = 5) -> str:
    summaries = []
    for i, doc in enumerate(docs[:max_docs]):
        content = getattr(doc, "content", str(doc))
        summary = content[:200] + "..." if len(content) > 200 else content
        summaries.append(f"[{i+1}] {summary}")
    return "\n".join(summaries)


async def grade_documents_node(state: RAGState) -> dict[str, Any]:
    docs = state.get("retrieved_docs", [])
    scores = state.get("rerank_scores", [])
    query = state["current_query"]

    if not docs:
        return {
            "is_relevant": False,
            "relevance_score": 0.0,
            "grade_reason": "没有检索到文档",
        }

    avg_rerank_score = sum(scores) / len(scores) if scores else 0.0

    prompt = f"""评估以下检索文档与问题的相关性。

问题: {query}

文档摘要:
{_format_docs_summary(docs[:5])}

Rerank 平均分数: {avg_rerank_score:.3f}

请判断文档是否相关，并给出分数 0-1 和简要理由。
输出格式:
相关: yes/no
分数: 0.8
理由: 文档包含..."""

    try:
        llm = get_llm()
        response = await llm.ainvoke(prompt)
        content = response.content if response.content else ""
        is_relevant, score, reason = parse_grade_response(content)
    except Exception as e:
        logger.warning("grade_failed", extra={"error": str(e)})
        is_relevant = avg_rerank_score >= 0.5
        score = avg_rerank_score
        reason = f"评估失败，使用 rerank 分数: {str(e)}"

    final_score = score * 0.7 + avg_rerank_score * 0.3
    is_relevant = final_score >= 0.5

    return {
        "is_relevant": is_relevant,
        "relevance_score": final_score,
        "grade_reason": reason,
    }
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_rag_nodes_grade.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/services/rag_nodes/grade.py tests/unit/test_rag_nodes_grade.py
git commit -m "feat: implement grade_documents_node with LLM + rerank scoring"
```

---

## Task 7: Implement transform_query_node

**Files:**
- Create: `app/services/rag_nodes/transform.py`
- Create: `tests/unit/test_rag_nodes_transform.py`

**Step 1: Write the failing test**

```python
# tests/unit/test_rag_nodes_transform.py
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from app.services.rag_state import RAGState
from app.services.rag_nodes.transform import (
    transform_query_node,
    generate_stepback_query,
    generate_hyde_query,
    generate_multi_queries,
)


@pytest.mark.asyncio
async def test_generate_stepback_query():
    with patch("app.services.rag_nodes.transform.get_llm") as mock_get_llm:
        mock_response = MagicMock()
        mock_response.content = "故宫的门票价格是多少"
        mock_get_llm.return_value.ainvoke = AsyncMock(return_value=mock_response)
        queries = await generate_stepback_query("故宫的门票多少钱?")
    
    assert len(queries) == 1
    assert "门票" in queries[0]


@pytest.mark.asyncio
async def test_transform_query_node_first_attempt():
    state: RAGState = {
        "original_query": "故宫门票",
        "attempt_count": 1,
        "max_attempts": 3,
    }
    
    with patch("app.services.rag_nodes.transform.generate_stepback_query") as mock_stepback:
        mock_stepback.return_value = ["故宫门票价格"]
        result = await transform_query_node(state)
    
    assert result["transform_type"] == "stepback"
    assert len(result["rewritten_queries"]) > 0
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_rag_nodes_transform.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Write minimal implementation**

```python
# app/services/rag_nodes/transform.py
import logging
from typing import Any

from app.services.rag_state import RAGState
from app.services.rag import get_llm

logger = logging.getLogger(__name__)


async def generate_stepback_query(query: str) -> list[str]:
    prompt = f"""你是一个问题改写专家。请将用户的具体问题改写成一个更抽象、更宽泛的高层问题。

原问题: {query}

改写原则:
1. 提取问题的核心概念
2. 移除具体细节和限定词
3. 保留关键实体名称

输出格式 (仅输出改写后的问题):"""

    try:
        llm = get_llm()
        response = await llm.ainvoke(prompt)
        stepback = response.content.strip() if response.content else query
    except Exception as e:
        logger.warning("stepback_failed", extra={"error": str(e)})
        stepback = query

    return [stepback]


async def generate_hyde_query(query: str) -> list[str]:
    prompt = f"""请针对用户问题生成一个假设性的文档回答。
这个回答不需要完全准确，但应该包含可能相关的关键词和概念。

用户问题: {query}

假设文档回答 (150-200字):"""

    try:
        llm = get_llm()
        response = await llm.ainvoke(prompt)
        hyde_doc = response.content.strip() if response.content else query
    except Exception as e:
        logger.warning("hyde_failed", extra={"error": str(e)})
        hyde_doc = query

    return [hyde_doc]


async def generate_multi_queries(query: str) -> list[str]:
    prompt = f"""请针对用户问题生成 3 个相关的子问题或不同角度的问题。

原问题: {query}

输出格式 (每行一个问题):
1. ...
2. ...
3. ..."""

    try:
        llm = get_llm()
        response = await llm.ainvoke(prompt)
        content = response.content.strip() if response.content else ""
        lines = content.split("\n")
        queries = [line.split(". ", 1)[-1].strip() for line in lines if line.strip()]
    except Exception as e:
        logger.warning("multi_query_failed", extra={"error": str(e)})
        queries = [query]

    return queries[:3] if queries else [query]


async def transform_query_node(state: RAGState) -> dict[str, Any]:
    query = state["original_query"]
    attempt = state.get("attempt_count", 1)

    strategies = ["stepback", "hyde", "multi_query"]
    strategy = strategies[min(attempt - 1, len(strategies) - 1)]

    try:
        if strategy == "stepback":
            new_queries = await generate_stepback_query(query)
        elif strategy == "hyde":
            new_queries = await generate_hyde_query(query)
        else:
            new_queries = await generate_multi_queries(query)
    except Exception as e:
        logger.warning("transform_failed", extra={"error": str(e), "strategy": strategy})
        new_queries = [query]

    all_queries = [query] + new_queries

    return {
        "rewritten_queries": all_queries,
        "transform_type": strategy,
        "current_query": all_queries[0],
    }
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_rag_nodes_transform.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/services/rag_nodes/transform.py tests/unit/test_rag_nodes_transform.py
git commit -m "feat: implement transform_query_node with stepback/hyde/multi-query strategies"
```

---

## Task 8: Implement generate_node

**Files:**
- Create: `app/services/rag_nodes/generate.py`
- Create: `tests/unit/test_rag_nodes_generate.py`

**Step 1: Write the failing test**

```python
# tests/unit/test_rag_nodes_generate.py
import pytest
from unittest.mock import AsyncMock, patch

from app.services.rag_state import RAGState
from app.services.rag_nodes.generate import generate_node
from app.services.retrieval_types import RetrievalCandidate


@pytest.mark.asyncio
async def test_generate_node():
    mock_candidates = [
        RetrievalCandidate(document_id="doc1", source="dense", rank=1, score=0.9, content="故宫位于北京", level=2)
    ]
    
    state: RAGState = {
        "original_query": "故宫在哪里?",
        "retrieved_docs": mock_candidates,
    }
    
    with patch("app.services.rag_nodes.generate.generate_answer", new_callable=AsyncMock) as mock_gen:
        mock_gen.return_value = "故宫位于北京中心。"
        result = await generate_node(state)
    
    assert "final_answer" in result
    assert "北京" in result["final_answer"]
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_rag_nodes_generate.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Write minimal implementation**

```python
# app/services/rag_nodes/generate.py
import logging
from typing import Any

from app.services.rag_state import RAGState
from app.services.rag import generate_answer

logger = logging.getLogger(__name__)


async def generate_node(state: RAGState) -> dict[str, Any]:
    docs = state.get("retrieved_docs", [])
    query = state["original_query"]

    contexts = [doc.content for doc in docs if hasattr(doc, "content") and doc.content]

    try:
        answer = await generate_answer(query, contexts)
    except Exception as e:
        logger.warning("generate_failed", extra={"error": str(e)})
        answer = "抱歉，生成回答时出现错误。"

    return {"final_answer": answer}
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_rag_nodes_generate.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/services/rag_nodes/generate.py tests/unit/test_rag_nodes_generate.py
git commit -m "feat: implement generate_node for final answer generation"
```

---

## Task 9: Implement Multi-Turn RAG Graph

**Files:**
- Create: `app/services/multi_turn_rag.py`
- Create: `tests/unit/test_multi_turn_rag.py`

**Step 1: Write the failing test**

```python
# tests/unit/test_multi_turn_rag.py
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from app.services.multi_turn_rag import should_continue, build_multi_turn_rag_graph


def test_should_continue_relevant():
    from app.services.rag_state import RAGState
    
    state: RAGState = {
        "is_relevant": True,
        "attempt_count": 1,
        "max_attempts": 2,
    }
    assert should_continue(state) == "generate"


def test_should_continue_max_attempts():
    from app.services.rag_state import RAGState
    
    state: RAGState = {
        "is_relevant": False,
        "attempt_count": 2,
        "max_attempts": 2,
    }
    assert should_continue(state) == "generate"


def test_should_continue_transform():
    from app.services.rag_state import RAGState
    
    state: RAGState = {
        "is_relevant": False,
        "attempt_count": 1,
        "max_attempts": 3,
    }
    assert should_continue(state) == "transform_query"


def test_build_graph():
    graph = build_multi_turn_rag_graph()
    assert graph is not None
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_multi_turn_rag.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Write minimal implementation**

```python
# app/services/multi_turn_rag.py
import asyncio
import logging
from typing import Any
from uuid import UUID

from langgraph.graph import END, StateGraph

from app.services.rag_nodes import (
    generate_node,
    grade_documents_node,
    rewrite_question_node,
    retrieve_node,
    transform_query_node,
)
from app.services.rag_state import RAGState
from app.services.rerank import RerankProvider

logger = logging.getLogger(__name__)


def should_continue(state: RAGState) -> str:
    if state.get("is_relevant", False):
        return "generate"
    if state.get("attempt_count", 0) >= state.get("max_attempts", 2):
        return "generate"
    return "transform_query"


def build_multi_turn_rag_graph():
    graph = StateGraph(RAGState)

    graph.add_node("rewrite_question", rewrite_question_node)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("grade_documents", grade_documents_node)
    graph.add_node("transform_query", transform_query_node)
    graph.add_node("generate", generate_node)

    graph.set_entry_point("rewrite_question")

    graph.add_edge("rewrite_question", "retrieve")
    graph.add_edge("retrieve", "grade_documents")

    graph.add_conditional_edges(
        "grade_documents",
        should_continue,
        {
            "generate": "generate",
            "transform_query": "transform_query",
        },
    )

    graph.add_edge("transform_query", "retrieve")
    graph.add_edge("generate", END)

    return graph.compile()


async def run_multi_turn_rag(
    db,
    query: str,
    chat_history: list[dict[str, str]],
    exhibit_id: UUID | None = None,
    max_attempts: int = 2,
    rerank_provider: RerankProvider | None = None,
    rerank_model: str | None = None,
    rerank_top_n: int | None = None,
) -> dict[str, Any]:
    initial_state: RAGState = {
        "original_query": query,
        "chat_history": chat_history,
        "current_query": query,
        "retrieved_docs": [],
        "rerank_scores": [],
        "is_relevant": False,
        "relevance_score": 0.0,
        "grade_reason": "",
        "rewritten_queries": [],
        "transform_type": "",
        "attempt_count": 0,
        "max_attempts": max_attempts,
        "final_answer": "",
        "trace": {},
    }

    try:
        result = await asyncio.wait_for(
            _run_graph_with_db(
                initial_state,
                db=db,
                exhibit_id=exhibit_id,
                rerank_provider=rerank_provider,
                rerank_model=rerank_model,
                rerank_top_n=rerank_top_n,
            ),
            timeout=60,
        )
    except asyncio.TimeoutError:
        logger.warning("multi_turn_rag_timeout")
        return await _fallback_single_retrieve(db, query, exhibit_id)
    except Exception as e:
        logger.exception("multi_turn_rag_failed", extra={"error": str(e)})
        return await _fallback_single_retrieve(db, query, exhibit_id)

    return result


async def _run_graph_with_db(
    initial_state: RAGState,
    db,
    exhibit_id: UUID | None,
    rerank_provider: RerankProvider | None,
    rerank_model: str | None,
    rerank_top_n: int | None,
) -> dict[str, Any]:
    graph = build_multi_turn_rag_graph()

    state = dict(initial_state)

    state = await rewrite_question_node(state)

    for attempt in range(state.get("max_attempts", 2)):
        state["attempt_count"] = attempt + 1

        state = await retrieve_node(
            state,
            db=db,
            exhibit_id=exhibit_id,
            rerank_provider=rerank_provider,
            rerank_model=rerank_model,
            rerank_top_n=rerank_top_n,
        )

        state = await grade_documents_node(state)

        if state.get("is_relevant", False):
            break

        if attempt < state.get("max_attempts", 2) - 1:
            state = await transform_query_node(state)

    state = await generate_node(state)

    return {
        "answer": state.get("final_answer", ""),
        "attempts_used": state.get("attempt_count", 1),
        "relevance_score": state.get("relevance_score", 0.0),
        "trace": state.get("trace", {}),
    }


async def _fallback_single_retrieve(
    db,
    query: str,
    exhibit_id: UUID | None,
) -> dict[str, Any]:
    from app.services.rag import generate_answer, retrieve_context

    try:
        contexts = await retrieve_context(db, query, exhibit_id)
        answer = await generate_answer(query, contexts)
    except Exception as e:
        logger.exception("fallback_failed", extra={"error": str(e)})
        answer = "抱歉，系统暂时不可用。"

    return {
        "answer": answer,
        "attempts_used": 1,
        "relevance_score": 0.0,
        "trace": {"fallback": True},
    }
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_multi_turn_rag.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/services/multi_turn_rag.py tests/unit/test_multi_turn_rag.py
git commit -m "feat: implement multi-turn RAG graph with LangGraph StateGraph"
```

---

## Task 10: Add Configuration Settings

**Files:**
- Modify: `app/config.py`

**Step 1: Add new configuration fields**

Find the Settings class in `app/config.py` and add:

```python
# In Settings class, add these fields:

    # Multi-turn RAG settings
    rag_max_attempts: int = 2
    rag_llm_grade_weight: float = 0.7
    rag_rerank_grade_weight: float = 0.3
    rag_relevance_threshold: float = 0.5
    rag_multi_turn_timeout: int = 60
```

**Step 2: Verify config loads correctly**

Run: `uv run python -c "from app.config import get_settings; s = get_settings(); print(s.rag_max_attempts)"`
Expected: `2`

**Step 3: Commit**

```bash
git add app/config.py
git commit -m "feat: add multi-turn RAG configuration settings"
```

---

## Task 11: Create Schemas for Multi-Turn Chat

**Files:**
- Create: `app/schemas/multi_turn_chat.py`

**Step 1: Create schema file**

```python
# app/schemas/multi_turn_chat.py
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.services.rerank import RerankProvider


class MultiTurnChatRequest(BaseModel):
    session_id: UUID
    message: str
    max_attempts: int = Field(default=2, ge=1, le=5, description="Maximum retrieval attempts")
    rerank_provider: RerankProvider | None = None
    rerank_model: str | None = None
    rerank_top_n: int | None = None


class RetrievalTraceItem(BaseModel):
    attempt: int
    query: str
    transform_type: str | None = None
    retrieved_count: int
    relevance_score: float
    is_relevant: bool
    grade_reason: str


class MultiTurnChatResponse(BaseModel):
    session_id: UUID
    answer: str
    attempts_used: int
    final_relevance_score: float
    trace: list[RetrievalTraceItem]
```

**Step 2: Verify schema imports**

Run: `uv run python -c "from app.schemas.multi_turn_chat import MultiTurnChatRequest, MultiTurnChatResponse; print('OK')"`
Expected: `OK`

**Step 3: Commit**

```bash
git add app/schemas/multi_turn_chat.py
git commit -m "feat: add multi-turn chat request/response schemas"
```

---

## Task 12: Create Multi-Turn Chat API Endpoint

**Files:**
- Create: `app/api/v1/multi_turn_chat.py`
- Modify: `app/api/v1/__init__.py`

**Step 1: Create API endpoint file**

```python
# app/api/v1/multi_turn_chat.py
import logging
import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.core.deps import CurrentUser, DBSession
from app.models.chat import ChatMessage, ChatSession
from app.schemas.multi_turn_chat import MultiTurnChatRequest, MultiTurnChatResponse
from app.services.multi_turn_rag import run_multi_turn_rag

router = APIRouter(prefix="/multi-turn-chat", tags=["multi-turn-chat"])
logger = logging.getLogger(__name__)


async def _get_owned_session(db: DBSession, user_id: uuid.UUID, session_id: uuid.UUID) -> ChatSession | None:
    result = await db.execute(select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == user_id))
    return result.scalar_one_or_none()


async def _get_session_history(db: DBSession, session_id: uuid.UUID, limit: int = 10) -> list[dict[str, str]]:
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.desc())
        .limit(limit)
    )
    messages = list(reversed(result.scalars().all()))
    return [{"role": msg.role, "content": msg.content} for msg in messages]


@router.post("/ask", response_model=MultiTurnChatResponse, status_code=status.HTTP_200_OK)
async def ask_multi_turn_chat(
    request: MultiTurnChatRequest,
    db: DBSession,
    current_user: CurrentUser,
):
    session = await _get_owned_session(db, current_user.id, request.session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    history = await _get_session_history(db, session.id)

    user_message = ChatMessage(session_id=session.id, role="user", content=request.message)
    db.add(user_message)
    await db.commit()

    try:
        result = await run_multi_turn_rag(
            db=db,
            query=request.message,
            chat_history=history,
            exhibit_id=session.exhibit_id,
            max_attempts=request.max_attempts,
            rerank_provider=request.rerank_provider,
            rerank_model=request.rerank_model,
            rerank_top_n=request.rerank_top_n,
        )

        assistant_message = ChatMessage(session_id=session.id, role="assistant", content=result["answer"])
        db.add(assistant_message)
        await db.commit()
    except Exception as exc:
        logger.exception("multi_turn_chat_failed", extra={"session_id": str(session.id)})
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to generate answer") from exc

    trace_items = [
        {
            "attempt": 1,
            "query": request.message,
            "transform_type": result.get("trace", {}).get("transform_type"),
            "retrieved_count": len(result.get("trace", {}).get("docs", [])),
            "relevance_score": result.get("relevance_score", 0.0),
            "is_relevant": result.get("relevance_score", 0.0) >= 0.5,
            "grade_reason": result.get("trace", {}).get("grade_reason", ""),
        }
    ]

    return MultiTurnChatResponse(
        session_id=session.id,
        answer=result["answer"],
        attempts_used=result["attempts_used"],
        final_relevance_score=result["relevance_score"],
        trace=trace_items,
    )
```

**Step 2: Register router in __init__.py**

Find `app/api/v1/__init__.py` and add:

```python
from app.api.v1.multi_turn_chat import router as multi_turn_chat_router

# Add to the router includes:
api_router.include_router(multi_turn_chat_router, prefix="/multi-turn-chat")
```

**Step 3: Verify API loads**

Run: `uv run python -c "from app.api.v1 import api_router; print('OK')"`
Expected: `OK`

**Step 4: Commit**

```bash
git add app/api/v1/multi_turn_chat.py app/api/v1/__init__.py
git commit -m "feat: add multi-turn chat API endpoint"
```

---

## Task 13: Run Full Test Suite

**Step 1: Run all unit tests**

Run: `uv run pytest tests/unit/ -v`
Expected: All tests PASS

**Step 2: Run linting**

Run: `uv run ruff check app/`
Expected: No errors (or auto-fix with `--fix`)

**Step 3: Run type checking**

Run: `uv run mypy app/`
Expected: No errors

**Step 4: Final commit if needed**

```bash
git add -A
git commit -m "fix: address lint and type errors"
```

---

## Task 14: Integration Test

**Files:**
- Create: `tests/integration/test_multi_turn_rag.py`

**Step 1: Write integration test**

```python
# tests/integration/test_multi_turn_rag.py
import pytest

from app.services.multi_turn_rag import run_multi_turn_rag


@pytest.mark.asyncio
@pytest.mark.integration
async def test_multi_turn_rag_full_flow(db_session):
    """Test full multi-turn RAG flow."""
    result = await run_multi_turn_rag(
        db=db_session,
        query="测试问题",
        chat_history=[],
        max_attempts=2,
    )
    
    assert "answer" in result
    assert result["attempts_used"] >= 1
    assert result["attempts_used"] <= 2


@pytest.mark.asyncio
@pytest.mark.integration
async def test_multi_turn_rag_with_history(db_session):
    """Test multi-turn RAG with chat history."""
    history = [
        {"role": "user", "content": "故宫在哪里?"},
        {"role": "assistant", "content": "故宫位于北京中心。"},
    ]
    
    result = await run_multi_turn_rag(
        db=db_session,
        query="它是什么时候建的?",
        chat_history=history,
        max_attempts=2,
    )
    
    assert "answer" in result
```

**Step 2: Run integration tests (optional, requires live services)**

Run: `uv run pytest tests/integration/test_multi_turn_rag.py --run-integration -v`
Expected: Tests PASS (if services available)

**Step 3: Commit**

```bash
git add tests/integration/test_multi_turn_rag.py
git commit -m "test: add integration tests for multi-turn RAG"
```

---

## Summary

| Phase | Tasks | Estimated Time |
|-------|-------|----------------|
| Dependencies | Task 1 | 10 min |
| State & Nodes | Tasks 2-8 | 3-4 hours |
| Graph & API | Tasks 9-12 | 2-3 hours |
| Testing | Tasks 13-14 | 1-2 hours |
| **Total** | **14 tasks** | **6-9 hours** |
