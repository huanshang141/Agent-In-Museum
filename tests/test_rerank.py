import pytest

from app.config import Settings
from app.services.rerank import (
    HeuristicReranker,
    NoopReranker,
    SiliconFlowReranker,
    SiliconFlowRerankerConfig,
    VLLMReranker,
    VLLMRerankerConfig,
    create_reranker,
)
from app.services.retrieval_types import RetrievalCandidate


def test_noop_reranker_preserves_input_order() -> None:
    reranker = NoopReranker()
    data = [
        RetrievalCandidate(document_id="a", source="rrf", rank=1, score=0.5, content="四羊方尊在商代晚期"),
        RetrievalCandidate(document_id="b", source="rrf", rank=2, score=0.4, content="唐三彩见于唐代"),
    ]

    out = reranker.rerank("四羊方尊", data, top_n=2)

    assert [item.document_id for item in out] == ["a", "b"]


def test_heuristic_reranker_promotes_keyword_overlap() -> None:
    reranker = HeuristicReranker()
    data = [
        RetrievalCandidate(document_id="a", source="rrf", rank=1, score=0.4, rrf_score=0.4, content="这是一段泛化描述"),
        RetrievalCandidate(
            document_id="b", source="rrf", rank=2, score=0.3, rrf_score=0.3, content="四羊方尊是商代礼器"
        ),
    ]

    out = reranker.rerank("四羊方尊", data, top_n=2)

    assert out[0].document_id == "b"


def test_create_reranker_uses_explicit_provider_first() -> None:
    settings = Settings(rerank_provider="heuristic")

    reranker = create_reranker(settings, provider="noop")

    assert isinstance(reranker, NoopReranker)


def test_create_reranker_uses_settings_provider_when_unspecified() -> None:
    settings = Settings(rerank_provider="vllm")

    reranker = create_reranker(settings)

    assert isinstance(reranker, VLLMReranker)


def test_create_reranker_creates_vllm_reranker() -> None:
    settings = Settings(rerank_provider="noop")

    reranker = create_reranker(settings, provider="vllm")

    assert isinstance(reranker, VLLMReranker)


def test_create_reranker_creates_siliconflow_reranker() -> None:
    settings = Settings(rerank_provider="noop", rerank_siliconflow_api_key="test-key")

    reranker = create_reranker(settings, provider="siliconflow")

    assert isinstance(reranker, SiliconFlowReranker)


def test_create_reranker_raises_for_siliconflow_without_api_key() -> None:
    settings = Settings(rerank_provider="noop", rerank_siliconflow_api_key="   ")

    with pytest.raises(
        ValueError,
        match="rerank_siliconflow_api_key is required for provider 'siliconflow'",
    ):
        create_reranker(settings, provider="siliconflow")


def test_create_reranker_wires_vllm_settings_into_config() -> None:
    settings = Settings(
        rerank_provider="vllm",
        rerank_vllm_base_url="http://vllm.local",
        rerank_vllm_model="my-model",
        rerank_vllm_timeout=7.5,
        rerank_vllm_endpoint="/custom/rerank",
        rerank_return_documents=False,
    )

    reranker = create_reranker(settings)

    assert isinstance(reranker, VLLMReranker)
    assert reranker.config == VLLMRerankerConfig(
        base_url="http://vllm.local",
        model="my-model",
        timeout=7.5,
        endpoint="/custom/rerank",
        return_documents=False,
    )


def test_create_reranker_wires_siliconflow_settings_into_config() -> None:
    settings = Settings(
        rerank_provider="siliconflow",
        rerank_siliconflow_base_url="https://siliconflow.example",
        rerank_siliconflow_api_key="token-123",
        rerank_siliconflow_model="sf-model",
        rerank_siliconflow_timeout=9.2,
        rerank_return_documents=False,
    )

    reranker = create_reranker(settings)

    assert isinstance(reranker, SiliconFlowReranker)
    assert reranker.config == SiliconFlowRerankerConfig(
        base_url="https://siliconflow.example",
        api_key="token-123",
        model="sf-model",
        timeout=9.2,
        return_documents=False,
    )


def test_vllm_reranker_raises_not_implemented() -> None:
    reranker = VLLMReranker(
        VLLMRerankerConfig(
            base_url="http://localhost:8000",
            model="Qwen/Qwen3-Reranker-8B",
            timeout=3.0,
            endpoint="/v1/rerank",
            return_documents=True,
        )
    )

    with pytest.raises(NotImplementedError):
        reranker.rerank("query", [], top_n=1)


def test_siliconflow_reranker_raises_not_implemented() -> None:
    reranker = SiliconFlowReranker(
        SiliconFlowRerankerConfig(
            base_url="https://api.siliconflow.cn",
            api_key="token-123",
            model="BAAI/bge-reranker-v2-m3",
            timeout=3.0,
            return_documents=True,
        )
    )

    with pytest.raises(NotImplementedError):
        reranker.rerank("query", [], top_n=1)


def test_create_reranker_raises_for_unsupported_provider() -> None:
    settings = Settings(rerank_provider="heuristic")

    with pytest.raises(ValueError, match="Unsupported rerank provider: invalid"):
        create_reranker(settings, provider="invalid")
