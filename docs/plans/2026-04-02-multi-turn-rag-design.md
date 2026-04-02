# Multi-Turn RAG Design

## 概述

基于 LangGraph StateGraph 实现多轮 RAG 检索功能，支持完整流程: retrieve → grade → rewrite → re-retrieve，并集成对话历史感知检索。

## 需求确认

- 完整 LangGraph 流程 (retrieve → grade → rewrite → re-retrieve)
- 对话历史感知检索
- 四种查询重写策略 (Step-back, Question Rewriting, Multi-Query, HyDE)
- 新服务 + 新 API 端点
- LLM 评估 + Rerank 分数参考
- 可配置重试次数 (默认 2 次)
- 复用现有 hybrid retrieval 流程

## 架构设计

### 文件结构

```
app/
├── services/
│   ├── multi_turn_rag.py      # LangGraph StateGraph 主流程
│   ├── rag_nodes/             # Graph 节点模块
│   │   ├── __init__.py
│   │   ├── rewrite.py         # 查询重写节点
│   │   ├── retrieve.py        # 检索节点 (复用 retriever.py)
│   │   ├── grade.py           # 文档评估节点
│   │   ├── transform.py       # 查询变换节点 (stepback/hyde/multi-query)
│   │   └── generate.py        # 生成回答节点
│   └── rag_state.py           # State TypedDict 定义
├── api/v1/
│   └── multi_turn_chat.py     # 新 API 端点
└── schemas/
    └── multi_turn_chat.py     # 请求/响应模型
```

### 核心依赖

```
langgraph>=1.0   # 新增
langchain>=1.0   # 已有
```

## State 状态定义

```python
# app/services/rag_state.py
from typing import Annotated
from typing_extensions import TypedDict

class RAGState(TypedDict):
    # 输入
    original_query: str                    # 原始用户问题
    chat_history: list[dict[str, str]]     # 对话历史 [{"role": "user/assistant", "content": "..."}]
    
    # 检索状态
    current_query: str                     # 当前查询 (可能被重写)
    retrieved_docs: list[RetrievalCandidate]  # 检索结果
    rerank_scores: list[float]             # Rerank 分数
    
    # 评估状态
    is_relevant: bool                      # 文档是否相关
    relevance_score: float                 # 相关性分数 (0-1)
    grade_reason: str                      # 评估理由
    
    # 查询变换
    rewritten_queries: list[str]           # 重写后的查询列表
    transform_type: str                    # 变换类型: stepback/hyde/multi_query
    
    # 控制
    attempt_count: int                     # 当前尝试次数
    max_attempts: int                      # 最大尝试次数
    
    # 输出
    final_answer: str                      # 最终回答
    trace: dict[str, Any]                  # 检索追踪信息
```

## LangGraph 流程设计

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Multi-Turn RAG Graph                         │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│   START ──► rewrite_question ──► retrieve ──► grade_documents      │
│                │                      │              │              │
│                │                      │              ├─ relevant ──►│
│                │                      │              │   generate   │
│                │                      │              │              │
│                │                      │              └─ not_relevant│
│                │                      │                     │       │
│                │                      │                     ▼       │
│                │                      │              transform_query│
│                │                      │                     │       │
│                │                      │                     ▼       │
│                │                      ◄─────────────────────┘       │
│                │                      │                             │
│                │                  (attempt < max)                   │
│                │                      │                             │
│                │                  (attempt >= max) ──► generate    │
│                │                                                    │
│                └────────────────────────────────────────────────────┤
│                                                                     │
│   generate ──► END                                                  │
└─────────────────────────────────────────────────────────────────────┘
```

### 条件边逻辑

```python
def should_continue(state: RAGState) -> str:
    if state["is_relevant"]:
        return "generate"
    if state["attempt_count"] >= state["max_attempts"]:
        return "generate"
    return "transform_query"
```

### Graph 构建

```python
from langgraph.graph import StateGraph, END

def build_multi_turn_rag_graph():
    graph = StateGraph(RAGState)
    
    # 添加节点
    graph.add_node("rewrite_question", rewrite_question_node)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("grade_documents", grade_documents_node)
    graph.add_node("transform_query", transform_query_node)
    graph.add_node("generate", generate_node)
    
    # 设置入口
    graph.set_entry_point("rewrite_question")
    
    # 添加边
    graph.add_edge("rewrite_question", "retrieve")
    graph.add_edge("retrieve", "grade_documents")
    
    # 条件边
    graph.add_conditional_edges(
        "grade_documents",
        should_continue,
        {
            "generate": "generate",
            "transform_query": "transform_query",
        }
    )
    
    graph.add_edge("transform_query", "retrieve")
    graph.add_edge("generate", END)
    
    return graph.compile()
```

## 节点实现逻辑

### rewrite_question_node (查询重写)

基于对话历史重写当前问题，补充上下文。

```python
async def rewrite_question_node(state: RAGState) -> dict:
    query = state["original_query"]
    history = state["chat_history"]
    
    if not history:
        return {"current_query": query}
    
    prompt = f"""基于对话历史，重写当前问题使其包含必要的上下文信息。
    
对话历史:
{format_history(history)}

当前问题: {query}

重写后的问题 (仅输出问题本身，不要解释):"""

    llm = get_llm()
    response = await llm.ainvoke(prompt)
    rewritten = response.content.strip()
    
    return {
        "current_query": rewritten,
        "trace": {"rewrite": {"original": query, "rewritten": rewritten}}
    }
```

### retrieve_node (检索)

复用现有 retriever.py 的 hybrid retrieval。

```python
async def retrieve_node(state: RAGState) -> dict:
    candidates = await retrieve_candidates(
        db=state["db"],
        query=state["current_query"],
        exhibit_id=state.get("exhibit_id"),
    )
    
    scores = [c.score for c in candidates]
    
    return {
        "retrieved_docs": candidates,
        "rerank_scores": scores,
        "attempt_count": state["attempt_count"] + 1,
    }
```

### grade_documents_node (文档评估)

LLM + Rerank 分数综合评估文档相关性。

```python
async def grade_documents_node(state: RAGState) -> dict:
    docs = state["retrieved_docs"]
    scores = state["rerank_scores"]
    query = state["current_query"]
    
    # Rerank 分数参考
    avg_rerank_score = sum(scores) / len(scores) if scores else 0
    
    # LLM 评估
    prompt = f"""评估以下检索文档与问题的相关性。

问题: {query}

文档摘要:
{format_docs_summary(docs[:5])}

Rerank 平均分数: {avg_rerank_score:.3f}

请判断文档是否相关 (relevant/not_relevant)，并给出分数 0-1 和简要理由。
输出格式:
相关: yes/no
分数: 0.8
理由: 文档包含..."""

    llm = get_llm()
    response = await llm.ainvoke(prompt)
    
    is_relevant, score, reason = parse_grade_response(response.content)
    
    # 综合 Rerank 分数调整最终判断
    final_score = score * 0.7 + avg_rerank_score * 0.3
    is_relevant = final_score >= 0.5
    
    return {
        "is_relevant": is_relevant,
        "relevance_score": final_score,
        "grade_reason": reason,
    }
```

### transform_query_node (查询变换)

根据配置策略变换查询: stepback/hyde/multi_query。

```python
async def transform_query_node(state: RAGState) -> dict:
    query = state["original_query"]
    attempt = state["attempt_count"]
    
    # 按尝试次数选择策略
    strategies = ["stepback", "hyde", "multi_query"]
    strategy = strategies[min(attempt - 1, len(strategies) - 1)]
    
    if strategy == "stepback":
        new_queries = await generate_stepback_query(query)
    elif strategy == "hyde":
        new_queries = await generate_hyde_query(query)
    else:
        new_queries = await generate_multi_queries(query)
    
    # 合并原查询和新查询
    all_queries = [query] + new_queries
    
    return {
        "rewritten_queries": all_queries,
        "transform_type": strategy,
        "current_query": all_queries[0],
    }
```

### generate_node (生成回答)

基于检索结果生成最终回答。

```python
async def generate_node(state: RAGState) -> dict:
    docs = state["retrieved_docs"]
    query = state["original_query"]
    
    # 获取完整文档内容
    contexts = await fetch_full_documents(state["db"], docs)
    
    answer = await generate_answer(query, contexts)
    
    return {"final_answer": answer}
```

## 查询变换策略详细实现

### Step-back (后退问题)

生成更抽象的高层问题，扩展检索范围。

```python
async def generate_stepback_query(query: str) -> list[str]:
    prompt = f"""你是一个问题改写专家。请将用户的具体问题改写成一个更抽象、更宽泛的高层问题。

原问题: {query}

改写原则:
1. 提取问题的核心概念
2. 移除具体细节和限定词
3. 保留关键实体名称

输出格式 (仅输出改写后的问题):
改写后的问题"""

    llm = get_llm()
    response = await llm.ainvoke(prompt)
    stepback = response.content.strip()
    
    return [stepback]
```

### HyDE (假设文档)

生成假设性文档回答，用假设文档进行检索。

```python
async def generate_hyde_query(query: str) -> list[str]:
    prompt = f"""请针对用户问题生成一个假设性的文档回答。
这个回答不需要完全准确，但应该包含可能相关的关键词和概念。

用户问题: {query}

假设文档回答 (150-200字):"""

    llm = get_llm()
    response = await llm.ainvoke(prompt)
    hyde_doc = response.content.strip()
    
    return [hyde_doc]
```

### Multi-Query (多查询)

生成多个相关子问题并行检索。

```python
async def generate_multi_queries(query: str) -> list[str]:
    prompt = f"""请针对用户问题生成 3 个相关的子问题或不同角度的问题。

原问题: {query}

输出格式 (每行一个问题):
1. ...
2. ...
3. ..."""

    llm = get_llm()
    response = await llm.ainvoke(prompt)
    
    lines = response.content.strip().split("\n")
    queries = [line.split(". ", 1)[-1].strip() for line in lines if line.strip()]
    
    return queries[:3]
```

## API 端点设计

### 请求/响应模型

```python
# app/schemas/multi_turn_chat.py
from pydantic import BaseModel, Field
from uuid import UUID
from app.services.rerank import RerankProvider

class MultiTurnChatRequest(BaseModel):
    session_id: UUID
    message: str
    max_attempts: int = Field(default=2, ge=1, le=5)
    rerank_provider: RerankProvider | None = None
    rerank_model: str | None = None
    rerank_top_n: int | None = None

class RetrievalTrace(BaseModel):
    attempt: int
    query: str
    transform_type: str | None
    retrieved_count: int
    relevance_score: float
    is_relevant: bool
    grade_reason: str

class MultiTurnChatResponse(BaseModel):
    session_id: UUID
    answer: str
    attempts_used: int
    final_relevance_score: float
    trace: list[RetrievalTrace]
```

### API 端点

```python
# app/api/v1/multi_turn_chat.py
from fastapi import APIRouter, status
from app.core.deps import CurrentUser, DBSession
from app.schemas.multi_turn_chat import MultiTurnChatRequest, MultiTurnChatResponse
from app.services.multi_turn_rag import run_multi_turn_rag

router = APIRouter(prefix="/multi-turn-chat", tags=["multi-turn-chat"])

@router.post("/ask", response_model=MultiTurnChatResponse, status_code=status.HTTP_200_OK)
async def ask_multi_turn_chat(
    request: MultiTurnChatRequest,
    db: DBSession,
    current_user: CurrentUser,
):
    # 验证 session 所有权
    session = await get_owned_session(db, current_user.id, request.session_id)
    
    # 获取对话历史
    history = await get_session_history(db, session.id)
    
    # 运行多轮 RAG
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
    
    # 保存消息
    await save_messages(db, session.id, request.message, result["answer"])
    
    return MultiTurnChatResponse(
        session_id=session.id,
        answer=result["answer"],
        attempts_used=result["attempts_used"],
        final_relevance_score=result["relevance_score"],
        trace=result["trace"],
    )
```

### 配置项扩展

```python
# app/config.py 新增配置
class Settings(BaseModel):
    # ... 现有配置 ...
    
    # Multi-turn RAG
    rag_max_attempts: int = 2
    rag_llm_grade_weight: float = 0.7
    rag_rerank_grade_weight: float = 0.3
    rag_relevance_threshold: float = 0.5
```

## 错误处理与降级策略

### 错误处理

```python
# app/services/rag_nodes/grade.py
class GradeError(Exception):
    """文档评估错误"""
    pass

class TransformError(Exception):
    """查询变换错误"""
    pass

async def grade_documents_node(state: RAGState) -> dict:
    try:
        # ... 评估逻辑 ...
    except Exception as e:
        logger.warning("grade_failed", extra={"error": str(e)})
        return {
            "is_relevant": True,
            "relevance_score": 0.5,
            "grade_reason": f"评估失败，降级处理: {str(e)}",
        }

async def transform_query_node(state: RAGState) -> dict:
    try:
        # ... 变换逻辑 ...
    except Exception as e:
        logger.warning("transform_failed", extra={"error": str(e)})
        return {
            "rewritten_queries": [state["original_query"]],
            "transform_type": "fallback",
            "current_query": state["original_query"],
        }
```

### 超时控制

```python
# app/services/multi_turn_rag.py
import asyncio

async def run_multi_turn_rag(...) -> dict:
    try:
        result = await asyncio.wait_for(
            graph.ainvoke(initial_state),
            timeout=60  # 总超时 60 秒
        )
    except asyncio.TimeoutError:
        return await fallback_single_retrieve(db, query)
```

### 降级策略

```python
async def fallback_single_retrieve(db, query) -> dict:
    """多轮 RAG 失败时降级为单次检索"""
    contexts = await retrieve_context(db, query)
    answer = await generate_answer(query, contexts)
    
    return {
        "answer": answer,
        "attempts_used": 1,
        "relevance_score": 0.0,
        "trace": [{"attempt": 1, "is_relevant": True, "grade_reason": "降级模式"}],
    }
```

## 测试策略

### 单元测试

```python
# tests/unit/test_rag_nodes.py

@pytest.mark.asyncio
async def test_rewrite_question_node_with_history():
    """测试带历史的查询重写"""
    state = RAGState(
        original_query="它是什么时候建的?",
        chat_history=[
            {"role": "user", "content": "故宫在哪里?"},
            {"role": "assistant", "content": "故宫位于北京..."},
        ],
        attempt_count=0,
        max_attempts=2,
    )
    result = await rewrite_question_node(state)
    assert "故宫" in result["current_query"]

@pytest.mark.asyncio
async def test_grade_documents_node_relevant():
    """测试文档评估 - 相关"""
    state = RAGState(
        current_query="故宫历史",
        retrieved_docs=[mock_candidate],
        rerank_scores=[0.85],
        attempt_count=1,
        max_attempts=2,
    )
    result = await grade_documents_node(state)
    assert result["is_relevant"] == True

@pytest.mark.asyncio
async def test_transform_query_node_stepback():
    """测试 Step-back 查询变换"""
    state = RAGState(
        original_query="故宫的门票多少钱?",
        attempt_count=1,
        max_attempts=3,
    )
    result = await transform_query_node(state)
    assert len(result["rewritten_queries"]) > 0
    assert result["transform_type"] == "stepback"
```

### 集成测试

```python
# tests/integration/test_multi_turn_rag.py

@pytest.mark.asyncio
@pytest.mark.integration
async def test_multi_turn_rag_full_flow(db_session):
    """测试完整多轮 RAG 流程"""
    result = await run_multi_turn_rag(
        db=db_session,
        query="测试问题",
        chat_history=[],
        max_attempts=2,
    )
    assert "answer" in result
    assert result["attempts_used"] >= 1

@pytest.mark.asyncio
@pytest.mark.integration
async def test_multi_turn_rag_with_retry(db_session):
    """测试检索不满意时的重试"""
    result = await run_multi_turn_rag(
        db=db_session,
        query="非常冷门的问题xyz123",
        chat_history=[],
        max_attempts=3,
    )
    assert result["attempts_used"] <= 3
```

## 实现计划概要

### 阶段 1: 基础设施 (预计 2-3 小时)

| 任务 | 文件 | 说明 |
|------|------|------|
| 添加依赖 | `pyproject.toml` | langgraph>=1.0 |
| 定义 State | `app/services/rag_state.py` | TypedDict 状态定义 |
| 创建节点目录 | `app/services/rag_nodes/__init__.py` | 节点模块初始化 |

### 阶段 2: 核心节点实现 (预计 4-5 小时)

| 任务 | 文件 | 说明 |
|------|------|------|
| 查询重写节点 | `app/services/rag_nodes/rewrite.py` | 基于历史重写 |
| 检索节点 | `app/services/rag_nodes/retrieve.py` | 复用 retriever.py |
| 文档评估节点 | `app/services/rag_nodes/grade.py` | LLM + Rerank 评估 |
| 查询变换节点 | `app/services/rag_nodes/transform.py` | stepback/hyde/multi-query |
| 生成回答节点 | `app/services/rag_nodes/generate.py` | 最终回答生成 |

### 阶段 3: Graph 与 API (预计 2-3 小时)

| 任务 | 文件 | 说明 |
|------|------|------|
| Graph 构建 | `app/services/multi_turn_rag.py` | StateGraph 编排 |
| Schema 定义 | `app/schemas/multi_turn_chat.py` | 请求/响应模型 |
| API 端点 | `app/api/v1/multi_turn_chat.py` | 新增路由 |
| 路由注册 | `app/api/v1/__init__.py` | 注册新路由 |

### 阶段 4: 配置与测试 (预计 2-3 小时)

| 任务 | 文件 | 说明 |
|------|------|------|
| 配置扩展 | `app/config.py` | 新增配置项 |
| 单元测试 | `tests/unit/test_rag_nodes.py` | 节点测试 |
| 集成测试 | `tests/integration/test_multi_turn_rag.py` | 完整流程测试 |

### 总计: 约 10-14 小时
