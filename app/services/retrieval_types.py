from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class RetrievalCandidate:
    document_id: str
    source: str
    rank: int
    score: float
    content: str = ""
    parent_id: str | None = None
    level: int = 2
    rrf_score: float = 0.0
    meta: dict[str, str | int | float] = field(default_factory=dict)
