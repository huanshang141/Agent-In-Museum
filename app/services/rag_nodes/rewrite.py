import logging
from typing import Any

from app.services.rag import get_llm
from app.services.rag_state import RAGState

logger = logging.getLogger(__name__)


def _format_history(history: list[dict[str, str]]) -> str:
    """Format chat history into a string for rewrite prompt.

    Args:
        history: List of message dicts with 'role' and 'content' keys.

    Returns:
        Formatted string with role-prefixed messages.
    """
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
        return {
            "current_query": query,
            "trace": {"rewrite": {"original": query, "rewritten": None}},
        }

    prompt = f"""你是一个问题改写助手。你的任务是将当前问题改写成一个独立的、完整的、可独立理解的问题。

重要规则:
1. 必须输出一个完整的问题，不要输出陈述句或回答
2. 必须以疑问词开头（如"什么"、"怎么"、"为什么"、"多少"等）或包含疑问语气
3. 不要输出任何解释、说明或额外文字
4. 改写后的问题应该包含必要的上下文，使其可以脱离对话历史独立理解

对话历史:
{_format_history(history)}

当前问题: {query}

改写后的问题（仅输出问题本身，不要任何其他内容）:"""

    try:
        llm = get_llm()
        response = await llm.ainvoke(prompt)
        rewritten = response.content.strip() if response.content else query

        # Validate: rewritten query should not be too long or look like a statement
        if len(rewritten) > 200 or (
            not any(c in rewritten for c in "？?什么怎么为什么多少哪谁") and "请" not in rewritten
        ):
            logger.warning("rewrite_invalid_format", extra={"rewritten": rewritten})
            rewritten = query

        logger.info(
            "rewrite_completed", extra={"original": query, "rewritten": rewritten, "history_count": len(history)}
        )
    except Exception as e:
        logger.warning("rewrite_failed", extra={"error": str(e)})
        rewritten = query

    return {
        "current_query": rewritten,
        "trace": {"rewrite": {"original": query, "rewritten": rewritten}},
    }
