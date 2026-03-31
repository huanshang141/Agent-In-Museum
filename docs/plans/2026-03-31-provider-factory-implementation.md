# Provider Factory (LLM + Embedding) Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 引入 provider factory 模式，支持 OpenAI-compatible LLM 配置与 Ollama/OpenAI Embedding 双提供方切换（默认 Ollama）。

**Architecture:** 新增 `app/providers/factory.py` 统一构建 LLM/Embedding 客户端，`rag.py` 与 `embedding.py` 只依赖工厂接口。配置层新增 provider 与连接参数，实现运行时配置驱动。通过单测覆盖 provider 分流与错误分支，确保改造后现有 RAG 调用链保持可用。

**Tech Stack:** FastAPI, Pydantic Settings, LangChain OpenAI, LangChain Ollama, Pytest, Ruff

---

### Task 1: Provider Factory 测试先行

**Files:**
- Create: `tests/test_provider_factory.py`
- Test: `tests/test_provider_factory.py`

**Step 1: Write the failing test**

```python
from types import SimpleNamespace

import pytest

from app.providers.factory import build_embedding_client, build_llm_client


def test_build_llm_client_openai_compatible_uses_config():
    settings = SimpleNamespace(
        llm_provider="openai_compatible",
        llm_base_url="https://example.com/v1",
        llm_api_key="test-key",
        llm_model="gpt-test",
    )
    client = build_llm_client(settings)
    assert client.model_name == "gpt-test"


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
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_provider_factory.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.providers.factory'`

**Step 3: Write minimal implementation scaffold**

Create empty package scaffolding:

```python
# app/providers/__init__.py
```

```python
# app/providers/factory.py
from langchain_openai import ChatOpenAI, OpenAIEmbeddings


def build_llm_client(settings):
    raise NotImplementedError


def build_embedding_client(settings):
    raise NotImplementedError
```

**Step 4: Run test to verify it still fails for behavior**

Run: `uv run pytest tests/test_provider_factory.py -v`
Expected: FAIL with `NotImplementedError`

**Step 5: Commit**

```bash
git add tests/test_provider_factory.py app/providers/__init__.py app/providers/factory.py
git commit -m "test: add provider factory test coverage skeleton"
```

---

### Task 2: 实现 Provider Factory

**Files:**
- Modify: `app/providers/factory.py`
- Modify: `app/providers/__init__.py`
- Test: `tests/test_provider_factory.py`

**Step 1: Write the failing test (error branches)**

Add two fail-fast tests:

```python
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
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_provider_factory.py -v`
Expected: FAIL on missing provider validation / missing api key validation

**Step 3: Write minimal implementation**

```python
from langchain_ollama import OllamaEmbeddings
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
```

`app/providers/__init__.py`:

```python
from app.providers.factory import build_embedding_client, build_llm_client

__all__ = ["build_llm_client", "build_embedding_client"]
```

**Step 4: Run tests to verify pass**

Run: `uv run pytest tests/test_provider_factory.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/providers/factory.py app/providers/__init__.py tests/test_provider_factory.py
git commit -m "feat: implement llm and embedding provider factory"
```

---

### Task 3: 配置层扩展

**Files:**
- Modify: `app/config.py`
- Modify: `.env.example`

**Step 1: Write the failing test**

Add config default assertions in `tests/test_provider_factory.py`:

```python
from app.config import Settings


def test_settings_default_embedding_provider_is_ollama():
    settings = Settings()
    assert settings.embedding_provider == "ollama"
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_provider_factory.py -v -k default_embedding_provider`
Expected: FAIL with missing attribute `embedding_provider`

**Step 3: Write minimal implementation**

In `app/config.py` add:

```python
    llm_provider: str = "openai_compatible"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"

    embedding_provider: str = "ollama"
    embedding_openai_base_url: str = "https://api.openai.com/v1"
    embedding_openai_api_key: str = ""
    embedding_openai_model: str = "text-embedding-3-small"
    embedding_ollama_base_url: str = "http://localhost:11434"
    embedding_ollama_model: str = "nomic-embed-text"
```

In `.env.example` add matching env keys with comments。

**Step 4: Run test to verify pass**

Run: `uv run pytest tests/test_provider_factory.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/config.py .env.example tests/test_provider_factory.py
git commit -m "feat: add provider-driven llm and embedding settings"
```

---

### Task 4: 服务层接入工厂

**Files:**
- Modify: `app/services/embedding.py`
- Modify: `app/services/rag.py`
- Modify: `tests/test_rag.py`

**Step 1: Write the failing test**

Add factory usage assertion by monkeypatching build functions:

```python
@pytest.mark.asyncio
async def test_generate_answer_uses_factory_llm(monkeypatch):
    class DummyResp:
        content = "ok"

    class DummyLLM:
        async def ainvoke(self, _prompt):
            return DummyResp()

    monkeypatch.setattr("app.services.rag.build_llm_client", lambda _settings: DummyLLM())
    monkeypatch.setattr("app.services.rag._llm", None)
    answer = await generate_answer("q", ["ctx"])
    assert answer == "ok"
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_rag.py -v -k uses_factory_llm`
Expected: FAIL with missing symbol patch target or old constructor path

**Step 3: Write minimal implementation**

`app/services/embedding.py`:

```python
from app.providers import build_embedding_client

_embeddings = None


def get_embeddings():
    global _embeddings
    if _embeddings is None:
        _embeddings = build_embedding_client(get_settings())
    return _embeddings
```

`app/services/rag.py`:

```python
from app.providers import build_llm_client


def get_llm() -> ChatOpenAI:
    global _llm
    if _llm is None:
        _llm = build_llm_client(settings)
    return _llm
```

保留现有超时与 fallback 逻辑不变。

**Step 4: Run tests to verify pass**

Run: `uv run pytest tests/test_rag.py tests/test_provider_factory.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/services/embedding.py app/services/rag.py tests/test_rag.py tests/test_provider_factory.py
git commit -m "refactor: route llm and embedding client creation through provider factory"
```

---

### Task 5: 依赖与全量验证

**Files:**
- Modify: `pyproject.toml`
- Modify: `uv.lock` (generated)

**Step 1: Write failing check**

Run import check (before adding dependency):

Run: `uv run python -c "from langchain_ollama import OllamaEmbeddings"`
Expected: FAIL with `ModuleNotFoundError`

**Step 2: Add dependency and sync**

In `pyproject.toml` dependencies add:

```toml
"langchain-ollama>=0.2.0",
```

Run: `uv sync`
Expected: lockfile updated with langchain-ollama

**Step 3: Run verification suite**

Run:

```bash
uv run ruff check app tests scripts
uv run pytest tests/ -v --cov=app --cov-report=term-missing
```

Expected: all checks pass

**Step 4: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "chore: add ollama embedding dependency"
```

**Step 5: Final integration commit**

```bash
git add app/config.py .env.example app/providers app/services/embedding.py app/services/rag.py tests/
git commit -m "feat: add provider factory for openai-compatible llm and ollama embedding"
```

---

### Task 6: Smoke 验证（可选但推荐）

**Step 1: 验证默认 Ollama embedding 配置可加载（不要求本机必须启动 ollama）**

Run:

```bash
uv run python -c "from app.services.embedding import get_embeddings; print(type(get_embeddings()).__name__)"
```

Expected: 输出 `OllamaEmbeddings`

**Step 2: 验证 OpenAI-compatible LLM 参数可配置**

Run:

```bash
LLM_BASE_URL="https://api.openai.com/v1" LLM_API_KEY="dummy" LLM_MODEL="gpt-4o-mini" uv run python -c "from app.services.rag import get_llm; print(get_llm().model_name)"
```

Expected: 输出 `gpt-4o-mini`

**Step 3: Document config usage**

在 `docs/plans/2026-03-31-provider-factory-design.md` 末尾补一段运行示例（可选）。

---

## Notes

- 默认 `EMBEDDING_PROVIDER=ollama` 为用户明确要求。
- 若部署环境未提供 Ollama，需要显式设置 `EMBEDDING_PROVIDER=openai` 及相关 OpenAI-compatible embedding 参数。
- 本计划保持 API 合同不变，不影响已有 `/api/v1` 路由与调用方。
