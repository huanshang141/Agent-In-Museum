from __future__ import annotations

import uuid
from dataclasses import dataclass


@dataclass(slots=True)
class ChunkConfig:
    l1_window: int = 1200
    l1_overlap: int = 240
    l2_window: int = 420
    l2_overlap: int = 100
    l3_window: int = 160
    l3_overlap: int = 40


@dataclass(slots=True)
class ChunkUnit:
    chunk_id: str
    text: str
    start: int
    end: int
    parent_chunk_id: str | None = None


@dataclass(slots=True)
class HierarchicalChunks:
    l1: list[ChunkUnit]
    l2: list[ChunkUnit]
    l3: list[ChunkUnit]


def _slide_chunks(text: str, window: int, overlap: int) -> list[tuple[int, int, str]]:
    if not text.strip():
        return []

    step = max(window - overlap, 1)
    text_length = len(text)
    start = 0
    chunks: list[tuple[int, int, str]] = []

    while start < text_length:
        end = min(start + window, text_length)
        chunk_text = text[start:end].strip()
        if chunk_text:
            chunks.append((start, end, chunk_text))

        if end == text_length:
            break
        start += step

    return chunks


def build_hierarchical_chunks(text: str, config: ChunkConfig) -> HierarchicalChunks:
    l1_chunks: list[ChunkUnit] = []
    l2_chunks: list[ChunkUnit] = []
    l3_chunks: list[ChunkUnit] = []

    for l1_start, l1_end, l1_text in _slide_chunks(text, config.l1_window, config.l1_overlap):
        l1_id = str(uuid.uuid4())
        l1_chunks.append(
            ChunkUnit(
                chunk_id=l1_id,
                text=l1_text,
                start=l1_start,
                end=l1_end,
            )
        )

        for l2_start, l2_end, l2_text in _slide_chunks(l1_text, config.l2_window, config.l2_overlap):
            l2_id = str(uuid.uuid4())
            absolute_l2_start = l1_start + l2_start
            absolute_l2_end = l1_start + l2_end
            l2_chunks.append(
                ChunkUnit(
                    chunk_id=l2_id,
                    text=l2_text,
                    start=absolute_l2_start,
                    end=absolute_l2_end,
                    parent_chunk_id=l1_id,
                )
            )

            for l3_start, l3_end, l3_text in _slide_chunks(l2_text, config.l3_window, config.l3_overlap):
                absolute_l3_start = absolute_l2_start + l3_start
                absolute_l3_end = absolute_l2_start + l3_end
                l3_chunks.append(
                    ChunkUnit(
                        chunk_id=str(uuid.uuid4()),
                        text=l3_text,
                        start=absolute_l3_start,
                        end=absolute_l3_end,
                        parent_chunk_id=l2_id,
                    )
                )

    return HierarchicalChunks(l1=l1_chunks, l2=l2_chunks, l3=l3_chunks)
