from app.config import get_settings
from app.providers.factory import build_embedding_client

_embeddings = None


def get_embeddings():
    global _embeddings
    if _embeddings is None:
        _embeddings = build_embedding_client(get_settings())
    return _embeddings


async def embed_texts(texts: list[str]) -> list[list[float]]:
    embeddings = get_embeddings()
    return await embeddings.aembed_documents(texts)


async def embed_query(query: str) -> list[float]:
    embeddings = get_embeddings()
    return await embeddings.aembed_query(query)
