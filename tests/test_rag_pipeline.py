#!/usr/bin/env python3
"""
RAG链路完整性测试脚本

测试内容：
1. Dense检索（Milvus向量检索）
2. Sparse检索（BM25稀疏检索）
3. RRF融合（Reciprocal Rank Fusion）
4. Rerank重排序
5. Final上下文构建

使用方法：
    cd /home/singer/Agent-In-Museum && uv run python tests/test_rag_pipeline.py

预期结果：
- Dense和Sparse返回的文档ID集合应该一致
- RRF融合后文档数量合理
- Rerank真正改变排序（如果使用vllm/siliconflow）
- Final上下文正确构建
"""

from __future__ import annotations

import asyncio
import sys
from typing import Any

# 添加项目根目录到Python路径
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import get_settings
from app.database import async_session_maker
from app.services.dense_retrieval import dense_retrieve
from app.services.fusion import rrf_fuse
from app.services.rag import retrieve_context_with_trace
from app.services.retrieval_types import RetrievalCandidate
from app.services.sparse_retrieval import sparse_retrieve


async def check_data_consistency() -> dict[str, Any]:
    """检查Milvus和PostgreSQL数据一致性."""
    from app.models.document import Document
    from app.services.milvus import COLLECTION_NAME, get_milvus_client
    from sqlalchemy import select

    print("=== 数据一致性检查 ===")

    async with async_session_maker() as db:
        # 获取PostgreSQL中的L2文档
        result = await db.execute(select(Document).where(Document.level == 2))
        pg_docs = result.scalars().all()
        pg_ids = {str(d.id) for d in pg_docs}
        print(f"PostgreSQL L2文档数: {len(pg_ids)}")

    # 获取Milvus中的向量
    client = get_milvus_client()
    client.load_collection(COLLECTION_NAME)
    milvus_results = client.query(
        collection_name=COLLECTION_NAME,
        filter="",
        output_fields=["id", "document_id"],
        limit=100,
    )
    milvus_ids = {r["document_id"] for r in milvus_results}
    print(f"Milvus向量数: {len(milvus_ids)}")

    # 检查一致性
    only_in_milvus = milvus_ids - pg_ids
    only_in_pg = pg_ids - milvus_ids

    if only_in_milvus:
        print(f"⚠️  Milvus中有但PostgreSQL中没有: {len(only_in_milvus)}个")
        for doc_id in list(only_in_milvus)[:3]:
            print(f"    - {doc_id}")
    else:
        print("✅ Milvus和PostgreSQL数据一致")

    if only_in_pg:
        print(f"⚠️  PostgreSQL中有但Milvus中没有: {len(only_in_pg)}个")

    return {
        "pg_count": len(pg_ids),
        "milvus_count": len(milvus_ids),
        "consistent": len(only_in_milvus) == 0 and len(only_in_pg) == 0,
        "pg_ids": pg_ids,
        "milvus_ids": milvus_ids,
    }


async def run_dense_retrieval(query: str) -> list[RetrievalCandidate]:
    """测试Dense检索."""
    print("\n=== Dense检索测试 ===")

    hits = await dense_retrieve(query=query, exhibit_id=None, top_k=24)
    print(f"返回结果数: {len(hits)}")

    candidates = []
    for i, hit in enumerate(hits, 1):
        candidates.append(
            RetrievalCandidate(
                document_id=hit.document_id,
                source="dense",
                rank=i,
                score=hit.score,
            )
        )
        print(f"  rank={i}, score={hit.score:.4f}, id={hit.document_id[:8]}...")

    return candidates


async def run_sparse_retrieval(query: str) -> list[RetrievalCandidate]:
    """测试Sparse检索."""
    print("\n=== Sparse检索测试 ===")

    async with async_session_maker() as db:
        hits = await sparse_retrieve(db=db, query=query, exhibit_id=None, top_k=24)

    print(f"返回结果数: {len(hits)}")

    candidates = []
    for i, hit in enumerate(hits, 1):
        candidates.append(
            RetrievalCandidate(
                document_id=hit.document_id,
                source="sparse",
                rank=i,
                score=hit.score,
                content=hit.content,
                parent_id=hit.parent_id,
                level=hit.level,
            )
        )
        print(f"  rank={i}, score={hit.score:.4f}, id={hit.document_id[:8]}...")

    return candidates


async def run_rrf_fusion(
    dense_candidates: list[RetrievalCandidate],
    sparse_candidates: list[RetrievalCandidate],
) -> list[RetrievalCandidate]:
    """测试RRF融合."""
    print("\n=== RRF融合测试 ===")

    fused = rrf_fuse(dense_candidates, sparse_candidates, k=60)
    print(f"融合后结果数: {len(fused)}")

    for i, candidate in enumerate(fused, 1):
        candidate.rank = i
        print(
            f"  rank={i}, rrf_score={candidate.rrf_score:.4f}, "
            f"sources={candidate.meta.get('sources', 'unknown')}, "
            f"id={candidate.document_id[:8]}..."
        )

    return fused


async def run_full_rag_pipeline(query: str) -> dict[str, Any]:
    """测试完整RAG链路."""
    print("\n=== 完整RAG链路测试 ===")
    print(f"查询: {query}")

    settings = get_settings()
    print(f"Rerank provider: {settings.rerank_provider}")

    async with async_session_maker() as db:
        contexts, trace = await retrieve_context_with_trace(
            db=db, query=query, exhibit_id=None
        )

    # 检查各阶段
    stages = ["dense", "sparse", "rrf", "rerank", "final_context"]
    print("\n各阶段文档数:")
    for stage in stages:
        count = len(trace.get(stage, []))
        print(f"  {stage}: {count}")

    # 检查RRF分数
    print("\nRRF阶段分数:")
    for item in trace.get("rrf", []):
        print(f"  rank={item['rank']}, score={item['score']:.4f}, id={item['document_id'][:8]}...")

    # 检查Rerank是否改变了顺序
    rrf_order = [item["document_id"] for item in trace.get("rrf", [])]
    rerank_order = [item["document_id"] for item in trace.get("rerank", [])]

    if rrf_order == rerank_order:
        print("\n⚠️  Rerank没有改变文档顺序")
        if settings.rerank_provider == "heuristic":
            print("   (使用heuristic reranker时这是正常的，因为没有明显的特征差异)")
    else:
        print("\n✅ Rerank改变了文档顺序")

    # 检查Final上下文
    print(f"\nFinal上下文数量: {len(contexts)}")
    for i, ctx in enumerate(contexts[:2], 1):
        preview = ctx[:100] + "..." if len(ctx) > 100 else ctx
        print(f"  [{i}] {preview}")

    return {
        "contexts": contexts,
        "trace": trace,
        "rrf_changed": rrf_order != rerank_order,
    }


async def main() -> int:
    """主函数."""
    print("=" * 60)
    print("RAG链路完整性测试")
    print("=" * 60)

    # 1. 数据一致性检查
    consistency = await check_data_consistency()
    if not consistency["consistent"]:
        print("\n⚠️  数据不一致，建议清理Milvus并重新索引")

    # 2. 测试查询
    query = "请介绍四羊方尊的历史背景与文化意义"

    # 3. 单独测试各组件
    dense_candidates = await run_dense_retrieval(query)
    sparse_candidates = await run_sparse_retrieval(query)

    # 4. 检查ID一致性
    dense_ids = {c.document_id for c in dense_candidates}
    sparse_ids = {c.document_id for c in sparse_candidates}

    print("\n=== ID一致性检查 ===")
    print(f"Dense IDs: {len(dense_ids)}")
    print(f"Sparse IDs: {len(sparse_ids)}")
    print(f"交集: {len(dense_ids & sparse_ids)}")
    print(f"只在Dense中: {len(dense_ids - sparse_ids)}")
    print(f"只在Sparse中: {len(sparse_ids - dense_ids)}")

    if dense_ids != sparse_ids:
        print("\n⚠️  Dense和Sparse返回的文档ID不一致！")
        if dense_ids - sparse_ids:
            print(f"   Dense独有: {dense_ids - sparse_ids}")
        if sparse_ids - dense_ids:
            print(f"   Sparse独有: {sparse_ids - dense_ids}")
    else:
        print("\n✅ Dense和Sparse文档ID完全一致")

    # 5. 测试RRF融合
    if dense_candidates and sparse_candidates:
        fused = await run_rrf_fusion(dense_candidates, sparse_candidates)

    # 6. 测试完整链路
    result = await run_full_rag_pipeline(query)

    # 7. 总结
    print("\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)

    all_pass = True

    if consistency["consistent"]:
        print("✅ 数据一致性: 通过")
    else:
        print("❌ 数据一致性: 失败")
        all_pass = False

    if dense_ids == sparse_ids:
        print("✅ Dense/Sparse ID一致性: 通过")
    else:
        print("❌ Dense/Sparse ID一致性: 失败")
        all_pass = False

    if len(result["contexts"]) > 0:
        print(f"✅ 上下文生成: 通过 ({len(result['contexts'])} 个上下文)")
    else:
        print("❌ 上下文生成: 失败")
        all_pass = False

    print("=" * 60)
    if all_pass:
        print("🎉 所有测试通过！")
        return 0
    else:
        print("⚠️  部分测试失败，请检查上述问题")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
