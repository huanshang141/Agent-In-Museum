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
        return {"current_query": query}

    prompt = f"""基于对话历史，重写当前问题使其包含必要的上下文信息。

对话历史:
{_format_history(history)}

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
