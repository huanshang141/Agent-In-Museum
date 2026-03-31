from app.services.chunking import ChunkConfig, HierarchicalChunks, build_hierarchical_chunks


def test_build_hierarchical_chunks_returns_three_levels_and_parent_links() -> None:
    text = "四羊方尊" * 600
    config = ChunkConfig(
        l1_window=1200,
        l1_overlap=240,
        l2_window=420,
        l2_overlap=100,
        l3_window=160,
        l3_overlap=40,
    )

    chunks: HierarchicalChunks = build_hierarchical_chunks(text, config)

    assert chunks.l1
    assert chunks.l2
    assert chunks.l3

    l1_ids = {chunk.chunk_id for chunk in chunks.l1}
    l2_ids = {chunk.chunk_id for chunk in chunks.l2}

    assert all(chunk.parent_chunk_id in l1_ids for chunk in chunks.l2)
    assert all(chunk.parent_chunk_id in l2_ids for chunk in chunks.l3)


def test_build_hierarchical_chunks_empty_text_returns_empty_levels() -> None:
    chunks = build_hierarchical_chunks("  ", ChunkConfig())

    assert chunks.l1 == []
    assert chunks.l2 == []
    assert chunks.l3 == []
