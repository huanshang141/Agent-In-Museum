from app.services.fusion import rrf_fuse
from app.services.retrieval_types import RetrievalCandidate


def test_rrf_fuse_accumulates_scores_across_sources() -> None:
    dense = [
        RetrievalCandidate(document_id="a", source="dense", rank=1, score=0.9),
        RetrievalCandidate(document_id="b", source="dense", rank=2, score=0.8),
    ]
    sparse = [
        RetrievalCandidate(document_id="b", source="sparse", rank=1, score=1.2),
        RetrievalCandidate(document_id="a", source="sparse", rank=2, score=0.7),
    ]

    fused = rrf_fuse(dense, sparse, k=60)

    assert len(fused) == 2
    assert fused[0].rrf_score >= fused[1].rrf_score
    assert {item.document_id for item in fused} == {"a", "b"}


def test_rrf_fuse_returns_empty_when_no_candidates() -> None:
    assert rrf_fuse([], [], k=60) == []
