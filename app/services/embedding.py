from typing import Protocol

from app.config import get_settings
from app.providers.factory import build_embedding_client

_embeddings = None


class EmbeddingClient(Protocol):
    async def aembed_documents(self, texts: list[str]) -> list[list[float]]: ...

    async def aembed_query(self, query: str) -> list[float]: ...


def get_embeddings() -> EmbeddingClient:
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
