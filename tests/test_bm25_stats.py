"""BM25统计一致性测试.

测试BM25统计更新的幂等性和一致性:
- 重复更新同一文档不应重复累加doc_freq
- 删除文档应递减doc_freq
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from app.models.bm25 import BM25DocStats
from app.services.bm25_stats import BM25StatsManager


@pytest.mark.asyncio
async def test_update_document_stats_is_idempotent_for_same_content(db_session):
    """测试重复更新同一文档不会重复累加doc_freq."""
    manager = BM25StatsManager(db_session)
    doc_id = str(uuid.uuid4())
    text = "四羊方尊 商代 青铜器"

    await manager.update_document_stats(doc_id, text)
    await manager.update_document_stats(doc_id, text)
    await db_session.commit()

    freqs = await manager.get_doc_freqs(["四羊方尊", "商代", "青铜器"])
    assert freqs["四羊方尊"] == 1
    assert freqs["商代"] == 1
    assert freqs["青铜器"] == 1


@pytest.mark.asyncio
async def test_update_document_stats_handles_content_change(db_session):
    """测试更新文档内容时doc_freq正确变化."""
    manager = BM25StatsManager(db_session)
    doc_id = str(uuid.uuid4())

    await manager.update_document_stats(doc_id, "四羊方尊 商代 青铜器")
    await db_session.commit()

    freqs = await manager.get_doc_freqs(["四羊方尊", "商代", "青铜器"])
    assert freqs["四羊方尊"] == 1

    await manager.update_document_stats(doc_id, "四羊方尊 汉代 玉器")
    await db_session.commit()

    freqs = await manager.get_doc_freqs(["四羊方尊", "商代", "青铜器", "汉代", "玉器"])
    assert freqs["四羊方尊"] == 1
    assert freqs.get("商代", 0) == 0
    assert freqs.get("青铜器", 0) == 0
    assert freqs["汉代"] == 1
    assert freqs["玉器"] == 1


@pytest.mark.asyncio
async def test_delete_document_stats_decrements_doc_freq(db_session):
    """测试删除文档统计时doc_freq正确递减."""
    manager = BM25StatsManager(db_session)
    doc_id = str(uuid.uuid4())
    text = "四羊方尊 商代 青铜器"

    await manager.update_document_stats(doc_id, text)
    await db_session.commit()

    freqs = await manager.get_doc_freqs(["四羊方尊", "商代", "青铜器"])
    assert freqs["四羊方尊"] == 1

    await manager.delete_document_stats(doc_id)
    await db_session.commit()

    freqs = await manager.get_doc_freqs(["四羊方尊", "商代", "青铜器"])
    assert freqs.get("四羊方尊", 0) == 0
    assert freqs.get("商代", 0) == 0
    assert freqs.get("青铜器", 0) == 0

    result = await db_session.execute(select(BM25DocStats).where(BM25DocStats.document_id == uuid.UUID(doc_id)))
    assert result.scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_multiple_documents_share_term_correctly(db_session):
    """测试多个文档共享同一词时doc_freq正确."""
    manager = BM25StatsManager(db_session)
    doc_id_1 = str(uuid.uuid4())
    doc_id_2 = str(uuid.uuid4())

    await manager.update_document_stats(doc_id_1, "四羊方尊 商代")
    await manager.update_document_stats(doc_id_2, "四羊方尊 汉代")
    await db_session.commit()

    freqs = await manager.get_doc_freqs(["四羊方尊", "商代", "汉代"])
    assert freqs["四羊方尊"] == 2
    assert freqs["商代"] == 1
    assert freqs["汉代"] == 1

    await manager.delete_document_stats(doc_id_1)
    await db_session.commit()

    freqs = await manager.get_doc_freqs(["四羊方尊", "商代", "汉代"])
    assert freqs["四羊方尊"] == 1
    assert freqs.get("商代", 0) == 0
    assert freqs["汉代"] == 1
