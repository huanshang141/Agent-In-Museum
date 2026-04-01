from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

from app.config import Settings
from app.services.retrieval_types import RetrievalCandidate


class Reranker(Protocol):
    def rerank(self, query: str, candidates: list[RetrievalCandidate], top_n: int) -> list[RetrievalCandidate]: ...


type RerankProvider = Literal["noop", "heuristic", "vllm", "siliconflow"]


class NoopReranker:
    def rerank(self, query: str, candidates: list[RetrievalCandidate], top_n: int) -> list[RetrievalCandidate]:
        del query
        return candidates[:top_n]


class HeuristicReranker:
    def rerank(self, query: str, candidates: list[RetrievalCandidate], top_n: int) -> list[RetrievalCandidate]:
        query = query.strip()
        if not query:
            return candidates[:top_n]

        tokens = [token for token in query.split() if token]
        if not tokens:
            tokens = [query]

        def candidate_score(candidate: RetrievalCandidate) -> float:
            overlap = sum(1 for token in tokens if token in candidate.content)
            length_penalty = len(candidate.content) / 5000.0
            level_bonus = 0.1 if candidate.level == 2 else 0.0
            return candidate.rrf_score + overlap * 0.2 + level_bonus - length_penalty

        return sorted(candidates, key=candidate_score, reverse=True)[:top_n]


@dataclass(frozen=True)
class VLLMRerankerConfig:
    base_url: str
    model: str
    timeout: float
    endpoint: str
    return_documents: bool


@dataclass(frozen=True)
class SiliconFlowRerankerConfig:
    base_url: str
    api_key: str
    model: str
    timeout: float
    return_documents: bool


class VLLMReranker:
    def __init__(self, config: VLLMRerankerConfig) -> None:
        self.config = config

    def rerank(self, query: str, candidates: list[RetrievalCandidate], top_n: int) -> list[RetrievalCandidate]:
        del query, candidates, top_n
        raise NotImplementedError("VLLMReranker.rerank is not implemented yet")


class SiliconFlowReranker:
    def __init__(self, config: SiliconFlowRerankerConfig) -> None:
        self.config = config

    def rerank(self, query: str, candidates: list[RetrievalCandidate], top_n: int) -> list[RetrievalCandidate]:
        del query, candidates, top_n
        raise NotImplementedError("SiliconFlowReranker.rerank is not implemented yet")


def create_reranker(settings: Settings, provider: RerankProvider | None = None) -> Reranker:
    selected_provider = provider or settings.rerank_provider

    if selected_provider == "noop":
        return NoopReranker()
    if selected_provider == "heuristic":
        return HeuristicReranker()
    if selected_provider == "vllm":
        config = VLLMRerankerConfig(
            base_url=settings.rerank_vllm_base_url,
            model=settings.rerank_vllm_model,
            timeout=settings.rerank_vllm_timeout,
            endpoint=settings.rerank_vllm_endpoint,
            return_documents=settings.rerank_return_documents,
        )
        return VLLMReranker(config)
    if selected_provider == "siliconflow":
        api_key = settings.rerank_siliconflow_api_key.strip()
        if not api_key:
            raise ValueError("rerank_siliconflow_api_key is required for provider 'siliconflow'")

        config = SiliconFlowRerankerConfig(
            base_url=settings.rerank_siliconflow_base_url,
            api_key=api_key,
            model=settings.rerank_siliconflow_model,
            timeout=settings.rerank_siliconflow_timeout,
            return_documents=settings.rerank_return_documents,
        )
        return SiliconFlowReranker(config)

    raise ValueError(f"Unsupported rerank provider: {selected_provider}")
