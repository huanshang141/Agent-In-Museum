import uuid

from langchain_openai import ChatOpenAI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.document import Document
from app.services.embedding import embed_query, embed_texts
from app.services.milvus import insert_vectors, search_vectors

settings = get_settings()

_llm: ChatOpenAI | None = None


def get_llm() -> ChatOpenAI:
    global _llm
    if _llm is None:
        _llm = ChatOpenAI(api_key=settings.openai_api_key, model=settings.openai_chat_model)
    return _llm


async def index_document(
    db: AsyncSession,
    content: str,
    level: int,
    exhibit_id: uuid.UUID | None = None,
    parent_id: uuid.UUID | None = None,
) -> Document:
    document = Document(
        exhibit_id=exhibit_id,
        level=level,
        parent_id=parent_id,
        content=content,
    )
    db.add(document)
    await db.flush()

    embedding = await embed_texts([content])
    vector_id = str(uuid.uuid4())
    await insert_vectors(
        ids=[vector_id],
        document_ids=[str(document.id)],
        exhibit_ids=[str(exhibit_id) if exhibit_id else ""],
        contents=[content],
        embeddings=embedding,
    )

    document.vector_id = vector_id
    await db.flush()
    return document


def _match_document_id(match: dict) -> str | None:
    document_id = match.get("document_id")
    if document_id:
        return str(document_id)

    entity = match.get("entity")
    if isinstance(entity, dict):
        entity_document_id = entity.get("document_id")
        if entity_document_id:
            return str(entity_document_id)

    return None


def _match_score(match: dict) -> float | None:
    distance = match.get("distance")
    if isinstance(distance, int | float):
        return float(distance)

    score = match.get("score")
    if isinstance(score, int | float):
        return float(score)

    return None


async def retrieve_context(
    db: AsyncSession,
    query: str,
    top_k: int = 5,
    exhibit_id: uuid.UUID | None = None,
    include_parent: bool = True,
) -> list[dict]:
    query_embedding = await embed_query(query)
    matches = await search_vectors(
        query_embedding=query_embedding,
        top_k=top_k,
        exhibit_id=str(exhibit_id) if exhibit_id else None,
    )

    ordered_document_ids: list[uuid.UUID] = []
    for match in matches:
        document_id = _match_document_id(match)
        if document_id is None:
            continue
        try:
            ordered_document_ids.append(uuid.UUID(document_id))
        except ValueError:
            continue

    if not ordered_document_ids:
        return []

    result = await db.execute(select(Document).where(Document.id.in_(ordered_document_ids)))
    documents = result.scalars().all()
    document_map = {document.id: document for document in documents}

    parent_map: dict[uuid.UUID, Document] = {}
    if include_parent:
        parent_ids = {document.parent_id for document in documents if document.parent_id is not None}
        if parent_ids:
            parent_result = await db.execute(select(Document).where(Document.id.in_(parent_ids)))
            parent_documents = parent_result.scalars().all()
            parent_map = {parent.id: parent for parent in parent_documents}

    contexts: list[dict] = []
    for match in matches:
        raw_document_id = _match_document_id(match)
        if raw_document_id is None:
            continue
        try:
            document_uuid = uuid.UUID(raw_document_id)
        except ValueError:
            continue

        document = document_map.get(document_uuid)
        if document is None:
            continue

        parent_content = None
        if include_parent and document.parent_id is not None:
            parent_document = parent_map.get(document.parent_id)
            if parent_document is not None:
                parent_content = parent_document.content

        contexts.append(
            {
                "document_id": str(document.id),
                "exhibit_id": str(document.exhibit_id) if document.exhibit_id else None,
                "content": document.content,
                "parent_content": parent_content,
                "score": _match_score(match),
            }
        )

    return contexts


async def generate_answer(question: str, contexts: list[dict]) -> str:
    context_sections: list[str] = []
    for idx, context in enumerate(contexts, start=1):
        content = context.get("content", "")
        parent_content = context.get("parent_content")
        section_lines = [f"片段{idx}: {content}"]
        if parent_content:
            section_lines.append(f"上级文档: {parent_content}")
        context_sections.append("\n".join(section_lines))

    context_text = "\n\n".join(context_sections) if context_sections else "无可用检索上下文。"
    prompt = (
        "你是博物馆讲解助手。请基于给定上下文回答用户问题。"
        "如果上下文不足，请明确说明并给出你能确定的信息。\n\n"
        f"上下文:\n{context_text}\n\n"
        f"用户问题: {question}\n\n"
        "请使用简洁、准确的中文回答。"
    )

    llm = get_llm()
    response = await llm.ainvoke(prompt)
    content = response.content
    if isinstance(content, str):
        return content
    return str(content)
