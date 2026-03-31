from __future__ import annotations

from app.services.retrieval_types import RetrievalCandidate


def rrf_fuse(*ranked_lists: list[RetrievalCandidate], k: int = 60) -> list[RetrievalCandidate]:
    if not ranked_lists:
        return []

    merged: dict[str, RetrievalCandidate] = {}
    for ranked in ranked_lists:
        for index, item in enumerate(ranked, start=1):
            contribution = 1.0 / (k + index)
            existing = merged.get(item.document_id)
            if existing is None:
                existing = RetrievalCandidate(
                    document_id=item.document_id,
                    source="rrf",
                    rank=item.rank,
                    score=item.score,
                    content=item.content,
                    parent_id=item.parent_id,
                    level=item.level,
                    rrf_score=0.0,
                    meta={
                        "sources": item.source,
                    },
                )
                merged[item.document_id] = existing
            else:
                sources = str(existing.meta.get("sources", ""))
                if item.source not in sources:
                    existing.meta["sources"] = f"{sources},{item.source}" if sources else item.source

            existing.rrf_score += contribution

    return sorted(merged.values(), key=lambda candidate: candidate.rrf_score, reverse=True)
