import pytest


@pytest.mark.integration
@pytest.mark.live_api
async def test_siliconflow_reranker_live(require_api_key):
    """测试真实的SiliconFlow服务"""
    from app.config import Settings
    from app.services.rerank import SiliconFlowReranker

    settings = Settings(_env_file=None)
    reranker = SiliconFlowReranker(
        api_key=require_api_key,
        base_url=settings.rerank_siliconflow_base_url,
        model=settings.rerank_siliconflow_model,
        timeout=settings.rerank_siliconflow_timeout,
    )

    query = "测试查询"
    documents = ["文档1", "文档2", "文档3"]

    results = await reranker.rerank(query=query, documents=documents, top_n=2)

    assert len(results) == 2
    assert all("relevance_score" in result for result in results)
