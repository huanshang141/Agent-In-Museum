# Rerank Manual Multi-Provider Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 为 MuseAI 检索链路接入可用的远程 rerank 服务（vLLM 与 SiliconFlow），并支持每次请求显式指定 provider，同时保持失败降级与现有 API 兼容。

**Architecture:** 在 `app/services/rerank.py` 引入 provider-specific reranker 适配器与工厂函数，`chat -> rag -> retriever` 链路新增 `rerank_provider` 透传，retriever 中按 provider 选择实例并执行 rerank；provider 失败统一回退 `NoopReranker`，不做自动探测。

**Tech Stack:** FastAPI, Pydantic v2, SQLAlchemy Async, httpx, Pytest, Ruff, uv

---

### Task 1: 扩展配置模型与环境变量模板

**Files:**
- Modify: `app/config.py`
- Modify: `.env.example`
- Test: `tests/test_services.py`

**Step 1: Write the failing test**

```python
from app.config import Settings


def test_settings_exposes_rerank_provider_fields() -> None:
    settings = Settings(
        rerank_provider="vllm",
        rerank_vllm_base_url="http://localhost:8000",
        rerank_siliconflow_base_url="https://api.siliconflow.cn",
    )

    assert settings.rerank_provider == "vllm"
    assert settings.rerank_vllm_base_url.startswith("http")
    assert settings.rerank_siliconflow_base_url.startswith("https")
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_services.py::test_settings_exposes_rerank_provider_fields -v`
Expected: FAIL with missing Settings attributes

**Step 3: Write minimal implementation**

In `app/config.py`, add rerank settings fields:

```python
    rerank_provider: str = "heuristic"
    rerank_return_documents: bool = True

    rerank_vllm_base_url: str = "http://localhost:8000"
    rerank_vllm_model: str = "Qwen/Qwen3-Reranker-8B"
    rerank_vllm_timeout: float = 3.0
    rerank_vllm_endpoint: str = "/v1/rerank"

    rerank_siliconflow_base_url: str = "https://api.siliconflow.cn"
    rerank_siliconflow_api_key: str = ""
    rerank_siliconflow_model: str = "BAAI/bge-reranker-v2-m3"
    rerank_siliconflow_timeout: float = 3.0
```

In `.env.example`, add matching `RERANK_*` variables.

**Step 4: Run tests to verify pass**

Run: `uv run pytest tests/test_services.py::test_settings_exposes_rerank_provider_fields -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/config.py .env.example tests/test_services.py
git commit -m "feat: add rerank provider configuration settings"
```

---

### Task 2: 实现多 provider reranker 与工厂函数

**Files:**
- Modify: `app/services/rerank.py`
- Test: `tests/test_rerank.py`

**Step 1: Write the failing tests**

```python
from app.services.rerank import create_reranker


def test_create_reranker_returns_vllm_instance_for_vllm_provider(settings_stub):
    reranker = create_reranker(settings_stub, provider="vllm")
    assert reranker.__class__.__name__ == "VLLMReranker"


def test_create_reranker_returns_siliconflow_instance_for_siliconflow_provider(settings_stub):
    reranker = create_reranker(settings_stub, provider="siliconflow")
    assert reranker.__class__.__name__ == "SiliconFlowReranker"
```

```python
def test_create_reranker_raises_for_unknown_provider(settings_stub):
    with pytest.raises(ValueError, match="Unsupported rerank provider"):
        create_reranker(settings_stub, provider="unknown")
```

**Step 2: Run tests to verify fail**

Run: `uv run pytest tests/test_rerank.py::test_create_reranker_returns_vllm_instance_for_vllm_provider tests/test_rerank.py::test_create_reranker_returns_siliconflow_instance_for_siliconflow_provider tests/test_rerank.py::test_create_reranker_raises_for_unknown_provider -v`
Expected: FAIL because `create_reranker` and provider classes do not exist

**Step 3: Write minimal implementation**

In `app/services/rerank.py`:

- Add provider config dataclasses
- Add `VLLMReranker` and `SiliconFlowReranker` classes
- Add `create_reranker(settings, provider: str | None = None) -> Reranker`

Factory mapping:

```python
if selected == "noop":
    return NoopReranker()
if selected == "heuristic":
    return HeuristicReranker()
if selected == "vllm":
    return VLLMReranker(...)
if selected == "siliconflow":
    return SiliconFlowReranker(...)
raise ValueError(f"Unsupported rerank provider: {selected}")
```

**Step 4: Run tests to verify pass**

Run: `uv run pytest tests/test_rerank.py -v`
Expected: PASS for factory selection tests

**Step 5: Commit**

```bash
git add app/services/rerank.py tests/test_rerank.py
git commit -m "feat: add vllm and siliconflow reranker adapters"
```

---

### Task 3: 实现 vLLM 与 SiliconFlow 响应映射与兼容逻辑

**Files:**
- Modify: `app/services/rerank.py`
- Test: `tests/test_rerank.py`

**Step 1: Write the failing tests**

```python
def test_vllm_reranker_maps_result_index_to_candidates(monkeypatch):
    # mock /v1/rerank response with results index=[1,0]
    # assert output order/document_id/score/rank updated correctly
```

```python
def test_vllm_reranker_falls_back_to_legacy_rerank_endpoint_on_404(monkeypatch):
    # first call /v1/rerank -> 404, second call /rerank -> 200
    # assert second endpoint used and results returned
```

```python
def test_siliconflow_reranker_sets_auth_header_and_maps_token_meta(monkeypatch):
    # assert Authorization header present
    # assert meta includes rerank_input_tokens from response.meta
```

**Step 2: Run tests to verify fail**

Run: `uv run pytest tests/test_rerank.py::test_vllm_reranker_maps_result_index_to_candidates tests/test_rerank.py::test_vllm_reranker_falls_back_to_legacy_rerank_endpoint_on_404 tests/test_rerank.py::test_siliconflow_reranker_sets_auth_header_and_maps_token_meta -v`
Expected: FAIL due to missing mapping/fallback behavior

**Step 3: Write minimal implementation**

In reranker classes:

- Build request payload with `model/query/documents/top_n/return_documents`
- Parse `results[*].index` and `relevance_score`
- Reconstruct output candidates while preserving original fields
- Add meta fields (`rerank_provider`, `rerank_model`, `rerank_latency_ms`, `rerank_input_tokens`)
- For vLLM: if first endpoint returns 404, retry `/rerank`

**Step 4: Run tests to verify pass**

Run: `uv run pytest tests/test_rerank.py -v`
Expected: PASS for mapping/fallback/auth tests

**Step 5: Commit**

```bash
git add app/services/rerank.py tests/test_rerank.py
git commit -m "feat: map remote rerank responses into retrieval candidates"
```

---

### Task 4: 将 provider 参数接入 retriever 并保持降级

**Files:**
- Modify: `app/services/retriever.py`
- Test: `tests/test_retriever.py`

**Step 1: Write the failing tests**

```python
@pytest.mark.asyncio
async def test_retrieve_candidates_uses_explicit_provider(monkeypatch):
    # patch create_reranker to record provider
    # call retrieve_candidates(..., rerank_provider="vllm")
    # assert provider == "vllm"
```

```python
@pytest.mark.asyncio
async def test_retrieve_candidates_uses_settings_default_when_provider_missing(monkeypatch):
    # set settings.rerank_provider="siliconflow"
    # call retrieve_candidates(..., rerank_provider=None)
    # assert factory called with siliconflow
```

```python
@pytest.mark.asyncio
async def test_retrieve_candidates_falls_back_to_noop_when_selected_provider_fails(monkeypatch):
    # selected reranker raises RuntimeError
    # assert returned list still comes from noop fallback
```

**Step 2: Run tests to verify fail**

Run: `uv run pytest tests/test_retriever.py::test_retrieve_candidates_uses_explicit_provider tests/test_retriever.py::test_retrieve_candidates_uses_settings_default_when_provider_missing tests/test_retriever.py::test_retrieve_candidates_falls_back_to_noop_when_selected_provider_fails -v`
Expected: FAIL because retriever does not accept `rerank_provider`

**Step 3: Write minimal implementation**

In `app/services/retriever.py`:

- Add `rerank_provider: str | None = None` parameter to both retrieve functions
- Resolve reranker:

```python
if reranker is None:
    reranker = create_reranker(settings, provider=rerank_provider)
```

- Execute rerank using `await asyncio.to_thread(...)`
- Keep existing exception handling and noop fallback
- Add provider info into metrics log extra

**Step 4: Run tests to verify pass**

Run: `uv run pytest tests/test_retriever.py -v`
Expected: PASS including existing degradation tests

**Step 5: Commit**

```bash
git add app/services/retriever.py tests/test_retriever.py
git commit -m "feat: wire manual rerank provider selection into retriever"
```

---

### Task 5: 从 API 到 RAG 全链路透传 rerank_provider

**Files:**
- Modify: `app/schemas/chat.py`
- Modify: `app/api/v1/chat.py`
- Modify: `app/services/rag.py`
- Test: `tests/test_chat_debug.py`
- Test: `tests/test_rag.py`

**Step 1: Write the failing tests**

```python
@pytest.mark.asyncio
async def test_ask_debug_passes_rerank_provider_to_rag(client, monkeypatch):
    # patch retrieve_context_with_trace to capture rerank_provider
    # POST /ask-debug with rerank_provider="vllm"
    # assert captured provider == "vllm"
```

```python
@pytest.mark.asyncio
async def test_ask_returns_422_for_invalid_rerank_provider(client):
    # POST /ask with rerank_provider="invalid"
    # assert 422
```

Update `tests/test_rag.py` monkeypatch stubs to accept `rerank_provider`.

**Step 2: Run tests to verify fail**

Run: `uv run pytest tests/test_chat_debug.py::test_ask_debug_passes_rerank_provider_to_rag tests/test_chat_debug.py::test_ask_returns_422_for_invalid_rerank_provider tests/test_rag.py -v`
Expected: FAIL due to schema/signature mismatch

**Step 3: Write minimal implementation**

- In `ChatRequest`, add:

```python
rerank_provider: Literal["noop", "heuristic", "vllm", "siliconflow"] | None = None
```

- In `/ask` and `/ask-debug`, pass `request.rerank_provider` to rag service
- In `retrieve_context` and `retrieve_context_with_trace`, accept/pass `rerank_provider` to retriever

**Step 4: Run tests to verify pass**

Run: `uv run pytest tests/test_chat_debug.py tests/test_rag.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add app/schemas/chat.py app/api/v1/chat.py app/services/rag.py tests/test_chat_debug.py tests/test_rag.py
git commit -m "feat: pass rerank provider from chat api into retrieval pipeline"
```

---

### Task 6: 全量验证与文档核对

**Files:**
- Modify: `docs/plans/2026-04-01-rerank-manual-multi-provider-design.md` (only if implementation divergence appears)

**Step 1: Run lint and targeted tests**

Run:

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest tests/test_rerank.py tests/test_retriever.py tests/test_chat_debug.py tests/test_rag.py -v
```

Expected: all PASS

**Step 2: Run broader regression tests**

Run: `uv run pytest tests -v`
Expected: PASS (or known unrelated pre-existing failures recorded)

**Step 3: Final consistency review**

- Ensure no API contract break for requests without `rerank_provider`
- Ensure manual mode behavior in code comments/docstrings matches design
- Ensure no secrets added to repo (`RERANK_SILICONFLOW_API_KEY` remains placeholder in `.env.example`)

**Step 4: Commit**

```bash
git add app/ tests/ docs/plans/2026-04-01-rerank-manual-multi-provider-design.md
git commit -m "feat: implement manual multi-provider rerank integration"
```

---

## Notes

- Keep `RetrievalCandidate` schema unchanged; only enrich `meta` fields.
- Prefer deterministic ranking output: final rank should follow remote results order.
- Do not add automatic provider failover logic; this is explicitly out of scope.
