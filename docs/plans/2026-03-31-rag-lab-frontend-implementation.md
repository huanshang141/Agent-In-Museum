# RAG Lab Frontend Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 新增一个贴近真实问答场景的“RAG 实验台”前端页面，用于验证 Phase 2 检索增强（dense/sparse/RRF/rerank）并解释命中变化。

**Architecture:** 在现有 `frontend/src/App.vue` 中保留 API Tester，并新增 `RagLabPage` 作为并行入口。页面采用双栏结构：左栏进行问答运行与回答展示，右栏展示检索链路阶段结果与排序变化；通过 `ragLabApi` 统一适配后端返回并做 trace 降级兼容。状态以 `runDraft + runResult + runHistory` 为核心，支持重跑对比。

**Tech Stack:** Vue 3 (`<script setup>`), Element Plus, Axios, Vitest, Vue Test Utils, Vite

---

### Task 1: Frontend 测试基础设施（Vitest）

**Files:**
- Modify: `frontend/package.json`
- Modify: `frontend/vite.config.js`
- Create: `frontend/src/tests/setup.js`
- Create: `frontend/src/tests/smoke.spec.js`

**Step 1: Write the failing test**

```js
import { describe, expect, it } from 'vitest'

describe('frontend test harness', () => {
  it('runs with vitest', () => {
    expect(true).toBe(true)
  })
})
```

**Step 2: Run test to verify it fails**

Run: `npm run test -- --run`
Expected: FAIL with `Missing script: "test"` or `vitest: command not found`

**Step 3: Write minimal implementation**

```json
{
  "scripts": {
    "test": "vitest"
  },
  "devDependencies": {
    "vitest": "^2.0.0",
    "@vue/test-utils": "^2.4.0",
    "jsdom": "^24.0.0"
  }
}
```

```js
// frontend/vite.config.js
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  test: {
    environment: 'jsdom',
    setupFiles: './src/tests/setup.js'
  }
})
```

**Step 4: Run test to verify it passes**

Run: `npm run test -- --run`
Expected: PASS

**Step 5: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/vite.config.js frontend/src/tests/setup.js frontend/src/tests/smoke.spec.js
git commit -m "test: add frontend vitest harness for rag lab"
```

---

### Task 2: RAG Lab API 适配层与数据契约

**Files:**
- Create: `frontend/src/services/ragLabApi.js`
- Create: `frontend/src/config/ragLabTemplates.js`
- Test: `frontend/src/tests/ragLabApi.spec.js`

**Step 1: Write the failing test**

```js
import { describe, expect, it } from 'vitest'
import { normalizeTraceResponse } from '../services/ragLabApi'

describe('normalizeTraceResponse', () => {
  it('returns empty stages when trace is missing', () => {
    const result = normalizeTraceResponse({ answer: 'ok' })
    expect(result.trace.dense).toEqual([])
    expect(result.trace.sparse).toEqual([])
  })
})
```

**Step 2: Run test to verify it fails**

Run: `npm run test -- --run frontend/src/tests/ragLabApi.spec.js`
Expected: FAIL with `Cannot find module '../services/ragLabApi'`

**Step 3: Write minimal implementation**

```js
// frontend/src/services/ragLabApi.js
import request from '../utils/request'

const EMPTY_TRACE = {
  dense: [],
  sparse: [],
  rrf: [],
  rerank: [],
  final_context: []
}

export function normalizeTraceResponse(payload) {
  const trace = payload?.trace || {}
  return {
    answer: payload?.answer || '',
    latency_ms: payload?.latency_ms || 0,
    trace: {
      dense: trace.dense || [],
      sparse: trace.sparse || [],
      rrf: trace.rrf || [],
      rerank: trace.rerank || [],
      final_context: trace.final_context || []
    }
  }
}

export async function runRagExperiment(data) {
  const payload = await request({ method: 'POST', url: '/api/v1/chat/ask-debug', data })
  return normalizeTraceResponse(payload)
}

export { EMPTY_TRACE }
```

**Step 4: Run test to verify it passes**

Run: `npm run test -- --run frontend/src/tests/ragLabApi.spec.js`
Expected: PASS

**Step 5: Commit**

```bash
git add frontend/src/services/ragLabApi.js frontend/src/config/ragLabTemplates.js frontend/src/tests/ragLabApi.spec.js
git commit -m "feat: add rag lab trace normalization service"
```

---

### Task 3: 新增 RAG 实验台页面入口与骨架

**Files:**
- Modify: `frontend/src/App.vue`
- Create: `frontend/src/pages/RagLabPage.vue`
- Test: `frontend/src/tests/appNavigation.spec.js`

**Step 1: Write the failing test**

```js
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import App from '../App.vue'

describe('App navigation', () => {
  it('renders rag lab entry', () => {
    const wrapper = mount(App)
    expect(wrapper.text()).toContain('RAG实验台')
  })
})
```

**Step 2: Run test to verify it fails**

Run: `npm run test -- --run frontend/src/tests/appNavigation.spec.js`
Expected: FAIL because entry does not exist

**Step 3: Write minimal implementation**

```vue
<!-- App.vue excerpt -->
<el-segmented v-model="activePage" :options="pageOptions" />
<ApiTesterPage v-if="activePage === 'api'" />
<RagLabPage v-else />
```

**Step 4: Run test to verify it passes**

Run: `npm run test -- --run frontend/src/tests/appNavigation.spec.js`
Expected: PASS

**Step 5: Commit**

```bash
git add frontend/src/App.vue frontend/src/pages/RagLabPage.vue frontend/src/tests/appNavigation.spec.js
git commit -m "feat: add rag lab page entry in frontend app"
```

---

### Task 4: Question Workbench 组件（真实提问流程）

**Files:**
- Create: `frontend/src/components/rag-lab/QuestionWorkbench.vue`
- Modify: `frontend/src/pages/RagLabPage.vue`
- Test: `frontend/src/tests/questionWorkbench.spec.js`

**Step 1: Write the failing test**

```js
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import QuestionWorkbench from '../components/rag-lab/QuestionWorkbench.vue'

describe('QuestionWorkbench', () => {
  it('emits submit with query payload', async () => {
    const wrapper = mount(QuestionWorkbench)
    await wrapper.find('textarea').setValue('四羊方尊有什么历史价值？')
    await wrapper.find('[data-test="submit-btn"]').trigger('click')
    expect(wrapper.emitted('submit')).toBeTruthy()
  })
})
```

**Step 2: Run test to verify it fails**

Run: `npm run test -- --run frontend/src/tests/questionWorkbench.spec.js`
Expected: FAIL with missing component

**Step 3: Write minimal implementation**

```vue
<!-- QuestionWorkbench.vue excerpt -->
<el-input v-model="query" type="textarea" :rows="4" />
<el-button data-test="submit-btn" @click="onSubmit">运行实验</el-button>
```

**Step 4: Run test to verify it passes**

Run: `npm run test -- --run frontend/src/tests/questionWorkbench.spec.js`
Expected: PASS

**Step 5: Commit**

```bash
git add frontend/src/components/rag-lab/QuestionWorkbench.vue frontend/src/pages/RagLabPage.vue frontend/src/tests/questionWorkbench.spec.js
git commit -m "feat: add rag lab question workbench"
```

---

### Task 5: Retrieval Trace Panel + Stage Result Table

**Files:**
- Create: `frontend/src/components/rag-lab/RetrievalTracePanel.vue`
- Create: `frontend/src/components/rag-lab/StageResultTable.vue`
- Modify: `frontend/src/pages/RagLabPage.vue`
- Test: `frontend/src/tests/retrievalTracePanel.spec.js`

**Step 1: Write the failing test**

```js
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import RetrievalTracePanel from '../components/rag-lab/RetrievalTracePanel.vue'

describe('RetrievalTracePanel', () => {
  it('shows stage titles', () => {
    const wrapper = mount(RetrievalTracePanel, { props: { trace: { dense: [], sparse: [], rrf: [], rerank: [], final_context: [] } } })
    expect(wrapper.text()).toContain('Dense')
    expect(wrapper.text()).toContain('Rerank')
  })
})
```

**Step 2: Run test to verify it fails**

Run: `npm run test -- --run frontend/src/tests/retrievalTracePanel.spec.js`
Expected: FAIL with missing component

**Step 3: Write minimal implementation**

```vue
<!-- RetrievalTracePanel.vue excerpt -->
<el-steps :active="activeStageIndex" finish-status="success">
  <el-step title="Dense" />
  <el-step title="Sparse" />
  <el-step title="RRF" />
  <el-step title="Rerank" />
  <el-step title="Final" />
</el-steps>
<StageResultTable :rows="currentRows" />
```

**Step 4: Run test to verify it passes**

Run: `npm run test -- --run frontend/src/tests/retrievalTracePanel.spec.js`
Expected: PASS

**Step 5: Commit**

```bash
git add frontend/src/components/rag-lab/RetrievalTracePanel.vue frontend/src/components/rag-lab/StageResultTable.vue frontend/src/pages/RagLabPage.vue frontend/src/tests/retrievalTracePanel.spec.js
git commit -m "feat: add retrieval trace panel for rag lab"
```

---

### Task 6: 运行历史与对比抽屉

**Files:**
- Create: `frontend/src/components/rag-lab/RunComparisonDrawer.vue`
- Modify: `frontend/src/pages/RagLabPage.vue`
- Test: `frontend/src/tests/runComparisonDrawer.spec.js`

**Step 1: Write the failing test**

```js
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import RunComparisonDrawer from '../components/rag-lab/RunComparisonDrawer.vue'

describe('RunComparisonDrawer', () => {
  it('renders two run columns', () => {
    const wrapper = mount(RunComparisonDrawer, {
      props: { visible: true, leftRun: { answer: 'A' }, rightRun: { answer: 'B' } }
    })
    expect(wrapper.text()).toContain('A')
    expect(wrapper.text()).toContain('B')
  })
})
```

**Step 2: Run test to verify it fails**

Run: `npm run test -- --run frontend/src/tests/runComparisonDrawer.spec.js`
Expected: FAIL with missing component

**Step 3: Write minimal implementation**

```vue
<!-- RunComparisonDrawer.vue excerpt -->
<el-drawer :model-value="visible" title="运行结果对比">
  <div class="compare-grid">
    <section>{{ leftRun?.answer }}</section>
    <section>{{ rightRun?.answer }}</section>
  </div>
</el-drawer>
```

**Step 4: Run test to verify it passes**

Run: `npm run test -- --run frontend/src/tests/runComparisonDrawer.spec.js`
Expected: PASS

**Step 5: Commit**

```bash
git add frontend/src/components/rag-lab/RunComparisonDrawer.vue frontend/src/pages/RagLabPage.vue frontend/src/tests/runComparisonDrawer.spec.js
git commit -m "feat: add rag lab run comparison drawer"
```

---

### Task 7: 真实场景打磨与最终联调验证

**Files:**
- Modify: `frontend/src/App.vue`
- Modify: `frontend/src/pages/RagLabPage.vue`
- Modify: `frontend/src/utils/request.js`
- Modify: `frontend/README.md`
- Test: `frontend/src/tests/ragLabPage.integration.spec.js`

**Step 1: Write the failing integration test**

```js
import { mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import RagLabPage from '../pages/RagLabPage.vue'

vi.mock('../services/ragLabApi', () => ({
  runRagExperiment: vi.fn().mockResolvedValue({
    answer: '四羊方尊是商代晚期青铜礼器。',
    latency_ms: 320,
    trace: { dense: [], sparse: [], rrf: [], rerank: [], final_context: [] }
  })
}))

describe('RagLabPage integration', () => {
  it('renders answer after submit', async () => {
    const wrapper = mount(RagLabPage)
    // simulate submit path
    expect(wrapper.text()).toContain('RAG实验台')
  })
})
```

**Step 2: Run test to verify it fails**

Run: `npm run test -- --run frontend/src/tests/ragLabPage.integration.spec.js`
Expected: FAIL due missing integrated behaviors

**Step 3: Write minimal implementation**

- 完成 `RagLabPage` 的状态联动：`runDraft`、`runResult`、`runHistory`
- 处理 trace 缺失降级 UI
- 优化移动端断点样式与阶段展示可读性
- 补充 README 中 RAG 实验台使用说明

**Step 4: Run verification suite**

Run:

```bash
npm run test -- --run
npm run build
```

Expected: all PASS

**Step 5: Commit**

```bash
git add frontend/src frontend/README.md
git commit -m "feat: complete rag lab frontend for phase2 validation"
```

---

## Implementation Notes

- 执行每个任务时，严格按 `@superpowers:test-driven-development` 做 Red-Green-Refactor。
- 本计划默认后端存在 `/api/v1/chat/ask-debug`。若暂未提供，`ragLabApi` 需在客户端做 graceful fallback 到 `/api/v1/chat/ask` 并提供 `trace unavailable` UI。
- 保持 `API Tester` 页面可用，避免把实验逻辑混入现有 `ApiTestCard` 通用组件。
