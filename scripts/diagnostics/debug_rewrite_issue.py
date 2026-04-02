"""Debug script to trace multi-turn RAG query rewriting issue."""

import asyncio
import logging

from app.services.rag_nodes.rewrite import rewrite_question_node
from app.services.rag_state import RAGState

logging.basicConfig(level=logging.INFO, format="%(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


async def test_rewrite_with_history():
    """Test rewrite with history containing previous LLM response."""

    history_with_assistant_response = [
        {"role": "user", "content": "故宫有什么文物"},
        {"role": "assistant", "content": "虽然您之前提到资料中没有相关信息，但我还是建议您去参观四羊方尊。"},
        {"role": "user", "content": "故宫的占地面积有多大"},
    ]

    state: RAGState = {
        "original_query": "故宫的占地面积有多大",
        "chat_history": history_with_assistant_response,
        "current_query": "故宫的占地面积有多大",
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
        "attempts": [],
    }

    result = await rewrite_question_node(state)

    logger.info(f"Original query: {state['original_query']}")
    logger.info(f"Rewritten query: {result['current_query']}")
    logger.info(f"History length: {len(history_with_assistant_response)}")

    return result


async def test_rewrite_without_history():
    """Test rewrite without history."""

    state: RAGState = {
        "original_query": "故宫的占地面积有多大",
        "chat_history": [],
        "current_query": "故宫的占地面积有多大",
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
        "attempts": [],
    }

    result = await rewrite_question_node(state)

    logger.info(f"Original query (no history): {state['original_query']}")
    logger.info(f"Rewritten query (no history): {result['current_query']}")

    return result


async def test_rewrite_with_reference():
    """Test rewrite with reference to previous context."""

    history_with_reference = [
        {"role": "user", "content": "介绍一下四羊方尊"},
        {"role": "assistant", "content": "四羊方尊是商代晚期的青铜礼器..."},
        {"role": "user", "content": "它有多高"},
    ]

    state: RAGState = {
        "original_query": "它有多高",
        "chat_history": history_with_reference,
        "current_query": "它有多高",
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
        "attempts": [],
    }

    result = await rewrite_question_node(state)

    logger.info(f"Original query (with reference): {state['original_query']}")
    logger.info(f"Rewritten query (with reference): {result['current_query']}")

    return result


async def main():
    """Run all tests."""
    logger.info("=" * 60)
    logger.info("Testing rewrite WITH history containing assistant response")
    logger.info("=" * 60)
    await test_rewrite_with_history()

    logger.info("\n" + "=" * 60)
    logger.info("Testing rewrite WITHOUT history")
    logger.info("=" * 60)
    await test_rewrite_without_history()

    logger.info("\n" + "=" * 60)
    logger.info("Testing rewrite WITH reference to previous context")
    logger.info("=" * 60)
    await test_rewrite_with_reference()


if __name__ == "__main__":
    asyncio.run(main())
