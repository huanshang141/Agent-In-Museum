#!/usr/bin/env python3
"""
SiliconFlow Rerank 诊断测试脚本

测试SiliconFlow rerank API的调用是否正常
"""

import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import get_settings
from app.services.rerank import create_reranker, RerankProvider
from app.services.retrieval_types import RetrievalCandidate


def create_test_candidates() -> list[RetrievalCandidate]:
    """创建测试用的候选文档."""
    return [
        RetrievalCandidate(
            document_id="a7f5eeda-c2c4-4cc3-80a8-8ad2bad8c119",
            source="rrf",
            rank=1,
            score=0.0328,
            content="四羊方尊：商代晚期青铜礼器，器身四角各铸一只卷角羊，纹饰繁复，工艺精湛。",
            level=2,
            rrf_score=0.0328,
        ),
        RetrievalCandidate(
            document_id="93b5464f-4aaf-4389-882f-ea4871c2fde7",
            source="rrf",
            rank=2,
            score=0.0320,
            content="唐三彩骆驼载乐俑：唐代三彩明器，以骆驼驮载乐舞人物，生动反映丝绸之路文化交流。",
            level=2,
            rrf_score=0.0320,
        ),
        RetrievalCandidate(
            document_id="e4d7b331-0a22-4548-9ce5-6cda02ac9578",
            source="rrf",
            rank=3,
            score=0.0320,
            content="清明上河图：北宋风俗长卷，描绘汴京及汴河沿岸繁华景象，具有重要史料与艺术价值。",
            level=2,
            rrf_score=0.0320,
        ),
    ]


def test_siliconflow_config():
    """测试SiliconFlow配置."""
    print("=== SiliconFlow 配置检查 ===")

    settings = get_settings()

    print(f"Base URL: {settings.rerank_siliconflow_base_url}")
    print(f"Model: {settings.rerank_siliconflow_model}")
    print(f"Timeout: {settings.rerank_siliconflow_timeout}")

    api_key = settings.rerank_siliconflow_api_key
    if api_key:
        masked_key = api_key[:4] + "..." + api_key[-4:] if len(api_key) > 8 else "***"
        print(f"API Key: {masked_key}")
        return True
    else:
        print("❌ API Key: 未设置 (空字符串)")
        return False


def test_siliconflow_rerank_direct():
    """直接测试SiliconFlow rerank API调用."""
    print("\n=== SiliconFlow Rerank 直接调用测试 ===")

    settings = get_settings()

    # 检查API key
    api_key = settings.rerank_siliconflow_api_key.strip()
    if not api_key:
        print("❌ 错误: rerank_siliconflow_api_key 未设置")
        return False

    # 创建reranker
    try:
        reranker = create_reranker(settings, provider="siliconflow")
        print("✅ Reranker创建成功")
    except ValueError as e:
        print(f"❌ 创建Reranker失败: {e}")
        return False

    # 准备测试数据
    candidates = create_test_candidates()
    query = "请介绍四羊方尊的历史背景与文化意义"
    top_n = 3

    print(f"\n查询: {query}")
    print(f"候选文档数: {len(candidates)}")
    print(f"Top N: {top_n}")

    # 执行rerank
    try:
        print("\n正在调用SiliconFlow API...")
        import asyncio

        result = asyncio.get_event_loop().run_until_complete(
            asyncio.to_thread(reranker.rerank, query, candidates, top_n)
        )

        print(f"✅ 调用成功，返回结果数: {len(result)}")

        if result:
            for i, r in enumerate(result, 1):
                print(f"  [{i}] score={r.score:.4f}, id={r.document_id[:8]}..., content={r.content[:30]}...")
            return True
        else:
            print("⚠️ 返回结果为空列表！")
            return False

    except Exception as e:
        print(f"❌ 调用失败: {type(e).__name__}: {e}")
        import traceback

        traceback.print_exc()
        return False


def test_siliconflow_payload():
    """测试构建的请求payload."""
    print("\n=== SiliconFlow 请求Payload检查 ===")

    settings = get_settings()

    from app.services.rerank import _build_payload

    candidates = create_test_candidates()
    query = "请介绍四羊方尊的历史背景与文化意义"

    payload = _build_payload(
        model=settings.rerank_siliconflow_model,
        query=query,
        candidates=candidates,
        top_n=3,
        return_documents=True,
    )

    print("Payload结构:")
    print(f"  model: {payload.get('model')}")
    print(f"  query: {payload.get('query')}")
    print(f"  top_n: {payload.get('top_n')}")
    print(f"  return_documents: {payload.get('return_documents')}")
    print(f"  documents数量: {len(payload.get('documents', []))}")

    for i, doc in enumerate(payload.get("documents", [])[:2], 1):
        preview = doc[:50] + "..." if len(doc) > 50 else doc
        print(f"    [{i}] {preview}")


def test_with_real_api():
    """使用真实API进行测试."""
    print("\n=== 真实API调用测试 ===")

    import httpx
    import json

    settings = get_settings()

    api_key = settings.rerank_siliconflow_api_key.strip()
    if not api_key:
        print("❌ API key未设置，跳过测试")
        return

    url = f"{settings.rerank_siliconflow_base_url.rstrip('/')}/v1/rerank"

    candidates = create_test_candidates()
    query = "请介绍四羊方尊的历史背景与文化意义"

    payload = {
        "model": settings.rerank_siliconflow_model,
        "query": query,
        "documents": [c.content for c in candidates],
        "top_n": 3,
        "return_documents": True,
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    print(f"URL: {url}")
    print(f"Request payload: {json.dumps(payload, ensure_ascii=False, indent=2)}")

    try:
        response = httpx.post(
            url,
            json=payload,
            headers=headers,
            timeout=settings.rerank_siliconflow_timeout,
        )

        print(f"\nResponse status: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            print(f"Response data: {json.dumps(data, ensure_ascii=False, indent=2)}")
        else:
            print(f"❌ 错误响应: {response.text}")

    except Exception as e:
        print(f"❌ 请求失败: {type(e).__name__}: {e}")


def main():
    """主函数."""
    print("=" * 60)
    print("SiliconFlow Rerank 诊断测试")
    print("=" * 60)

    # 1. 检查配置
    config_ok = test_siliconflow_config()

    # 2. 检查payload
    test_siliconflow_payload()

    # 3. 直接API调用测试
    if config_ok:
        test_with_real_api()

    # 4. 通过reranker接口测试
    print("\n" + "=" * 60)
    test_siliconflow_rerank_direct()

    print("\n" + "=" * 60)
    print("诊断完成")


if __name__ == "__main__":
    main()
