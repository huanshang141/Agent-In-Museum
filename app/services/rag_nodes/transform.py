import logging
from typing import Any

from app.services.rag import get_llm
from app.services.rag_state import RAGState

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
    logger.info("transform_completed", extra={"original": query, "new_queries": new_queries, "strategy": strategy})

    return {
        "rewritten_queries": all_queries,
        "transform_type": strategy,
        "current_query": new_queries[0] if new_queries else query,
    }
