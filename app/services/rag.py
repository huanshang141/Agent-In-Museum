import asyncio
import uuid
from typing import Any, Protocol

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.document import Document
from app.providers.factory import build_llm_client
from app.services.chunking import ChunkConfig, HierarchicalChunks, build_hierarchical_chunks
from app.services.milvus import COLLECTION_NAME, get_milvus_client, insert_vectors
from app.services.rerank import RerankProvider
from app.services.retriever import retrieve_candidates, retrieve_candidates_with_trace
from app.services.sparse_retrieval import update_document_bm25_stats

settings = get_settings()

_llm = None


def _delete_vectors_by_id_sync(vector_ids: list[str]) -> None:
    if not vector_ids:
        return
    client = get_milvus_client()
    client.delete(collection_name=COLLECTION_NAME, ids=vector_ids)


def _build_chunk_config() -> ChunkConfig:
    return ChunkConfig(
        l1_window=settings.rag_l1_window,
        l1_overlap=settings.rag_l1_overlap,
        l2_window=settings.rag_l2_window,
        l2_overlap=settings.rag_l2_overlap,
        l3_window=settings.rag_l3_window,
        l3_overlap=settings.rag_l3_overlap,
    )


class LLMResponseLike(Protocol):
    content: Any


class LLMClient(Protocol):
    async def ainvoke(self, prompt: str) -> LLMResponseLike: ...


def get_llm() -> LLMClient:
    global _llm
    if _llm is None:
        _llm = build_llm_client(settings)
    return _llm


async def index_document(
    db: AsyncSession,
    exhibit_id: uuid.UUID,
    content: str,
    level: int = 3,
    parent_id: uuid.UUID | None = None,
) -> Document:
    from app.services.embedding import embed_texts

    chunks: HierarchicalChunks = build_hierarchical_chunks(content, _build_chunk_config())
    inserted_vector_ids: list[str] = []

    if not chunks.l1 or not chunks.l2 or not chunks.l3:
        doc = Document(exhibit_id=exhibit_id, level=level, parent_id=parent_id, content=content)
        db.add(doc)
        await db.commit()
        await db.refresh(doc)

        vector_id: str | None = None
        vector_inserted = False
        try:
            embeddings = await embed_texts([content])
            vector_id = str(uuid.uuid4())

            await insert_vectors(
                ids=[vector_id],
                document_ids=[str(doc.id)],
                exhibit_ids=[str(exhibit_id)],
                contents=[content],
                embeddings=embeddings,
            )
            vector_inserted = True

            doc.vector_id = vector_id
            await db.commit()
            await db.refresh(doc)
        except Exception:
            await db.rollback()

            if vector_inserted and vector_id is not None:
                try:
                    await asyncio.to_thread(_delete_vectors_by_id_sync, [vector_id])
                except Exception:
                    pass

            await db.execute(delete(Document).where(Document.id == doc.id))
            await db.commit()
            raise

        return doc

    try:
        l1_doc_map: dict[str, Document] = {}
        for chunk in chunks.l1:
            doc = Document(exhibit_id=exhibit_id, level=1, parent_id=None, content=chunk.text)
            db.add(doc)
            l1_doc_map[chunk.chunk_id] = doc

        await db.flush()

        l2_doc_map: dict[str, Document] = {}
        for chunk in chunks.l2:
            parent = l1_doc_map.get(chunk.parent_chunk_id or "")
            doc = Document(exhibit_id=exhibit_id, level=2, parent_id=parent.id if parent else None, content=chunk.text)
            db.add(doc)
            l2_doc_map[chunk.chunk_id] = doc

        await db.flush()

        # 更新L2层文档的BM25统计信息
        for _chunk_id, doc in l2_doc_map.items():
            await update_document_bm25_stats(db, str(doc.id), doc.content)

        l3_texts: list[str] = []
        l3_document_ids: list[str] = []
        for chunk in chunks.l3:
            parent = l2_doc_map.get(chunk.parent_chunk_id or "")
            if parent is None:
                continue
            l3_texts.append(chunk.text)
            l3_document_ids.append(str(parent.id))

        if not l3_texts:
            await db.commit()
            first_l2 = next(iter(l2_doc_map.values()))
            await db.refresh(first_l2)
            return first_l2

        embeddings = await embed_texts(l3_texts)
        l3_vector_ids = [str(uuid.uuid4()) for _ in l3_texts]
        inserted_vector_ids.extend(l3_vector_ids)

        await insert_vectors(
            ids=l3_vector_ids,
            document_ids=l3_document_ids,
            exhibit_ids=[str(exhibit_id)] * len(l3_texts),
            contents=l3_texts,
            embeddings=embeddings,
        )

        await db.commit()

        first_l2 = next(iter(l2_doc_map.values()))
        await db.refresh(first_l2)
        return first_l2
    except Exception:
        await db.rollback()

        if inserted_vector_ids:
            try:
                await asyncio.to_thread(_delete_vectors_by_id_sync, inserted_vector_ids)
            except Exception:
                pass
        raise


async def retrieve_context(
    db: AsyncSession,
    query: str,
    exhibit_id: uuid.UUID | None = None,
    top_k: int = 5,
    rerank_provider: RerankProvider | None = None,
    rerank_model: str | None = None,
    rerank_top_n: int | None = None,
    rerank_timeout_ms: int | None = None,
) -> list[str]:
    del top_k
    try:
        candidates = await asyncio.wait_for(
            retrieve_candidates(
                db=db,
                query=query,
                exhibit_id=exhibit_id,
                rerank_provider=rerank_provider,
                rerank_model=rerank_model,
                rerank_top_n=rerank_top_n,
                rerank_timeout_ms=rerank_timeout_ms,
            ),
            timeout=12,
        )
    except (TimeoutError, Exception):
        return []

    if not candidates:
        return []

    ordered_document_ids: list[str] = []
    for candidate in candidates:
        raw_document_id = candidate.document_id
        try:
            ordered_document_ids.append(str(uuid.UUID(str(raw_document_id))))
        except (TypeError, ValueError, AttributeError):
            continue

    if not ordered_document_ids:
        return []

    unique_document_ids = {uuid.UUID(doc_id) for doc_id in ordered_document_ids}
    result = await db.execute(select(Document).where(Document.id.in_(unique_document_ids)))
    documents = result.scalars().all()
    doc_map = {str(d.id): d for d in documents}

    parent_ids = {doc.parent_id for doc in documents if doc.parent_id is not None}
    parent_map: dict[str, Document] = {}
    if parent_ids:
        parent_result = await db.execute(select(Document).where(Document.id.in_(parent_ids)))
        parents = parent_result.scalars().all()
        parent_map = {str(parent.id): parent for parent in parents}

    contexts = []
    for doc_id in ordered_document_ids:
        if doc_id in doc_map:
            doc = doc_map[doc_id]
            contexts.append(doc.content)
            if doc.parent_id:
                parent = parent_map.get(str(doc.parent_id))
                if parent and parent.content not in contexts:
                    contexts.append(parent.content)

    return contexts


async def retrieve_context_with_trace(
    db: AsyncSession,
    query: str,
    exhibit_id: uuid.UUID | None = None,
    top_k: int = 5,
    rerank_provider: RerankProvider | None = None,
    rerank_model: str | None = None,
    rerank_top_n: int | None = None,
    rerank_timeout_ms: int | None = None,
) -> tuple[list[str], dict[str, list[dict[str, Any]]]]:
    del top_k
    empty_trace = {
        "dense": [],
        "sparse": [],
        "rrf": [],
        "rerank": [],
        "final_context": [],
    }

    try:
        candidates, trace = await asyncio.wait_for(
            retrieve_candidates_with_trace(
                db=db,
                query=query,
                exhibit_id=exhibit_id,
                rerank_provider=rerank_provider,
                rerank_model=rerank_model,
                rerank_top_n=rerank_top_n,
                rerank_timeout_ms=rerank_timeout_ms,
            ),
            timeout=12,
        )
    except (TimeoutError, Exception):
        return [], empty_trace

    if not candidates:
        return [], trace

    ordered_document_ids: list[str] = []
    for candidate in candidates:
        raw_document_id = candidate.document_id
        try:
            ordered_document_ids.append(str(uuid.UUID(str(raw_document_id))))
        except (TypeError, ValueError, AttributeError):
            continue

    if not ordered_document_ids:
        return [], trace

    unique_document_ids = {uuid.UUID(doc_id) for doc_id in ordered_document_ids}
    result = await db.execute(select(Document).where(Document.id.in_(unique_document_ids)))
    documents = result.scalars().all()
    doc_map = {str(d.id): d for d in documents}

    parent_ids = {doc.parent_id for doc in documents if doc.parent_id is not None}
    parent_map: dict[str, Document] = {}
    if parent_ids:
        parent_result = await db.execute(select(Document).where(Document.id.in_(parent_ids)))
        parents = parent_result.scalars().all()
        parent_map = {str(parent.id): parent for parent in parents}

    contexts = []
    final_context = []
    for index, doc_id in enumerate(ordered_document_ids, start=1):
        if doc_id not in doc_map:
            continue
        doc = doc_map[doc_id]
        contexts.append(doc.content)
        final_context.append(
            {
                "document_id": doc_id,
                "rank": index,
                "score": 1.0,
                "source": "context",
                "content": doc.content,
            }
        )
        if doc.parent_id:
            parent = parent_map.get(str(doc.parent_id))
            if parent and parent.content not in contexts:
                contexts.append(parent.content)
                final_context.append(
                    {
                        "document_id": str(parent.id),
                        "rank": len(final_context) + 1,
                        "score": 1.0,
                        "source": "context_parent",
                        "content": parent.content,
                    }
                )

    trace["final_context"] = final_context
    return contexts, trace


async def generate_answer(query: str, contexts: list[str]) -> str:
    context_text = "\n\n".join(contexts)
    prompt = f"""你是一位专业的博物馆讲解员。请基于以下参考资料回答观众的问题。
如果参考资料中没有相关信息，请诚实告知。

参考资料：
{context_text}

观众问题：{query}

请用专业、友好、易懂的方式回答："""

    def _fallback_answer() -> str:
        if context_text.strip():
            return f"当前讲解系统暂时不可用。基于参考资料，已知信息如下：\n{context_text}"
        return "当前讲解系统暂时不可用，且暂无可用参考资料。请稍后重试。"

    try:
        llm = get_llm()
        response = await asyncio.wait_for(llm.ainvoke(prompt), timeout=20)
    except (TimeoutError, Exception):
        return _fallback_answer()

    if isinstance(response.content, str):
        content = response.content
    elif response.content is None:
        content = ""
    else:
        content = str(response.content)

    return content if content.strip() else _fallback_answer()
