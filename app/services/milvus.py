import asyncio

from pymilvus import CollectionSchema, DataType, FieldSchema, MilvusClient

from app.config import get_settings

settings = get_settings()

COLLECTION_NAME = "museai_documents"


def get_vector_dimension() -> int:
    """动态获取向量维度配置"""
    return settings.embedding_vector_dimension


def get_milvus_client() -> MilvusClient:
    return MilvusClient(uri=f"http://{settings.milvus_host}:{settings.milvus_port}")


def create_collection_if_not_exists() -> None:
    client = get_milvus_client()
    if client.has_collection(COLLECTION_NAME):
        # 确保集合已加载到内存（解决"collection not loaded"错误）
        if not client.get_load_state(COLLECTION_NAME) == "Loaded":
            client.load_collection(COLLECTION_NAME)
        return

    fields = [
        FieldSchema(name="id", dtype=DataType.VARCHAR, is_primary=True, max_length=255),
        FieldSchema(name="document_id", dtype=DataType.VARCHAR, max_length=255),
        FieldSchema(name="exhibit_id", dtype=DataType.VARCHAR, max_length=255),
        FieldSchema(name="content", dtype=DataType.VARCHAR, max_length=65535),
        FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=get_vector_dimension()),
    ]
    schema = CollectionSchema(fields=fields, description="Museum documents vector store")
    client.create_collection(collection_name=COLLECTION_NAME, schema=schema)

    index_params = client.prepare_index_params()
    index_params.add_index(field_name="embedding", metric_type="COSINE", index_type="AUTOINDEX", params={})
    client.create_index(collection_name=COLLECTION_NAME, index_params=index_params)


def _validate_insert_input_lengths(
    ids: list[str],
    document_ids: list[str],
    exhibit_ids: list[str],
    contents: list[str],
    embeddings: list[list[float]],
) -> None:
    lengths = {
        "ids": len(ids),
        "document_ids": len(document_ids),
        "exhibit_ids": len(exhibit_ids),
        "contents": len(contents),
        "embeddings": len(embeddings),
    }
    if len(set(lengths.values())) != 1:
        raise ValueError(
            "insert_vectors received mismatched list lengths: "
            + ", ".join(f"{name}={value}" for name, value in lengths.items())
        )


def _insert_vectors_sync(
    ids: list[str],
    document_ids: list[str],
    exhibit_ids: list[str],
    contents: list[str],
    embeddings: list[list[float]],
) -> None:
    client = get_milvus_client()
    data = [
        {"id": i, "document_id": did, "exhibit_id": eid, "content": c, "embedding": e}
        for i, did, eid, c, e in zip(ids, document_ids, exhibit_ids, contents, embeddings, strict=True)
    ]
    client.insert(collection_name=COLLECTION_NAME, data=data)


def _search_vectors_sync(query_embedding: list[float], top_k: int = 5, exhibit_id: str | None = None) -> list[dict]:
    client = get_milvus_client()
    # 确保集合已加载到内存
    client.load_collection(COLLECTION_NAME)
    filter_expr = f'exhibit_id == "{exhibit_id}"' if exhibit_id else None
    results = client.search(
        collection_name=COLLECTION_NAME,
        data=[query_embedding],
        limit=top_k,
        filter=filter_expr,
        output_fields=["document_id", "exhibit_id", "content"],
    )
    return results[0] if results else []


async def insert_vectors(
    ids: list[str],
    document_ids: list[str],
    exhibit_ids: list[str],
    contents: list[str],
    embeddings: list[list[float]],
) -> None:
    _validate_insert_input_lengths(ids, document_ids, exhibit_ids, contents, embeddings)
    await asyncio.to_thread(_insert_vectors_sync, ids, document_ids, exhibit_ids, contents, embeddings)


async def search_vectors(query_embedding: list[float], top_k: int = 5, exhibit_id: str | None = None) -> list[dict]:
    return await asyncio.to_thread(_search_vectors_sync, query_embedding, top_k, exhibit_id)
