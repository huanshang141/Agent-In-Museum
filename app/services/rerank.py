from __future__ import annotations

from typing import Protocol

from app.services.retrieval_types import RetrievalCandidate


class Reranker(Protocol):
    def rerank(self, query: str, candidates: list[RetrievalCandidate], top_n: int) -> list[RetrievalCandidate]: ...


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
