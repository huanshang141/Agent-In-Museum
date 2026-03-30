from pymilvus import Collection, CollectionSchema, DataType, FieldSchema, MilvusClient

from app.config import get_settings

settings = get_settings()

COLLECTION_NAME = "museai_documents"
VECTOR_DIMENSION = 1536


def get_milvus_client() -> MilvusClient:
    return MilvusClient(uri=f"http://{settings.milvus_host}:{settings.milvus_port}")


def create_collection_if_not_exists() -> None:
    client = get_milvus_client()
    if client.has_collection(COLLECTION_NAME):
        return

    fields = [
        FieldSchema(name="id", dtype=DataType.VARCHAR, is_primary=True, max_length=255),
        FieldSchema(name="document_id", dtype=DataType.VARCHAR, max_length=255),
        FieldSchema(name="exhibit_id", dtype=DataType.VARCHAR, max_length=255),
        FieldSchema(name="content", dtype=DataType.VARCHAR, max_length=65535),
        FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=VECTOR_DIMENSION),
    ]
    schema = CollectionSchema(fields=fields, description="Museum documents vector store")
    client.create_collection(collection_name=COLLECTION_NAME, schema=schema)

    collection = Collection(COLLECTION_NAME)
    index_params = {"metric_type": "COSINE", "index_type": "AUTOINDEX", "params": {}}
    collection.create_index(field_name="embedding", index_params=index_params)


async def insert_vectors(
    ids: list[str],
    document_ids: list[str],
    exhibit_ids: list[str],
    contents: list[str],
    embeddings: list[list[float]],
) -> None:
    client = get_milvus_client()
    data = [
        {"id": i, "document_id": did, "exhibit_id": eid, "content": c, "embedding": e}
        for i, did, eid, c, e in zip(ids, document_ids, exhibit_ids, contents, embeddings)
    ]
    client.insert(collection_name=COLLECTION_NAME, data=data)


async def search_vectors(query_embedding: list[float], top_k: int = 5, exhibit_id: str | None = None) -> list[dict]:
    client = get_milvus_client()
    filter_expr = f'exhibit_id == "{exhibit_id}"' if exhibit_id else None
    results = client.search(
        collection_name=COLLECTION_NAME,
        data=[query_embedding],
        limit=top_k,
        filter=filter_expr,
        output_fields=["document_id", "exhibit_id", "content"],
    )
    return results[0] if results else []
