from types import SimpleNamespace

import pytest

from app.config import Settings
from app.providers.factory import build_embedding_client, build_llm_client


def test_settings_defaults_are_stable_without_local_env_file():
    """单元测试应使用隔离配置，不受本地 .env 影响"""
    settings = Settings(_env_file=None)
    assert settings.rerank_siliconflow_api_key == ""


def test_settings_default_embedding_provider_is_ollama():
    settings = Settings()
    assert settings.embedding_provider == "ollama"


def test_settings_default_rerank_provider_configuration():
    settings = Settings()
    assert settings.rerank_provider == "heuristic"
    assert settings.rerank_return_documents is True
    assert settings.rerank_vllm_base_url == "http://localhost:8000"
    assert settings.rerank_vllm_model == "Qwen/Qwen3-Reranker-8B"
    assert settings.rerank_vllm_timeout == 3.0
    assert settings.rerank_vllm_endpoint == "/v1/rerank"
    assert settings.rerank_siliconflow_base_url == "https://api.siliconflow.cn"
    assert settings.rerank_siliconflow_api_key == ""
    assert settings.rerank_siliconflow_model == "BAAI/bge-reranker-v2-m3"
    assert settings.rerank_siliconflow_timeout == 3.0


def test_build_llm_client_openai_compatible_uses_config():
    settings = SimpleNamespace(
        llm_provider="openai_compatible",
        llm_base_url="https://example.com/v1",
        llm_api_key="test-key",
        llm_model="gpt-test",
    )
    client = build_llm_client(settings)
    assert client.model_name == "gpt-test"


def test_build_llm_client_invalid_provider_raises():
    settings = SimpleNamespace(
        llm_provider="invalid",
        llm_base_url="https://example.com/v1",
        llm_api_key="test-key",
        llm_model="gpt-test",
    )
    with pytest.raises(ValueError, match="Unsupported llm provider"):
        build_llm_client(settings)


def test_build_llm_client_missing_api_key_raises():
    settings = SimpleNamespace(
        llm_provider="openai_compatible",
        llm_base_url="https://example.com/v1",
        llm_api_key="",
        llm_model="gpt-test",
    )
    with pytest.raises(ValueError, match="llm_api_key"):
        build_llm_client(settings)


def test_build_embedding_client_openai_provider():
    settings = SimpleNamespace(
        embedding_provider="openai",
        embedding_openai_base_url="https://example.com/v1",
        embedding_openai_api_key="test-key",
        embedding_openai_model="text-embedding-3-small",
        embedding_ollama_base_url="http://localhost:11434",
        embedding_ollama_model="nomic-embed-text",
    )
    client = build_embedding_client(settings)
    assert client.model == "text-embedding-3-small"


def test_build_embedding_client_ollama_provider():
    settings = SimpleNamespace(
        embedding_provider="ollama",
        embedding_openai_base_url="https://example.com/v1",
        embedding_openai_api_key="test-key",
        embedding_openai_model="text-embedding-3-small",
        embedding_ollama_base_url="http://localhost:11434",
        embedding_ollama_model="nomic-embed-text",
    )
    client = build_embedding_client(settings)
    assert client.model == "nomic-embed-text"


def test_build_embedding_client_invalid_provider_raises():
    settings = SimpleNamespace(
        embedding_provider="invalid",
        embedding_openai_base_url="https://example.com/v1",
        embedding_openai_api_key="test-key",
        embedding_openai_model="text-embedding-3-small",
        embedding_ollama_base_url="http://localhost:11434",
        embedding_ollama_model="nomic-embed-text",
    )
    with pytest.raises(ValueError, match="Unsupported embedding provider"):
        build_embedding_client(settings)


@pytest.mark.asyncio
async def test_get_embeddings_builds_via_factory(monkeypatch):
    import app.services.embedding as embedding_module

    class DummyEmbeddings:
        async def aembed_documents(self, _texts):
            return [[0.1, 0.2]]

        async def aembed_query(self, _query):
            return [0.1, 0.2]

    called = {"factory": False}

    def fake_build_embedding_client(_settings):
        called["factory"] = True
        return DummyEmbeddings()

    monkeypatch.setattr(embedding_module, "_embeddings", None)
    monkeypatch.setattr("app.services.embedding.build_embedding_client", fake_build_embedding_client)

    embeddings = embedding_module.get_embeddings()

    assert called["factory"] is True
    assert await embeddings.aembed_query("query") == [0.1, 0.2]
