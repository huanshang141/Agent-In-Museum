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
