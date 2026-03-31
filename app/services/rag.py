import asyncio
import uuid
from typing import Any, Protocol

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.document import Document
from app.providers.factory import build_llm_client
from app.services.embedding import embed_query
from app.services.milvus import COLLECTION_NAME, get_milvus_client, insert_vectors, search_vectors

settings = get_settings()

_llm = None


def _delete_vector_by_id_sync(vector_id: str) -> None:
    client = get_milvus_client()
    client.delete(collection_name=COLLECTION_NAME, ids=[vector_id])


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
    doc = Document(exhibit_id=exhibit_id, level=level, parent_id=parent_id, content=content)
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    doc_id = doc.id

    vector_id: str | None = None
    vector_inserted = False
    try:
        from app.services.embedding import embed_texts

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
                await asyncio.to_thread(_delete_vector_by_id_sync, vector_id)
            except Exception:
                pass

        await db.execute(delete(Document).where(Document.id == doc_id))
        await db.commit()
        raise

    return doc


async def retrieve_context(
    db: AsyncSession,
    query: str,
    exhibit_id: uuid.UUID | None = None,
    top_k: int = 5,
) -> list[str]:
    try:
        query_embedding = await asyncio.wait_for(embed_query(query), timeout=10)
        results = await asyncio.wait_for(
            search_vectors(query_embedding, top_k=top_k, exhibit_id=str(exhibit_id) if exhibit_id else None),
            timeout=10,
        )
    except (TimeoutError, Exception):
        return []

    if not results:
        return []

    ordered_document_ids: list[str] = []
    for r in results:
        entity = r.get("entity") if isinstance(r, dict) else None
        raw_document_id = entity.get("document_id") if isinstance(entity, dict) else None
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
