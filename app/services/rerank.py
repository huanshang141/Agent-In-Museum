from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Literal, Protocol

import httpx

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

        # 使用jieba分词处理中文
        from app.services.bm25_tokenizer import tokenize

        tokens = tokenize(query)
        if not tokens:
            tokens = [query]

        def candidate_score(candidate: RetrievalCandidate) -> float:
            if not candidate.content:
                return candidate.rrf_score

            content_tokens = set(tokenize(candidate.content))
            token_overlap = sum(1 for token in tokens if token in content_tokens)

            length_penalty = len(candidate.content) / 5000.0
            exact_phrase_bonus = 1.0 if query in candidate.content else 0.0
            base_rrf = candidate.rrf_score * 0.25
            return base_rrf + token_overlap * 0.6 + exact_phrase_bonus - length_penalty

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
        if not candidates or top_n <= 0:
            return []

        clipped_top_n = min(top_n, len(candidates))

        payload = _build_payload(
            model=self.config.model,
            query=query,
            candidates=candidates,
            top_n=clipped_top_n,
            return_documents=self.config.return_documents,
        )

        started_at = perf_counter()
        primary_url = _join_url(self.config.base_url, self.config.endpoint)
        request_url = primary_url
        response = _post_request(
            provider="vllm",
            model=self.config.model,
            url=request_url,
            payload=payload,
            timeout=self.config.timeout,
        )
        if response.status_code == 404:
            request_url = _join_url(self.config.base_url, "/rerank")
            response = _post_request(
                provider="vllm",
                model=self.config.model,
                url=request_url,
                payload=payload,
                timeout=self.config.timeout,
            )

        data = _parse_response_json(
            provider="vllm",
            model=self.config.model,
            url=request_url,
            response=response,
        )
        latency_ms = int((perf_counter() - started_at) * 1000)
        tokens = _extract_vllm_input_tokens(data)
        return _map_rerank_results(
            provider="vllm",
            model=self.config.model,
            candidates=candidates,
            response_data=data,
            latency_ms=latency_ms,
            input_tokens=tokens,
        )


class SiliconFlowReranker:
    def __init__(self, config: SiliconFlowRerankerConfig) -> None:
        self.config = config

    def rerank(self, query: str, candidates: list[RetrievalCandidate], top_n: int) -> list[RetrievalCandidate]:
        if not candidates or top_n <= 0:
            return []

        clipped_top_n = min(top_n, len(candidates))

        payload = _build_payload(
            model=self.config.model,
            query=query,
            candidates=candidates,
            top_n=clipped_top_n,
            return_documents=self.config.return_documents,
        )
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }

        started_at = perf_counter()
        url = _join_url(self.config.base_url, "/v1/rerank")
        response = _post_request(
            provider="siliconflow",
            model=self.config.model,
            url=url,
            payload=payload,
            timeout=self.config.timeout,
            headers=headers,
        )
        data = _parse_response_json(
            provider="siliconflow",
            model=self.config.model,
            url=url,
            response=response,
        )
        latency_ms = int((perf_counter() - started_at) * 1000)
        tokens = _extract_siliconflow_input_tokens(data)
        return _map_rerank_results(
            provider="siliconflow",
            model=self.config.model,
            candidates=candidates,
            response_data=data,
            latency_ms=latency_ms,
            input_tokens=tokens,
        )


def _build_payload(
    *,
    model: str,
    query: str,
    candidates: list[RetrievalCandidate],
    top_n: int,
    return_documents: bool,
) -> dict[str, object]:
    return {
        "model": model,
        "query": query,
        "documents": [candidate.content for candidate in candidates],
        "top_n": top_n,
        "return_documents": return_documents,
    }


def _join_url(base_url: str, path: str) -> str:
    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"


def _build_remote_error_message(*, provider: str, model: str, url: str, reason: str) -> str:
    return f"Rerank request failed: provider={provider} model={model} url={url} reason={reason}"


def _post_request(
    *,
    provider: str,
    model: str,
    url: str,
    payload: dict[str, object],
    timeout: float,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    try:
        return httpx.post(url, json=payload, timeout=timeout, headers=headers)
    except httpx.HTTPError as exc:
        message = _build_remote_error_message(
            provider=provider,
            model=model,
            url=url,
            reason=f"request_error={exc.__class__.__name__}",
        )
        raise RuntimeError(message) from exc


def _parse_response_json(*, provider: str, model: str, url: str, response: httpx.Response) -> dict[str, object]:
    try:
        response.raise_for_status()
    except httpx.HTTPError as exc:
        message = _build_remote_error_message(
            provider=provider,
            model=model,
            url=url,
            reason=f"status_error={exc.__class__.__name__}",
        )
        raise RuntimeError(message) from exc

    try:
        return _as_dict(response.json())
    except ValueError as exc:
        message = _build_remote_error_message(
            provider=provider,
            model=model,
            url=url,
            reason="json_error=ValueError",
        )
        raise RuntimeError(message) from exc


def _as_dict(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def _extract_vllm_input_tokens(data: dict[str, object]) -> int | None:
    usage = data.get("usage")
    if not isinstance(usage, dict):
        return None

    total_tokens = usage.get("total_tokens")
    if isinstance(total_tokens, int | float):
        return int(total_tokens)
    return None


def _extract_siliconflow_input_tokens(data: dict[str, object]) -> int | None:
    meta = data.get("meta")
    if not isinstance(meta, list):
        return None

    total = 0
    found = False
    for item in meta:
        if not isinstance(item, dict):
            continue
        tokens = item.get("tokens")
        if not isinstance(tokens, dict):
            continue
        input_tokens = tokens.get("input_tokens")
        if isinstance(input_tokens, int | float):
            total += int(input_tokens)
            found = True

    return total if found else None


def _map_rerank_results(
    *,
    provider: str,
    model: str,
    candidates: list[RetrievalCandidate],
    response_data: dict[str, object],
    latency_ms: int,
    input_tokens: int | None,
) -> list[RetrievalCandidate]:
    results = response_data.get("results")
    if not isinstance(results, list):
        return []

    mapped: list[RetrievalCandidate] = []
    for result in results:
        if not isinstance(result, dict):
            continue

        index_value = result.get("index")
        score_value = result.get("relevance_score")
        if not isinstance(index_value, int):
            continue
        if not isinstance(score_value, int | float):
            continue
        if index_value < 0 or index_value >= len(candidates):
            continue

        source = candidates[index_value]
        meta: dict[str, str | int | float] = dict(source.meta)
        meta["rerank_provider"] = provider
        meta["rerank_model"] = model
        meta["rerank_latency_ms"] = latency_ms
        if input_tokens is not None:
            meta["rerank_input_tokens"] = input_tokens

        mapped.append(
            RetrievalCandidate(
                document_id=source.document_id,
                source=source.source,
                rank=len(mapped) + 1,
                score=float(score_value),
                content=source.content,
                parent_id=source.parent_id,
                level=source.level,
                rrf_score=source.rrf_score,
                meta=meta,
            )
        )

    return mapped


def create_reranker(
    settings: Settings,
    provider: RerankProvider | None = None,
    model_override: str | None = None,
    timeout_ms_override: int | None = None,
) -> Reranker:
    selected_provider = provider or settings.rerank_provider

    if selected_provider == "noop":
        return NoopReranker()
    if selected_provider == "heuristic":
        return HeuristicReranker()
    if selected_provider == "vllm":
        model = model_override if model_override is not None else settings.rerank_vllm_model
        timeout = (timeout_ms_override / 1000.0) if timeout_ms_override is not None else settings.rerank_vllm_timeout
        config = VLLMRerankerConfig(
            base_url=settings.rerank_vllm_base_url,
            model=model,
            timeout=timeout,
            endpoint=settings.rerank_vllm_endpoint,
            return_documents=settings.rerank_return_documents,
        )
        return VLLMReranker(config)
    if selected_provider == "siliconflow":
        api_key = settings.rerank_siliconflow_api_key.strip()
        if not api_key:
            raise ValueError("rerank_siliconflow_api_key is required for provider 'siliconflow'")

        model = model_override if model_override is not None else settings.rerank_siliconflow_model
        timeout = (
            (timeout_ms_override / 1000.0) if timeout_ms_override is not None else settings.rerank_siliconflow_timeout
        )
        config = SiliconFlowRerankerConfig(
            base_url=settings.rerank_siliconflow_base_url,
            api_key=api_key,
            model=model,
            timeout=timeout,
            return_documents=settings.rerank_return_documents,
        )
        return SiliconFlowReranker(config)

    raise ValueError(f"Unsupported rerank provider: {selected_provider}")
