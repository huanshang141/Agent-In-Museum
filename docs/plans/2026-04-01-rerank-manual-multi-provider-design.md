# Rerank Manual Multi-Provider Design

## Goal

在现有 `rerank` 仅有接口与回退能力的基础上，接入真实远程重排序服务，并保持当前检索管线稳定：

- 支持 `vllm` 与 `siliconflow` 两类远程 provider。
- 保留 `heuristic` / `noop` 本地实现作为兼容与降级路径。
- 采用 **manual provider**：调用方每次请求可显式指定 provider；未指定时使用环境变量默认值。

## Scope

### In Scope

- 扩展 `app/services/rerank.py`，新增 `VLLMReranker` 与 `SiliconFlowReranker`。
- 新增 rerank provider 工厂与配置项。
- 在 `chat -> rag -> retriever` 链路透传 `rerank_provider`。
- 补齐针对 provider 选择、远程响应映射、失败降级的测试。
- 更新 `.env.example`，支持测试环境通过环境变量配置默认 provider。

### Out of Scope

- 不做 provider 自动探测与轮询重试。
- 不引入前端 UI 配置（仅保留后端接口字段，前端后续接入）。
- 不改变 `RetrievalCandidate` 主体结构与 RRF 融合算法。

## Core Decisions

1. **Provider 选择策略**
   - 优先使用请求显式参数 `rerank_provider`。
   - 若未提供，使用 `settings.rerank_provider`。
   - 非法 provider 在 API 输入层直接报错（422），避免静默降级掩盖配置问题。

2. **调用模式**
   - 继续保持 `Reranker` 协议形态。
   - 在 `retrieve_candidates` 中通过 `asyncio.to_thread(...)` 调用 `rerank(...)`，避免远程 HTTP 阻塞事件循环。

3. **降级策略**
   - 选定 provider 调用失败时，统一降级到 `NoopReranker`（保留现有行为）。
   - 不做 `vllm -> siliconflow` 或反向自动切换，严格符合 manual 模式。

4. **兼容映射策略**
   - 对 vLLM / SiliconFlow 均使用 `documents: list[str]` 输入。
   - 通过响应 `results[*].index` 回填到原始 `candidates`，保证 `document_id` 与元数据不丢失。

## Architecture

### 1) Config Layer (`app/config.py`)

新增配置字段：

- 通用：
  - `rerank_provider` (`heuristic` by default)
  - `rerank_return_documents` (default `True`)
- vLLM：
  - `rerank_vllm_base_url`
  - `rerank_vllm_model`
  - `rerank_vllm_timeout`
  - `rerank_vllm_endpoint` (default `/v1/rerank`)
- SiliconFlow：
  - `rerank_siliconflow_base_url`
  - `rerank_siliconflow_api_key`
  - `rerank_siliconflow_model`
  - `rerank_siliconflow_timeout`

### 2) Rerank Service Layer (`app/services/rerank.py`)

保留：

- `Reranker` protocol
- `NoopReranker`
- `HeuristicReranker`

新增：

- `VLLMRerankerConfig` / `SiliconFlowRerankerConfig`
- `VLLMReranker`
- `SiliconFlowReranker`
- `create_reranker(settings, provider)` 工厂函数

### 3) Retrieval Orchestration (`app/services/retriever.py`)

- 扩展 `retrieve_candidates(...)` / `retrieve_candidates_with_trace(...)` 参数：`rerank_provider: str | None = None`。
- 若 `reranker` 显式注入（测试场景）则优先使用注入实例；否则通过工厂按 provider 创建。
- rerank 失败保持降级逻辑并记录 provider 到日志指标。

### 4) API and RAG Bridge

- `ChatRequest` 增加可选字段：`rerank_provider`。
- `app/api/v1/chat.py` 在 `/ask` 与 `/ask-debug` 透传该字段。
- `app/services/rag.py` 的 `retrieve_context` / `retrieve_context_with_trace` 增加并透传 `rerank_provider`。

## Request/Response Mapping

### Input Mapping

内部输入：

- `query: str`
- `candidates: list[RetrievalCandidate]`
- `top_n: int`

远程请求：

- `model`
- `query`
- `documents=[candidate.content]`
- `top_n=min(top_n, len(candidates))`
- `return_documents=settings.rerank_return_documents`

### Output Mapping

远程响应 `results` 每项包含：

- `index`
- `relevance_score`

映射规则：

- `candidate = candidates[index]`
- 复制原 candidate 所有字段
- 更新：`score = relevance_score`、`rank = new_rank`
- `meta` 追加：
  - `rerank_provider`
  - `rerank_model`
  - `rerank_latency_ms`
  - `rerank_input_tokens`（有则记录）

## Provider-Specific Notes

### vLLM

- 主端点：`{base_url}{endpoint}`（默认 `/v1/rerank`）
- 兼容回退：主端点返回 404 时尝试 `{base_url}/rerank`
- 使用文档中 OpenAI-compatible rerank 形态

### SiliconFlow

- 端点：`{base_url}/v1/rerank`
- Header：`Authorization: Bearer <api_key>`
- 支持 `model/query/documents/top_n/return_documents`
- token 统计从 `meta[*].tokens.input_tokens` 容错汇总

## Error Handling

- 配置错误（如 `siliconflow` 缺少 API key）：构造 provider 时抛 `ValueError`。
- 网络错误、超时、非 2xx、响应字段缺失：抛异常到 retriever 层。
- retriever 层捕获后写日志并降级 `NoopReranker`。
- API 层参数非法由 Pydantic 校验产生 422。

## Observability

`hybrid_retrieval` 日志补充：

- `rerank_provider`
- `rerank_model`
- `rerank_in`
- `rerank_out`
- `rerank_ms`

候选 `meta` 中保留 provider 与延迟，便于调试 trace。

## Testing Strategy

1. `tests/test_rerank.py`
   - vLLM index 映射与分数更新。
   - vLLM 404 回退到 `/rerank`。
   - SiliconFlow header 鉴权与 token/meta 映射。

2. `tests/test_retriever.py`
   - provider 显式参数优先级。
   - 未显式传入时使用 settings 默认 provider。
   - provider 调用失败触发 noop 降级。

3. `tests/test_chat_debug.py`
   - `/ask-debug` 可接收并透传 `rerank_provider`。
   - 非法 `rerank_provider` 返回 422。

4. `tests/test_rag.py`
   - 更新 monkeypatch 函数签名，兼容新增参数。

## Rollout and Backward Compatibility

- 对已有请求完全兼容：`rerank_provider` 为可选字段。
- 默认值 `heuristic` 保持当前体验，不破坏本地开发。
- 测试/部署可通过 `.env` 设置 `RERANK_PROVIDER` 切换默认后端。
