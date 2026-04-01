# RAG Lab Advanced Rerank Configuration Design

## Goal

在现有 `RAG实验台` 中新增“高级配置面板”，支持开发环境下按次配置 rerank 行为，并更新现有 RAG 测试接口契约以透传高级参数，便于对比不同 provider 与参数组合对检索链路的影响。

## Scope

### In Scope

- 在 `frontend/src/components/rag-lab/QuestionWorkbench.vue` 新增高级配置面板。
- 在 `frontend/src/pages/RagLabPage.vue` 扩展提交 payload、历史记录与最近提交展示。
- 在 `frontend/src/services/ragLabApi.js` 扩展 `/ask-debug` 与 `/ask` 请求体，透传 rerank 参数。
- 在 `frontend/src/config/api.js` 更新 API 测试卡片中的聊天接口字段。
- 更新前端测试（API 适配层 + 页面行为）。
- 更新开发文档，说明开发环境 provider 配置方式与请求级覆盖优先级。

### Out of Scope

- 不新增独立页面，继续复用现有 RAG 实验台。
- 不实现 provider 自动探测或自动切换。
- 不修改非 RAG 实验台无关的 UI 模块。

## Core Decisions

1. **入口不拆分**
   - 高级配置直接嵌入 `QuestionWorkbench`，避免新增导航和重复状态管理。

2. **参数分层**
   - 请求层支持：`rerank_provider`、`rerank_model`、`rerank_top_n`、`rerank_timeout_ms`。
   - 可选参数为空时不下发，保持向后兼容与后端宽容处理。

3. **回退一致性**
   - `ask-debug` 失败回退 `ask` 时，保持相同 rerank 配置，确保单次实验语义一致。

4. **兼容优先**
   - 不提供高级配置时，沿用后端环境变量默认行为。
   - 页面展示保留“本次配置摘要”，便于排查“为何这次结果不同”。

## UX Design

### 1) 高级配置面板布局

在“问题工作台”增加折叠区（默认收起）：

- `rerank_provider` 下拉
  - `auto`（表示不传，让后端按环境默认）
  - `heuristic`
  - `vllm`
  - `siliconflow`
  - `noop`
- `rerank_model` 文本输入（可空）
- `rerank_top_n` 数字输入（可空，建议 1-100）
- `rerank_timeout_ms` 数字输入（可空，建议 100-10000）
- `show_raw_trace_meta` 开关（仅前端展示层使用）

### 2) 页面展示

- `RagLabPage` 结果区域展示本次 rerank 配置摘要（provider/model/top_n/timeout）。
- 历史列表每次运行显示 provider tag，快速识别实验条件。
- 最近一次提交 JSON 中包含 `rerankConfig`。

## Data Contract

### Frontend Internal Payload

`QuestionWorkbench -> RagLabPage`:

```json
{
  "query": "四羊方尊有什么历史价值？",
  "templateId": "artifact-history",
  "rerankConfig": {
    "provider": "vllm",
    "model": "Qwen/Qwen3-Reranker-8B",
    "top_n": 12,
    "timeout_ms": 3000
  }
}
```

### API Request Payload (RAG Lab)

`runRagExperiment` 发往后端：

```json
{
  "session_id": "...",
  "message": "...",
  "rerank_provider": "vllm",
  "rerank_model": "Qwen/Qwen3-Reranker-8B",
  "rerank_top_n": 12,
  "rerank_timeout_ms": 3000
}
```

规则：

- `provider=auto` 时不发送 `rerank_provider`。
- `model/top_n/timeout` 若空值则不发送。
- `ask-debug` 与 fallback `ask` 使用同一 payload。

## Backend Compatibility Notes

为完整支持方案 B，后端 `ChatRequest` 建议补充可选字段并透传：

- `rerank_provider: Literal["noop", "heuristic", "vllm", "siliconflow"] | None`
- `rerank_model: str | None`
- `rerank_top_n: int | None`
- `rerank_timeout_ms: int | None`

若后端暂未支持高级字段，前端仍应容错：

- 不影响基础提问流程。
- 在 422 响应时提示“当前后端版本不支持该高级参数”。

## Testing Strategy

### Frontend Unit/Integration

1. `frontend/src/tests/ragLabApi.spec.js`
   - 断言 `rerank_provider` 与高级参数正确进入 `ask-debug` 请求体。
   - 断言 fallback 到 `ask` 时参数不丢失。
   - 断言 `provider=auto` 与空字段不下发。

2. `frontend/src/tests/ragLabPage.spec.js`
   - 断言高级配置能够传递到 `runRagExperiment`。
   - 断言运行历史与最近提交包含配置摘要。

3. `frontend/src/tests/questionWorkbench.spec.js`
   - 断言高级面板字段交互与 emit payload 正确。

### Optional Backend Tests (if API contract extended)

- `tests/test_chat_debug.py`
  - 校验新字段透传。
- `tests/test_rag.py`
  - 校验链路参数签名变更后兼容。

## Developer Configuration Guide (to be added in frontend/README.md)

### 1) 默认 provider（后端环境）

```bash
RERANK_PROVIDER=heuristic
```

### 2) 本地 vLLM

```bash
RERANK_PROVIDER=vllm
RERANK_VLLM_BASE_URL=http://localhost:8000
RERANK_VLLM_MODEL=Qwen/Qwen3-Reranker-8B
RERANK_VLLM_TIMEOUT=3.0
RERANK_VLLM_ENDPOINT=/v1/rerank
```

### 3) SiliconFlow

```bash
RERANK_PROVIDER=siliconflow
RERANK_SILICONFLOW_BASE_URL=https://api.siliconflow.cn
RERANK_SILICONFLOW_API_KEY=<your-token>
RERANK_SILICONFLOW_MODEL=BAAI/bge-reranker-v2-m3
RERANK_SILICONFLOW_TIMEOUT=3.0
```

### 4) 生效优先级

- 请求级高级配置（RAG实验台）
- 请求级 provider
- 环境变量默认 provider

## Risks and Mitigations

- 风险：前后端字段未同步导致 422。
  - 缓解：保持字段可选、空值不发送、错误提示明确。
- 风险：高级配置面板增加使用复杂度。
  - 缓解：默认收起，保留模板+一键提交主路径。
- 风险：测试覆盖不足导致回退链路参数丢失。
  - 缓解：专门增加 fallback 参数一致性测试。
