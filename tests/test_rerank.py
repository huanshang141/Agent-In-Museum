from app.services.rerank import HeuristicReranker, NoopReranker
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
