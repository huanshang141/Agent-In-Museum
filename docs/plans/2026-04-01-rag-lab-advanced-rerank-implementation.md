# RAG Lab Advanced Rerank Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 在现有 RAG 实验台中增加高级 rerank 配置面板（provider/model/top_n/timeout），并把配置透传到现有 `ask-debug -> ask` 测试链路，同时补齐测试与开发环境配置文档。

**Architecture:** 以 `QuestionWorkbench` 作为配置入口，`RagLabPage` 作为状态聚合层，`ragLabApi` 作为请求契约适配层。高级配置默认收起，不影响原有实验主流程；仅在用户显式填写时下发对应字段，保持后端兼容。文档更新统一落到 `frontend/README.md`，说明 provider 环境变量与请求级覆盖优先级。

**Tech Stack:** Vue 3, Element Plus, Vitest, Vue Test Utils, Axios

---

### Task 1: 扩展 RAG API 适配层请求契约（含 fallback 一致性）

**Files:**
- Modify: `frontend/src/services/ragLabApi.js`
- Test: `frontend/src/tests/ragLabApi.spec.js`

**Step 1: Write the failing test**

```javascript
it('sends advanced rerank config to ask-debug and keeps it on ask fallback', async () => {
  vi.mocked(request)
    .mockResolvedValueOnce({ id: 'session-adv-1' })
    .mockRejectedValueOnce({ response: { status: 404 } })
    .mockResolvedValueOnce({ answer: 'ok' })

  await runRagExperiment({
    message: 'hello',
    rerank_config: {
      provider: 'vllm',
      model: 'Qwen/Qwen3-Reranker-8B',
      top_n: 12,
      timeout_ms: 3000
    }
  })

  expect(request).toHaveBeenNthCalledWith(2, {
    method: 'POST',
    url: '/api/v1/chat/ask-debug',
    data: {
      session_id: 'session-adv-1',
      message: 'hello',
      rerank_provider: 'vllm',
      rerank_model: 'Qwen/Qwen3-Reranker-8B',
      rerank_top_n: 12,
      rerank_timeout_ms: 3000
    },
    suppressErrorToast: true
  })

  expect(request).toHaveBeenNthCalledWith(3, {
    method: 'POST',
    url: '/api/v1/chat/ask',
    data: {
      session_id: 'session-adv-1',
      message: 'hello',
      rerank_provider: 'vllm',
      rerank_model: 'Qwen/Qwen3-Reranker-8B',
      rerank_top_n: 12,
      rerank_timeout_ms: 3000
    }
  })
})
```

**Step 2: Run test to verify it fails**

Run: `cd frontend && npm run test -- src/tests/ragLabApi.spec.js -t "advanced rerank config"`
Expected: FAIL, because request payload does not include rerank fields

**Step 3: Write minimal implementation**

In `frontend/src/services/ragLabApi.js`:

- Add helper to normalize `rerank_config`:

```javascript
function buildRerankPayload(config) {
  const provider = String(config?.provider ?? '').trim()
  const model = String(config?.model ?? '').trim()
  const topN = Number(config?.top_n)
  const timeoutMs = Number(config?.timeout_ms)

  const payload = {}
  if (provider && provider !== 'auto') payload.rerank_provider = provider
  if (model) payload.rerank_model = model
  if (Number.isFinite(topN) && topN > 0) payload.rerank_top_n = Math.trunc(topN)
  if (Number.isFinite(timeoutMs) && timeoutMs > 0) payload.rerank_timeout_ms = Math.trunc(timeoutMs)
  return payload
}
```

- Merge into base payload:

```javascript
const payload = { session_id, message, ...buildRerankPayload(data?.rerank_config) }
```

**Step 4: Run test to verify it passes**

Run: `cd frontend && npm run test -- src/tests/ragLabApi.spec.js -t "advanced rerank config"`
Expected: PASS

**Step 5: Commit**

```bash
git add frontend/src/services/ragLabApi.js frontend/src/tests/ragLabApi.spec.js
git commit -m "feat: support advanced rerank payload in rag lab api"
```

---

### Task 2: 在问题工作台增加高级配置面板并透传 payload

**Files:**
- Modify: `frontend/src/components/rag-lab/QuestionWorkbench.vue`
- Test: `frontend/src/tests/questionWorkbench.spec.js`

**Step 1: Write the failing test**

```javascript
it('emits query with advanced rerank config', async () => {
  const wrapper = mount(QuestionWorkbench, { props: { templates: [] } })

  await wrapper.get('textarea').setValue('四羊方尊是什么？')
  await wrapper.get('[data-test="rerank-provider-select"]').setValue('siliconflow')
  await wrapper.get('[data-test="rerank-model-input"]').setValue('BAAI/bge-reranker-v2-m3')
  await wrapper.get('[data-test="rerank-topn-input"]').setValue(8)
  await wrapper.get('[data-test="rerank-timeout-input"]').setValue(3500)
  await wrapper.get('[data-test="submit-btn"]').trigger('click')

  expect(wrapper.emitted('submit')[0][0]).toEqual({
    query: '四羊方尊是什么？',
    templateId: null,
    rerankConfig: {
      provider: 'siliconflow',
      model: 'BAAI/bge-reranker-v2-m3',
      top_n: 8,
      timeout_ms: 3500
    }
  })
})
```

**Step 2: Run test to verify it fails**

Run: `cd frontend && npm run test -- src/tests/questionWorkbench.spec.js -t "advanced rerank config"`
Expected: FAIL, because component currently does not render or emit rerank config

**Step 3: Write minimal implementation**

In `QuestionWorkbench.vue`:

- Add collapse panel with fields:
  - provider select (`auto`, `heuristic`, `vllm`, `siliconflow`, `noop`)
  - model input
  - top_n input-number
  - timeout_ms input-number
- Emit payload with `rerankConfig`.
- Keep default behavior when user does not touch advanced config (`provider='auto'`, other fields empty).

**Step 4: Run test to verify it passes**

Run: `cd frontend && npm run test -- src/tests/questionWorkbench.spec.js`
Expected: PASS

**Step 5: Commit**

```bash
git add frontend/src/components/rag-lab/QuestionWorkbench.vue frontend/src/tests/questionWorkbench.spec.js
git commit -m "feat: add advanced rerank controls to question workbench"
```

---

### Task 3: 在 RAG 实验台页面保留并展示高级配置

**Files:**
- Modify: `frontend/src/pages/RagLabPage.vue`
- Test: `frontend/src/tests/ragLabPage.spec.js`

**Step 1: Write the failing test**

```javascript
it('passes rerank config to runRagExperiment and shows provider in latest submission', async () => {
  runRagExperiment.mockResolvedValueOnce({ session_id: 's1', answer: 'ok', latency_ms: 100, trace: EMPTY_TRACE })

  const wrapper = mount(RagLabPage)
  wrapper.findComponent(QuestionWorkbench).vm.$emit('submit', {
    query: '测试问题',
    templateId: null,
    rerankConfig: { provider: 'vllm', model: 'Qwen/Qwen3-Reranker-8B', top_n: 12, timeout_ms: 3000 }
  })
  await flushUi(wrapper)

  expect(runRagExperiment).toHaveBeenCalledWith({
    session_id: null,
    message: '测试问题',
    rerank_config: { provider: 'vllm', model: 'Qwen/Qwen3-Reranker-8B', top_n: 12, timeout_ms: 3000 }
  })
  expect(wrapper.get('[data-test="latest-submission"]').text()).toContain('vllm')
})
```

**Step 2: Run test to verify it fails**

Run: `cd frontend && npm run test -- src/tests/ragLabPage.spec.js -t "rerank config"`
Expected: FAIL, because page currently drops rerank config

**Step 3: Write minimal implementation**

In `RagLabPage.vue`:

- Add `rerankConfig` into `runRecord`, `runDraft`, and `latestSubmission` computed payload.
- Pass `rerank_config: runRecord.rerankConfig` to `runRagExperiment`.
- Add provider tag / summary area in result section.

**Step 4: Run test to verify it passes**

Run: `cd frontend && npm run test -- src/tests/ragLabPage.spec.js`
Expected: PASS

**Step 5: Commit**

```bash
git add frontend/src/pages/RagLabPage.vue frontend/src/tests/ragLabPage.spec.js
git commit -m "feat: persist and display rerank config in rag lab runs"
```

---

### Task 4: 更新 API 测试卡片配置并对齐聊天接口字段

**Files:**
- Modify: `frontend/src/config/api.js`
- Test: `frontend/src/tests/appNavigation.spec.js` (or add a focused config test)

**Step 1: Write the failing test**

```javascript
it('chat send_message endpoint exposes optional rerank fields', () => {
  const chatEndpoints = apiEndpoints.chat
  const send = chatEndpoints.find((item) => item.id === 'send_message')
  const names = send.fields.map((f) => f.name)

  expect(names).toContain('rerank_provider')
  expect(names).toContain('rerank_model')
  expect(names).toContain('rerank_top_n')
  expect(names).toContain('rerank_timeout_ms')
})
```

**Step 2: Run test to verify it fails**

Run: `cd frontend && npm run test -- src/tests/appNavigation.spec.js -t "rerank fields"`
Expected: FAIL due to missing fields

**Step 3: Write minimal implementation**

In `frontend/src/config/api.js` chat `send_message` fields append optional inputs for rerank advanced params.

**Step 4: Run test to verify it passes**

Run: `cd frontend && npm run test -- src/tests/appNavigation.spec.js`
Expected: PASS

**Step 5: Commit**

```bash
git add frontend/src/config/api.js frontend/src/tests/appNavigation.spec.js
git commit -m "feat: expose rerank advanced fields in chat api tester"
```

---

### Task 5: 更新开发文档并补充 provider 配置说明

**Files:**
- Modify: `frontend/README.md`

**Step 1: Write the failing doc expectation test (lightweight check, optional)**

Use a grep check to enforce key sections:

Run: `grep -n "Rerank Provider 开发配置" frontend/README.md`
Expected: no result before update

**Step 2: Update documentation**

Add section with:

- vLLM env sample
- SiliconFlow env sample
- Priority order: request-level config > request-level provider > env default
- RAG Lab usage steps for advanced panel

**Step 3: Verify docs section exists**

Run: `grep -n "Rerank Provider 开发配置" frontend/README.md`
Expected: line exists

**Step 4: Commit**

```bash
git add frontend/README.md
git commit -m "docs: add advanced rerank provider setup for rag lab"
```

---

### Task 6: 全量前端验证与收尾

**Files:**
- Modify: `frontend/src/tests/*` (only if failures need minimal fixes)

**Step 1: Run test and lint suite**

Run:

```bash
cd frontend
npm run test -- --run
npm run build
```

Expected: PASS

**Step 2: Run backend compatibility sanity tests (if API contract updated)**

Run:

```bash
uv run pytest tests/test_chat_debug.py tests/test_rag.py -q
```

Expected: PASS

**Step 3: If fixes needed, implement minimal patch and commit**

```bash
git add frontend app tests
git commit -m "chore: finalize rag lab advanced rerank integration"
```

If no fixes needed, skip commit and report clean verification.

---

## Notes

- Keep advanced panel default collapsed and non-blocking.
- Do not send empty optional fields to backend.
- Do not add provider auto-failover in frontend.
