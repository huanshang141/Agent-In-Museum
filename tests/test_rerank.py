import pytest

from app.config import Settings
from app.services.rerank import (
    HeuristicReranker,
    NoopReranker,
    SiliconFlowReranker,
    VLLMReranker,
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
    settings = Settings(rerank_provider="noop")

    reranker = create_reranker(settings, provider="siliconflow")

    assert isinstance(reranker, SiliconFlowReranker)


def test_create_reranker_raises_for_unsupported_provider() -> None:
    settings = Settings(rerank_provider="heuristic")

    with pytest.raises(ValueError, match="Unsupported rerank provider: invalid"):
        create_reranker(settings, provider="invalid")
