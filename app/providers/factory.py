from langchain_community.embeddings import OllamaEmbeddings
from langchain_openai import ChatOpenAI, OpenAIEmbeddings


def build_llm_client(settings):
    provider = settings.llm_provider
    if provider != "openai_compatible":
        raise ValueError(f"Unsupported llm provider: {provider}")
    if not settings.llm_api_key:
        raise ValueError("llm_api_key is required for openai_compatible llm provider")
    return ChatOpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
    )


def build_embedding_client(settings):
    provider = settings.embedding_provider
    if provider == "openai":
        if not settings.embedding_openai_api_key:
            raise ValueError("embedding_openai_api_key is required for openai embedding provider")
        return OpenAIEmbeddings(
            base_url=settings.embedding_openai_base_url,
            api_key=settings.embedding_openai_api_key,
            model=settings.embedding_openai_model,
        )
    if provider == "ollama":
        return OllamaEmbeddings(
            base_url=settings.embedding_ollama_base_url,
            model=settings.embedding_ollama_model,
        )
    raise ValueError(f"Unsupported embedding provider: {provider}")
