# Provider Factory Design

## Goal

在当前 Phase 1 基础上引入 provider factory 模式，使 LLM 与 Embedding 客户端构建逻辑解耦，支持：

- OpenAI-compatible LLM（可配置 `base_url` / `api_key` / `model`）
- OpenAI-compatible Embedding
- Ollama Embedding（默认）

同时保持现有业务接口与 API 路由不变。

## Scope

本次改动聚焦于“客户端构建层”与“配置层”升级，不改动业务 API 协议。

### In scope

- 新增 provider factory（`build_llm_client`, `build_embedding_client`）
- 配置模型扩展（LLM + Embedding provider 参数）
- `rag.py`/`embedding.py` 改为依赖工厂
- `.env.example` 与依赖更新
- 对应单元测试与回归测试

### Out of scope

- 新增额外 provider（Azure/OpenRouter/vLLM 特化）
- 前端与 API 协议变更
- 检索策略或 Prompt 策略重构

## Design

### 1) 新增 Provider Factory

新增 `app/providers/factory.py`，统一构建逻辑。

- `build_llm_client(settings) -> ChatOpenAI`
  - 使用 OpenAI-compatible 参数初始化：
    - `base_url=settings.llm_base_url`
    - `api_key=settings.llm_api_key`
    - `model=settings.llm_model`
- `build_embedding_client(settings)`
  - 根据 `settings.embedding_provider` 分流：
    - `openai` -> `OpenAIEmbeddings`
    - `ollama` -> `OllamaEmbeddings`

工厂层负责参数校验与 fail-fast（provider 非法、关键参数缺失时直接抛错）。

### 2) 配置模型扩展

在 `app/config.py` 增加字段：

- LLM:
  - `llm_provider: str = "openai_compatible"`
  - `llm_base_url: str = "https://api.openai.com/v1"`
  - `llm_api_key: str = ""`
  - `llm_model: str = "gpt-4o-mini"`
- Embedding:
  - `embedding_provider: str = "ollama"`  # 按用户要求默认 ollama
  - `embedding_openai_base_url: str = "https://api.openai.com/v1"`
  - `embedding_openai_api_key: str = ""`
  - `embedding_openai_model: str = "text-embedding-3-small"`
  - `embedding_ollama_base_url: str = "http://localhost:11434"`
  - `embedding_ollama_model: str = "nomic-embed-text"`

兼容策略：保留已有 `openai_*` 字段以避免立刻破坏已有环境，工厂优先读取新字段。

### 3) 服务层接入工厂

- `app/services/rag.py`
  - `get_llm()` 不再直接构造 `ChatOpenAI`，改为使用 `build_llm_client(get_settings())`
- `app/services/embedding.py`
  - `get_embeddings()` 不再直接构造 `OpenAIEmbeddings`，改为使用 `build_embedding_client(get_settings())`
  - 外部函数签名保持不变：
    - `embed_texts(texts: list[str]) -> list[list[float]]`
    - `embed_query(query: str) -> list[float]`

### 4) 依赖与环境模板

- `pyproject.toml` 添加：
  - `langchain-ollama`
- `.env.example` 添加/更新：
  - LLM OpenAI-compatible 配置组
  - Embedding provider + OpenAI/Ollama 配置组

## Data Flow

1. 应用启动读取 `Settings`
2. 业务层请求 LLM/Embedding 客户端
3. 工厂根据 provider 与配置构建具体客户端
4. 业务层调用统一接口（`ainvoke`/`aembed_*`）

## Error Handling

- provider 非法：抛 `ValueError("Unsupported embedding provider: ...")`
- 关键参数缺失（如 OpenAI-compatible 缺 api_key）：抛 `ValueError` 并带清晰字段名
- 保持现有 RAG fallback 机制，不让调用路径无限阻塞

## Test Plan

新增测试：

- `tests/test_provider_factory.py`
  - `build_llm_client` 使用 base_url/api_key/model 构造
  - `embedding_provider=openai` -> OpenAIEmbeddings
  - `embedding_provider=ollama` -> OllamaEmbeddings
  - 非法 provider 抛错

回归验证：

- 现有 `tests/test_rag.py`、`tests/test_security.py`、`tests/test_auth.py` 全通过
- `ruff` 与 `pytest` 全量通过

## Rollout Notes

- 默认 embedding provider 切换为 `ollama` 可能影响无本地 Ollama 的环境。
- 为避免上线风险，部署环境需显式配置：
  - 使用 OpenAI embedding 时设置 `EMBEDDING_PROVIDER=openai`
