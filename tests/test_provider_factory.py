from types import SimpleNamespace

import pytest

from app.config import Settings
from app.providers.factory import build_embedding_client, build_llm_client


def test_settings_default_embedding_provider_is_ollama():
    settings = Settings()
    assert settings.embedding_provider == "ollama"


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
