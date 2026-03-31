import uuid

from langchain_openai import ChatOpenAI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.document import Document
from app.services.embedding import embed_query
from app.services.milvus import insert_vectors, search_vectors

settings = get_settings()

_llm = None


def get_llm() -> ChatOpenAI:
    global _llm
    if _llm is None:
        _llm = ChatOpenAI(api_key=settings.openai_api_key, model=settings.openai_chat_model)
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

    doc.vector_id = vector_id
    await db.commit()
    await db.refresh(doc)

    return doc


async def retrieve_context(
    db: AsyncSession,
    query: str,
    exhibit_id: uuid.UUID | None = None,
    top_k: int = 5,
) -> list[str]:
    query_embedding = await embed_query(query)
    results = await search_vectors(query_embedding, top_k=top_k, exhibit_id=str(exhibit_id) if exhibit_id else None)

    if not results:
        return []

    document_ids = [r["entity"]["document_id"] for r in results]
    result = await db.execute(select(Document).where(Document.id.in_(document_ids)))
    documents = result.scalars().all()
    doc_map = {str(d.id): d for d in documents}

    contexts = []
    for r in results:
        doc_id = r["entity"]["document_id"]
        if doc_id in doc_map:
            doc = doc_map[doc_id]
            contexts.append(doc.content)
            if doc.parent_id:
                parent_result = await db.execute(select(Document).where(Document.id == doc.parent_id))
                parent = parent_result.scalar_one_or_none()
                if parent and parent.content not in contexts:
                    contexts.append(parent.content)

    return contexts


async def generate_answer(query: str, contexts: list[str]) -> str:
    llm = get_llm()
    context_text = "\n\n".join(contexts)
    prompt = f"""你是一位专业的博物馆讲解员。请基于以下参考资料回答观众的问题。
如果参考资料中没有相关信息，请诚实告知。

参考资料：
{context_text}

观众问题：{query}

请用专业、友好、易懂的方式回答："""

    response = await llm.ainvoke(prompt)
    return response.content
