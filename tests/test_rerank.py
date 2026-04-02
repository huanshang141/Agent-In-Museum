import httpx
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


def test_heuristic_reranker_promotes_exact_phrase_match() -> None:
    reranker = HeuristicReranker()
    data = [
        RetrievalCandidate(document_id="a", source="rrf", rank=1, score=0.9, rrf_score=0.9, content="泛化描述"),
        RetrievalCandidate(
            document_id="b", source="rrf", rank=2, score=0.1, rrf_score=0.1, content="四羊方尊是商代礼器"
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


def test_vllm_reranker_maps_response_indexes_to_candidates(monkeypatch: pytest.MonkeyPatch) -> None:
    reranker = VLLMReranker(
        VLLMRerankerConfig(
            base_url="http://localhost:8000",
            model="Qwen/Qwen3-Reranker-8B",
            timeout=3.0,
            endpoint="/v1/rerank",
            return_documents=True,
        )
    )
    candidates = [
        RetrievalCandidate(document_id="doc-a", source="rrf", rank=9, score=0.2, content="A"),
        RetrievalCandidate(document_id="doc-b", source="rrf", rank=8, score=0.3, content="B", meta={"origin": "dense"}),
        RetrievalCandidate(document_id="doc-c", source="rrf", rank=7, score=0.4, content="C"),
    ]

    class FakeResponse:
        def __init__(self) -> None:
            self.status_code = 200

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return {
                "results": [
                    {"index": 2, "relevance_score": 0.93},
                    {"index": 1, "relevance_score": 0.79},
                ],
                "usage": {"total_tokens": 45},
            }

    def fake_post(
        url: str, *, json: dict[str, object], timeout: float, headers: dict[str, str] | None = None
    ) -> FakeResponse:
        assert url == "http://localhost:8000/v1/rerank"
        assert json == {
            "model": "Qwen/Qwen3-Reranker-8B",
            "query": "query",
            "documents": ["A", "B", "C"],
            "top_n": 2,
            "return_documents": True,
        }
        assert timeout == 3.0
        assert headers is None
        return FakeResponse()

    monkeypatch.setattr("app.services.rerank.httpx.post", fake_post)

    out = reranker.rerank("query", candidates, top_n=2)

    assert [item.document_id for item in out] == ["doc-c", "doc-b"]
    assert [item.rank for item in out] == [1, 2]
    assert [item.score for item in out] == [0.93, 0.79]
    assert out[0].meta["rerank_provider"] == "vllm"
    assert out[0].meta["rerank_model"] == "Qwen/Qwen3-Reranker-8B"
    assert out[0].meta["rerank_input_tokens"] == 45
    assert "rerank_latency_ms" in out[0].meta
    assert out[1].meta["origin"] == "dense"


def test_vllm_reranker_fallbacks_to_rerank_endpoint_on_404(monkeypatch: pytest.MonkeyPatch) -> None:
    reranker = VLLMReranker(
        VLLMRerankerConfig(
            base_url="http://localhost:8000",
            model="Qwen/Qwen3-Reranker-8B",
            timeout=3.0,
            endpoint="/v1/rerank",
            return_documents=True,
        )
    )
    candidates = [RetrievalCandidate(document_id="doc-a", source="rrf", rank=1, score=0.1, content="A")]

    class NotFoundResponse:
        status_code = 404

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return {"results": []}

    class SuccessResponse:
        status_code = 200

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return {"results": [{"index": 0, "relevance_score": 0.6}]}

    calls: list[str] = []

    def fake_post(
        url: str, *, json: dict[str, object], timeout: float, headers: dict[str, str] | None = None
    ) -> object:
        del json, timeout, headers
        calls.append(url)
        if url.endswith("/v1/rerank"):
            return NotFoundResponse()
        return SuccessResponse()

    monkeypatch.setattr("app.services.rerank.httpx.post", fake_post)

    out = reranker.rerank("query", candidates, top_n=1)

    assert calls == ["http://localhost:8000/v1/rerank", "http://localhost:8000/rerank"]
    assert len(out) == 1
    assert out[0].score == 0.6


def test_vllm_reranker_wraps_timeout_with_provider_context(monkeypatch: pytest.MonkeyPatch) -> None:
    reranker = VLLMReranker(
        VLLMRerankerConfig(
            base_url="http://localhost:8000",
            model="Qwen/Qwen3-Reranker-8B",
            timeout=3.0,
            endpoint="/v1/rerank",
            return_documents=True,
        )
    )
    candidates = [RetrievalCandidate(document_id="doc-a", source="rrf", rank=1, score=0.1, content="A")]

    def fake_post(
        url: str, *, json: dict[str, object], timeout: float, headers: dict[str, str] | None = None
    ) -> object:
        del json, timeout, headers
        raise httpx.TimeoutException("timed out", request=httpx.Request("POST", url))

    monkeypatch.setattr("app.services.rerank.httpx.post", fake_post)

    with pytest.raises(RuntimeError, match="provider=vllm"):
        reranker.rerank("query", candidates, top_n=1)


def test_remote_reranker_returns_empty_when_response_json_is_not_dict(monkeypatch: pytest.MonkeyPatch) -> None:
    reranker = SiliconFlowReranker(
        SiliconFlowRerankerConfig(
            base_url="https://api.siliconflow.cn",
            api_key="token-123",
            model="BAAI/bge-reranker-v2-m3",
            timeout=3.0,
            return_documents=True,
        )
    )
    candidates = [RetrievalCandidate(document_id="doc-a", source="rrf", rank=1, score=0.1, content="A")]

    class FakeResponse:
        status_code = 200

        def raise_for_status(self) -> None:
            return None

        def json(self) -> list[object]:
            return ["not", "a", "dict"]

    def fake_post(
        url: str, *, json: dict[str, object], timeout: float, headers: dict[str, str] | None = None
    ) -> FakeResponse:
        del url, json, timeout, headers
        return FakeResponse()

    monkeypatch.setattr("app.services.rerank.httpx.post", fake_post)

    assert reranker.rerank("query", candidates, top_n=1) == []


def test_remote_rerankers_clip_top_n_to_candidate_count(monkeypatch: pytest.MonkeyPatch) -> None:
    vllm = VLLMReranker(
        VLLMRerankerConfig(
            base_url="http://localhost:8000",
            model="Qwen/Qwen3-Reranker-8B",
            timeout=3.0,
            endpoint="/v1/rerank",
            return_documents=True,
        )
    )
    siliconflow = SiliconFlowReranker(
        SiliconFlowRerankerConfig(
            base_url="https://api.siliconflow.cn",
            api_key="token-123",
            model="BAAI/bge-reranker-v2-m3",
            timeout=3.0,
            return_documents=True,
        )
    )
    candidates = [RetrievalCandidate(document_id="doc-a", source="rrf", rank=1, score=0.1, content="A")]

    class FakeResponse:
        status_code = 200

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return {"results": []}

    captured_payloads: list[dict[str, object]] = []

    def fake_post(
        url: str, *, json: dict[str, object], timeout: float, headers: dict[str, str] | None = None
    ) -> FakeResponse:
        del url, timeout, headers
        captured_payloads.append(json)
        return FakeResponse()

    monkeypatch.setattr("app.services.rerank.httpx.post", fake_post)

    vllm.rerank("query", candidates, top_n=3)
    siliconflow.rerank("query", candidates, top_n=5)

    assert captured_payloads[0]["top_n"] == 1
    assert captured_payloads[1]["top_n"] == 1


def test_siliconflow_reranker_sends_auth_and_maps_tokens(monkeypatch: pytest.MonkeyPatch) -> None:
    reranker = SiliconFlowReranker(
        SiliconFlowRerankerConfig(
            base_url="https://api.siliconflow.cn",
            api_key="token-123",
            model="BAAI/bge-reranker-v2-m3",
            timeout=3.0,
            return_documents=True,
        )
    )
    candidates = [
        RetrievalCandidate(document_id="doc-a", source="rrf", rank=1, score=0.1, content="A"),
        RetrievalCandidate(document_id="doc-b", source="rrf", rank=2, score=0.2, content="B"),
    ]

    class FakeResponse:
        status_code = 200

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return {
                "results": [{"index": 1, "relevance_score": 0.91}],
                "meta": [
                    {"tokens": {"input_tokens": 10}},
                    {"tokens": {"input_tokens": 4.7}},
                    {"tokens": {"input_tokens": "bad"}},
                ],
            }

    def fake_post(
        url: str, *, json: dict[str, object], timeout: float, headers: dict[str, str] | None = None
    ) -> FakeResponse:
        assert url == "https://api.siliconflow.cn/v1/rerank"
        assert json == {
            "model": "BAAI/bge-reranker-v2-m3",
            "query": "query",
            "documents": ["A", "B"],
            "top_n": 1,
            "return_documents": True,
        }
        assert timeout == 3.0
        assert headers == {
            "Authorization": "Bearer token-123",
            "Content-Type": "application/json",
        }
        return FakeResponse()

    monkeypatch.setattr("app.services.rerank.httpx.post", fake_post)

    out = reranker.rerank("query", candidates, top_n=1)

    assert len(out) == 1
    assert out[0].document_id == "doc-b"
    assert out[0].score == 0.91
    assert out[0].meta["rerank_provider"] == "siliconflow"
    assert out[0].meta["rerank_model"] == "BAAI/bge-reranker-v2-m3"
    assert out[0].meta["rerank_input_tokens"] == 14


def test_remote_rerankers_return_empty_for_empty_candidates_or_non_positive_top_n() -> None:
    vllm = VLLMReranker(
        VLLMRerankerConfig(
            base_url="http://localhost:8000",
            model="Qwen/Qwen3-Reranker-8B",
            timeout=3.0,
            endpoint="/v1/rerank",
            return_documents=True,
        )
    )
    siliconflow = SiliconFlowReranker(
        SiliconFlowRerankerConfig(
            base_url="https://api.siliconflow.cn",
            api_key="token-123",
            model="BAAI/bge-reranker-v2-m3",
            timeout=3.0,
            return_documents=True,
        )
    )

    assert vllm.rerank("query", [], top_n=1) == []
    assert vllm.rerank("query", [RetrievalCandidate(document_id="a", source="rrf", rank=1, score=0.1)], top_n=0) == []
    assert siliconflow.rerank("query", [], top_n=1) == []
    assert (
        siliconflow.rerank(
            "query",
            [RetrievalCandidate(document_id="a", source="rrf", rank=1, score=0.1)],
            top_n=-1,
        )
        == []
    )


def test_create_reranker_raises_for_unsupported_provider() -> None:
    settings = Settings(rerank_provider="heuristic")

    with pytest.raises(ValueError, match="Unsupported rerank provider: invalid"):
        create_reranker(settings, provider="invalid")


def test_create_reranker_overrides_vllm_model_and_timeout() -> None:
    settings = Settings(
        rerank_provider="vllm",
        rerank_vllm_base_url="http://vllm.local",
        rerank_vllm_model="default-model",
        rerank_vllm_timeout=5.0,
        rerank_vllm_endpoint="/v1/rerank",
        rerank_return_documents=True,
    )

    reranker = create_reranker(settings, provider="vllm", model_override="override-model", timeout_ms_override=3000)

    assert isinstance(reranker, VLLMReranker)
    assert reranker.config.model == "override-model"
    assert reranker.config.timeout == 3.0


def test_create_reranker_overrides_siliconflow_model_and_timeout() -> None:
    settings = Settings(
        rerank_provider="siliconflow",
        rerank_siliconflow_base_url="https://siliconflow.example",
        rerank_siliconflow_api_key="test-key",
        rerank_siliconflow_model="default-model",
        rerank_siliconflow_timeout=5.0,
        rerank_return_documents=True,
    )

    reranker = create_reranker(
        settings, provider="siliconflow", model_override="override-model", timeout_ms_override=8000
    )

    assert isinstance(reranker, SiliconFlowReranker)
    assert reranker.config.model == "override-model"
    assert reranker.config.timeout == 8.0
