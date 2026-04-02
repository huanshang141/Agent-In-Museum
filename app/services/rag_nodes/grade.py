import logging
import re
from typing import Any

from app.config import get_settings
from app.services.rag import get_llm
from app.services.rag_state import RAGState

logger = logging.getLogger(__name__)
settings = get_settings()


def parse_grade_response(response: str) -> tuple[bool, float, str]:
    """Parse LLM grading response to extract relevance, score, and reason.

    Args:
        response: Raw LLM response text containing relevance judgment.

    Returns:
        Tuple of (is_relevant, score, reason).
    """
    is_relevant = "yes" in response.lower() or "相关" in response
    score_match = re.search(r"分数[：:]\s*([\d.]+)", response)
    score = float(score_match.group(1)) if score_match else 0.5
    reason_match = re.search(r"理由[：:]\s*(.+)", response)
    reason = reason_match.group(1).strip() if reason_match else "无法解析理由"
    return is_relevant, score, reason


def _format_docs_summary(docs: list, max_docs: int = 5) -> str:
    """Format document list into a summary string for grading prompt.

    Args:
        docs: List of documents with content attribute.
        max_docs: Maximum number of documents to include.

    Returns:
        Formatted summary string with numbered document excerpts.
    """
    summaries = []
    for i, doc in enumerate(docs[:max_docs]):
        content = getattr(doc, "content", str(doc))
        summary = content[:200] + "..." if len(content) > 200 else content
        summaries.append(f"[{i + 1}] {summary}")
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

    final_score = score * settings.rag_llm_grade_weight + avg_rerank_score * settings.rag_rerank_grade_weight
    is_relevant = final_score >= settings.rag_relevance_threshold

    return {
        "is_relevant": is_relevant,
        "relevance_score": final_score,
        "grade_reason": reason,
    }
