# Multi-Turn RAG Frontend Test Page Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Create a frontend test page for multi-turn RAG functionality with interactive chat mode and single query analysis mode, visualizing the full internal node trace.

**Architecture:** Single page `MultiTurnRagTestPage.vue` with tab switcher for two modes. Components in `multi-turn-rag/` directory. Reuses existing `request.js` utility and follows `RagLabPage.vue` patterns.

**Tech Stack:** Vue 3 Composition API, Element Plus, Axios

---

## Task 1: Create API Service for Multi-Turn RAG

**Files:**
- Create: `frontend/src/services/multiTurnRagApi.js`

**Step 1: Create the API service file**

```javascript
// frontend/src/services/multiTurnRagApi.js
import request from '../utils/request'

export const EMPTY_MULTI_TURN_TRACE = Object.freeze({
  attempts: [],
  final_answer: '',
  attempts_used: 0,
  final_relevance_score: 0.0
})

export function normalizeMultiTurnResponse(payload) {
  const trace = payload?.trace ?? []
  const attempts = Array.isArray(trace) ? trace : []

  return {
    session_id: payload?.session_id ?? null,
    answer: payload?.answer ?? '',
    attempts_used: payload?.attempts_used ?? 1,
    final_relevance_score: payload?.final_relevance_score ?? 0.0,
    trace: attempts.map((item) => ({
      attempt: item.attempt ?? 1,
      query: item.query ?? '',
      transform_type: item.transform_type ?? null,
      retrieved_count: item.retrieved_count ?? 0,
      relevance_score: item.relevance_score ?? 0.0,
      is_relevant: item.is_relevant ?? false,
      grade_reason: item.grade_reason ?? ''
    }))
  }
}

function normalizeRerankConfig(rerankConfig) {
  if (!rerankConfig || typeof rerankConfig !== 'object') {
    return {}
  }

  const provider = String(rerankConfig.provider ?? '').trim()
  const model = String(rerankConfig.model ?? '').trim()
  const topN = Number(rerankConfig.top_n)

  const normalized = {}

  if (provider && provider !== 'auto') {
    normalized.rerank_provider = provider
  }
  if (model) {
    normalized.rerank_model = model
  }
  if (Number.isFinite(topN) && topN > 0) {
    normalized.rerank_top_n = Math.trunc(topN)
  }

  return normalized
}

export async function fetchChatSessions() {
  return request({
    method: 'GET',
    url: '/api/v1/chat/sessions'
  })
}

export async function createChatSession(data = {}) {
  return request({
    method: 'POST',
    url: '/api/v1/chat/sessions',
    data
  })
}

export async function fetchSessionMessages(sessionId, limit = 20) {
  return request({
    method: 'GET',
    url: `/api/v1/chat/sessions/${sessionId}/messages`,
    params: { limit }
  })
}

export async function runMultiTurnRag(data) {
  const sessionId = String(data?.session_id ?? '').trim()
  const message = String(data?.message ?? '').trim()

  if (!sessionId) {
    throw new Error('session_id is required')
  }
  if (!message) {
    throw new Error('message is required')
  }

  const rerankPayload = normalizeRerankConfig(data?.rerank_config)
  const maxAttempts = Number(data?.max_attempts)
  const payload = {
    session_id: sessionId,
    message,
    max_attempts: Number.isFinite(maxAttempts) && maxAttempts > 0 ? Math.trunc(maxAttempts) : 2,
    ...rerankPayload
  }

  const responsePayload = await request({
    method: 'POST',
    url: '/api/v1/multi-turn-chat/ask',
    data: payload,
    timeout: 90000
  })

  return normalizeMultiTurnResponse(responsePayload)
}
```

**Step 2: Verify API service imports correctly**

Run: `cd frontend && npm run build 2>&1 | head -20`
Expected: No import errors

**Step 3: Commit**

```bash
git add frontend/src/services/multiTurnRagApi.js
git commit -m "feat: add multiTurnRagApi service for multi-turn RAG endpoint"
```

---

## Task 2: Create Configuration File

**Files:**
- Create: `frontend/src/config/multiTurnRagConfig.js`

**Step 1: Create the configuration file**

```javascript
// frontend/src/config/multiTurnRagConfig.js
export const MULTI_TURN_RAG_TEMPLATES = [
  {
    id: 'simple-fact',
    label: '简单事实查询',
    query: '故宫的占地面积是多少？'
  },
  {
    id: 'ambiguous',
    label: '模糊查询（触发多轮）',
    query: '那件青铜器有什么特点？'
  },
  {
    id: 'follow-up',
    label: '追问式（需上下文）',
    query: '它是什么时候发现的？'
  }
]

export const RERANK_PROVIDER_OPTIONS = ['auto', 'heuristic', 'vllm', 'siliconflow', 'noop']

export const NODE_TYPES = {
  REWRITE: {
    key: 'rewrite',
    label: 'REWRITE',
    icon: '📝',
    color: '#3b82f6'
  },
  RETRIEVE: {
    key: 'retrieve',
    label: 'RETRIEVE',
    icon: '🔍',
    color: '#8b5cf6'
  },
  GRADE: {
    key: 'grade',
    label: 'GRADE',
    icon: '⚖️',
    color: '#10b981'
  },
  TRANSFORM: {
    key: 'transform',
    label: 'TRANSFORM',
    icon: '🔄',
    color: '#f59e0b'
  },
  GENERATE: {
    key: 'generate',
    label: 'GENERATE',
    icon: '✨',
    color: '#14b8a6'
  }
}

export const TRANSFORM_TYPES = {
  stepback: { label: 'Stepback', description: '抽象化问题' },
  hyde: { label: 'HyDE', description: '假设文档' },
  multi_query: { label: 'Multi-Query', description: '多角度分解' }
}

export const DEFAULT_MAX_ATTEMPTS = 2
export const DEFAULT_RERANK_PROVIDER = 'auto'
```

**Step 2: Verify config imports correctly**

Run: `cd frontend && npm run build 2>&1 | head -20`
Expected: No import errors

**Step 3: Commit**

```bash
git add frontend/src/config/multiTurnRagConfig.js
git commit -m "feat: add multiTurnRagConfig with templates and constants"
```

---

## Task 3: Create SessionSelector Component

**Files:**
- Create: `frontend/src/components/multi-turn-rag/SessionSelector.vue`

**Step 1: Create the SessionSelector component**

```vue
<!-- frontend/src/components/multi-turn-rag/SessionSelector.vue -->
<template>
  <section class="session-selector">
    <header>
      <h4>会话选择</h4>
    </header>

    <div v-if="loading" class="loading-state">
      <el-icon class="is-loading"><Loading /></el-icon>
      <span>加载会话列表...</span>
    </div>

    <div v-else-if="sessions.length === 0" class="empty-state">
      <p>暂无可用会话</p>
      <el-button type="primary" size="small" @click="handleCreate">
        创建测试会话
      </el-button>
    </div>

    <div v-else class="selector-content">
      <el-select
        v-model="selectedSessionId"
        placeholder="选择现有会话"
        clearable
        filterable
        data-test="session-select"
        @change="onSessionChange"
      >
        <el-option
          v-for="session in sessions"
          :key="session.id"
          :label="formatSessionLabel(session)"
          :value="session.id"
        />
      </el-select>

      <el-button
        type="default"
        size="small"
        data-test="create-session-btn"
        @click="handleCreate"
      >
        新建
      </el-button>
    </div>

    <el-dialog
      v-model="createDialogVisible"
      title="创建测试会话"
      width="400px"
    >
      <el-form label-width="80px">
        <el-form-item label="标题">
          <el-input v-model="newSessionTitle" placeholder="可选：会话标题" />
        </el-form-item>
        <el-form-item label="展品ID">
          <el-input v-model="newSessionExhibitId" placeholder="可选：关联展品" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="confirmCreate">
          创建
        </el-button>
      </template>
    </el-dialog>
  </section>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Loading } from '@element-plus/icons-vue'
import { fetchChatSessions, createChatSession } from '../../services/multiTurnRagApi'

const props = defineProps({
  modelValue: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['update:modelValue'])

const loading = ref(false)
const sessions = ref([])
const selectedSessionId = ref(props.modelValue)
const createDialogVisible = ref(false)
const newSessionTitle = ref('')
const newSessionExhibitId = ref('')
const creating = ref(false)

function formatSessionLabel(session) {
  const title = session.title || '无标题会话'
  const date = session.created_at ? new Date(session.created_at).toLocaleDateString('zh-CN') : ''
  return `${title} ${date ? `(${date})` : ''}`
}

function onSessionChange(sessionId) {
  emit('update:modelValue', sessionId || '')
}

async function loadSessions() {
  loading.value = true
  try {
    const result = await fetchChatSessions()
    sessions.value = Array.isArray(result) ? result : []
  } catch (error) {
    console.error('Failed to load sessions:', error)
    sessions.value = []
  } finally {
    loading.value = false
  }
}

function handleCreate() {
  newSessionTitle.value = ''
  newSessionExhibitId.value = ''
  createDialogVisible.value = true
}

async function confirmCreate() {
  creating.value = true
  try {
    const data = {}
    if (newSessionTitle.value.trim()) {
      data.title = newSessionTitle.value.trim()
    }
    if (newSessionExhibitId.value.trim()) {
      data.exhibit_id = newSessionExhibitId.value.trim()
    }

    const newSession = await createChatSession(data)
    createDialogVisible.value = false

    await loadSessions()

    if (newSession?.id) {
      selectedSessionId.value = newSession.id
      emit('update:modelValue', newSession.id)
    }

    ElMessage.success('会话创建成功')
  } catch (error) {
    console.error('Failed to create session:', error)
    ElMessage.error('创建会话失败')
  } finally {
    creating.value = false
  }
}

onMounted(() => {
  loadSessions()
})
</script>

<style scoped>
.session-selector {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  background: #fff;
  padding: 12px;
}

header h4 {
  margin: 0 0 10px;
  font-size: 14px;
  color: #303133;
}

.loading-state,
.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 20px;
  color: #909399;
}

.selector-content {
  display: flex;
  gap: 8px;
}

.selector-content .el-select {
  flex: 1;
}
</style>
```

**Step 2: Verify component compiles**

Run: `cd frontend && npm run build 2>&1 | head -20`
Expected: No errors

**Step 3: Commit**

```bash
git add frontend/src/components/multi-turn-rag/SessionSelector.vue
git commit -m "feat: add SessionSelector component for session management"
```

---

## Task 4: Create NodeTraceCard Component

**Files:**
- Create: `frontend/src/components/multi-turn-rag/NodeTraceCard.vue`

**Step 1: Create the NodeTraceCard component**

```vue
<!-- frontend/src/components/multi-turn-rag/NodeTraceCard.vue -->
<template>
  <div
    class="node-trace-card"
    :class="[`node-type-${nodeType}`, { expanded, failed: isFailed }]"
    @click="toggleExpand"
  >
    <div class="card-header">
      <span class="node-icon">{{ nodeConfig.icon }}</span>
      <span class="node-label">{{ nodeConfig.label }}</span>
      <span v-if="nodeType === 'retrieve'" class="node-meta">
        · {{ docCount }} docs
      </span>
      <span v-if="nodeType === 'grade'" class="node-meta">
        · {{ relevanceIcon }} {{ relevanceScore.toFixed(2) }}
      </span>
      <el-icon v-if="hasDetails" class="expand-icon">
        <ArrowDown v-if="!expanded" />
        <ArrowUp v-else />
      </el-icon>
    </div>

    <div v-if="expanded && hasDetails" class="card-details">
      <div v-if="nodeType === 'rewrite' || nodeType === 'transform'" class="detail-item">
        <span class="detail-label">查询:</span>
        <span class="detail-value">{{ queryText }}</span>
      </div>
      <div v-if="nodeType === 'transform' && transformType" class="detail-item">
        <span class="detail-label">策略:</span>
        <span class="detail-value">{{ transformTypeLabel }}</span>
      </div>
      <div v-if="nodeType === 'grade'" class="detail-item">
        <span class="detail-label">相关性:</span>
        <span class="detail-value" :class="{ relevant: isRelevant, 'not-relevant': !isRelevant }">
          {{ isRelevant ? '相关' : '不相关' }}
        </span>
      </div>
      <div v-if="nodeType === 'grade' && gradeReason" class="detail-item">
        <span class="detail-label">理由:</span>
        <span class="detail-value">{{ gradeReason }}</span>
      </div>
      <div v-if="nodeType === 'generate'" class="detail-item">
        <span class="detail-label">回答:</span>
        <span class="detail-value answer-preview">{{ answerPreview }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { ArrowDown, ArrowUp } from '@element-plus/icons-vue'
import { NODE_TYPES, TRANSFORM_TYPES } from '../../config/multiTurnRagConfig'

const props = defineProps({
  nodeType: {
    type: String,
    required: true,
    validator: (value) => Object.keys(NODE_TYPES).includes(value.toUpperCase())
  },
  queryText: {
    type: String,
    default: ''
  },
  docCount: {
    type: Number,
    default: 0
  },
  relevanceScore: {
    type: Number,
    default: 0.0
  },
  isRelevant: {
    type: Boolean,
    default: false
  },
  gradeReason: {
    type: String,
    default: ''
  },
  transformType: {
    type: String,
    default: ''
  },
  answerText: {
    type: String,
    default: ''
  }
})

const expanded = ref(false)

const nodeConfig = computed(() => {
  return NODE_TYPES[props.nodeType.toUpperCase()] || NODE_TYPES.RETRIEVE
})

const relevanceIcon = computed(() => {
  return props.isRelevant ? '✅' : '❌'
})

const isFailed = computed(() => {
  return props.nodeType === 'grade' && !props.isRelevant
})

const hasDetails = computed(() => {
  if (props.nodeType === 'rewrite' || props.nodeType === 'transform') {
    return props.queryText.length > 0
  }
  if (props.nodeType === 'grade') {
    return props.gradeReason.length > 0
  }
  if (props.nodeType === 'generate') {
    return props.answerText.length > 0
  }
  return false
})

const transformTypeLabel = computed(() => {
  const config = TRANSFORM_TYPES[props.transformType]
  return config ? `${config.label} - ${config.description}` : props.transformType
})

const answerPreview = computed(() => {
  if (props.answerText.length <= 150) {
    return props.answerText
  }
  return props.answerText.slice(0, 150) + '...'
})

function toggleExpand() {
  if (hasDetails.value) {
    expanded.value = !expanded.value
  }
}
</script>

<style scoped>
.node-trace-card {
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  background: #fff;
  padding: 8px 12px;
  cursor: pointer;
  transition: all 0.2s;
}

.node-trace-card:hover {
  border-color: #409eff;
}

.node-trace-card.failed {
  border-color: #f56c6c;
  background: #fef0f0;
}

.node-trace-card.expanded {
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

.card-header {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
}

.node-icon {
  font-size: 14px;
}

.node-label {
  font-weight: 500;
  color: #303133;
}

.node-meta {
  color: #606266;
}

.expand-icon {
  margin-left: auto;
  font-size: 12px;
  color: #909399;
}

.card-details {
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid #ebeef5;
}

.detail-item {
  display: flex;
  gap: 8px;
  margin-bottom: 4px;
  font-size: 12px;
}

.detail-item:last-child {
  margin-bottom: 0;
}

.detail-label {
  color: #909399;
  flex-shrink: 0;
}

.detail-value {
  color: #606266;
  word-break: break-word;
}

.detail-value.relevant {
  color: #67c23a;
}

.detail-value.not-relevant {
  color: #f56c6c;
}

.answer-preview {
  display: block;
  line-height: 1.5;
}
</style>
```

**Step 2: Verify component compiles**

Run: `cd frontend && npm run build 2>&1 | head -20`
Expected: No errors

**Step 3: Commit**

```bash
git add frontend/src/components/multi-turn-rag/NodeTraceCard.vue
git commit -m "feat: add NodeTraceCard component for trace node display"
```

---

## Task 5: Create TransformBadge Component

**Files:**
- Create: `frontend/src/components/multi-turn-rag/TransformBadge.vue`

**Step 1: Create the TransformBadge component**

```vue
<!-- frontend/src/components/multi-turn-rag/TransformBadge.vue -->
<template>
  <div v-if="transformType" class="transform-badge">
    <div class="connector-line"></div>
    <div class="badge-content">
      <span class="transform-icon">🔄</span>
      <span class="transform-label">TRANSFORM: {{ transformLabel }}</span>
      <span v-if="newQuery" class="new-query">{{ truncateQuery(newQuery) }}</span>
    </div>
    <div class="connector-line"></div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { TRANSFORM_TYPES } from '../../config/multiTurnRagConfig'

const props = defineProps({
  transformType: {
    type: String,
    default: ''
  },
  newQuery: {
    type: String,
    default: ''
  }
})

const transformLabel = computed(() => {
  const config = TRANSFORM_TYPES[props.transformType]
  return config ? config.label : props.transformType
})

function truncateQuery(query) {
  if (!query) return ''
  if (query.length <= 40) return query
  return query.slice(0, 40) + '...'
}
</script>

<style scoped>
.transform-badge {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 8px 0;
}

.connector-line {
  width: 2px;
  height: 12px;
  background: #f59e0b;
}

.badge-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 8px 16px;
  background: #fffbeb;
  border: 1px solid #fcd34d;
  border-radius: 6px;
  font-size: 12px;
}

.transform-icon {
  font-size: 14px;
}

.transform-label {
  color: #92400e;
  font-weight: 500;
}

.new-query {
  color: #78716c;
  font-size: 11px;
  max-width: 200px;
  text-align: center;
}
</style>
```

**Step 2: Verify component compiles**

Run: `cd frontend && npm run build 2>&1 | head -20`
Expected: No errors

**Step 3: Commit**

```bash
git add frontend/src/components/multi-turn-rag/TransformBadge.vue
git commit -m "feat: add TransformBadge component for transform display"
```

---

## Task 6: Create AttemptGroup Component

**Files:**
- Create: `frontend/src/components/multi-turn-rag/AttemptGroup.vue`

**Step 1: Create the AttemptGroup component**

```vue
<!-- frontend/src/components/multi-turn-rag/AttemptGroup.vue -->
<template>
  <div class="attempt-group" :class="{ failed: !isRelevant }">
    <div class="attempt-header" @click="toggleExpand">
      <span class="attempt-icon">{{ isRelevant ? '✅' : '❌' }}</span>
      <span class="attempt-label">Attempt {{ attemptNumber }}</span>
      <span class="attempt-score">Relevance: {{ relevanceScore.toFixed(2) }}</span>
      <el-icon class="expand-icon">
        <ArrowDown v-if="!expanded" />
        <ArrowUp v-else />
      </el-icon>
    </div>

    <div v-show="expanded" class="attempt-nodes">
      <NodeTraceCard
        v-if="showRewrite"
        node-type="rewrite"
        :query-text="query"
      />

      <NodeTraceCard
        node-type="retrieve"
        :doc-count="retrievedCount"
      />

      <NodeTraceCard
        node-type="grade"
        :relevance-score="relevanceScore"
        :is-relevant="isRelevant"
        :grade-reason="gradeReason"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { ArrowDown, ArrowUp } from '@element-plus/icons-vue'
import NodeTraceCard from './NodeTraceCard.vue'

const props = defineProps({
  attemptNumber: {
    type: Number,
    required: true
  },
  query: {
    type: String,
    default: ''
  },
  retrievedCount: {
    type: Number,
    default: 0
  },
  relevanceScore: {
    type: Number,
    default: 0.0
  },
  isRelevant: {
    type: Boolean,
    default: false
  },
  gradeReason: {
    type: String,
    default: ''
  },
  transformType: {
    type: String,
    default: null
  },
  showRewrite: {
    type: Boolean,
    default: true
  }
})

const expanded = ref(true)

function toggleExpand() {
  expanded.value = !expanded.value
}
</script>

<style scoped>
.attempt-group {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  background: #fff;
  overflow: hidden;
}

.attempt-group.failed {
  border-color: #f56c6c;
}

.attempt-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  background: #f5f7fa;
  cursor: pointer;
  font-size: 13px;
}

.attempt-group.failed .attempt-header {
  background: #fef0f0;
}

.attempt-icon {
  font-size: 14px;
}

.attempt-label {
  font-weight: 500;
  color: #303133;
}

.attempt-score {
  margin-left: auto;
  color: #606266;
}

.expand-icon {
  font-size: 12px;
  color: #909399;
}

.attempt-nodes {
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
</style>
```

**Step 2: Verify component compiles**

Run: `cd frontend && npm run build 2>&1 | head -20`
Expected: No errors

**Step 3: Commit**

```bash
git add frontend/src/components/multi-turn-rag/AttemptGroup.vue
git commit -m "feat: add AttemptGroup component for attempt grouping"
```

---

## Task 7: Create TraceTimeline Component

**Files:**
- Create: `frontend/src/components/multi-turn-rag/TraceTimeline.vue`

**Step 1: Create the TraceTimeline component**

```vue
<!-- frontend/src/components/multi-turn-rag/TraceTimeline.vue -->
<template>
  <section class="trace-timeline">
    <header>
      <h4>检索链路追踪</h4>
      <p v-if="attemptsUsed > 0" class="attempts-summary">
        共 {{ attemptsUsed }} 次尝试 · 最终相关性: {{ finalRelevanceScore.toFixed(2) }}
      </p>
    </header>

    <div v-if="loading" class="loading-state">
      <el-icon class="is-loading"><Loading /></el-icon>
      <span>处理中...</span>
    </div>

    <div v-else-if="trace.length === 0" class="empty-state">
      <p>提交问题后将显示检索链路</p>
    </div>

    <div v-else class="timeline-content">
      <template v-for="(item, index) in trace" :key="item.attempt">
        <AttemptGroup
          :attempt-number="item.attempt"
          :query="item.query"
          :retrieved-count="item.retrieved_count"
          :relevance-score="item.relevance_score"
          :is-relevant="item.is_relevant"
          :grade-reason="item.grade_reason"
          :transform-type="item.transform_type"
          :show-rewrite="index === 0"
        />

        <TransformBadge
          v-if="shouldShowTransform(index)"
          :transform-type="trace[index].transform_type"
          :new-query="trace[index + 1]?.query || ''"
        />
      </template>

      <div v-if="finalAnswer" class="generate-node">
        <div class="connector-line"></div>
        <NodeTraceCard
          node-type="generate"
          :answer-text="finalAnswer"
        />
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed } from 'vue'
import { Loading } from '@element-plus/icons-vue'
import AttemptGroup from './AttemptGroup.vue'
import TransformBadge from './TransformBadge.vue'
import NodeTraceCard from './NodeTraceCard.vue'

const props = defineProps({
  trace: {
    type: Array,
    default: () => []
  },
  finalAnswer: {
    type: String,
    default: ''
  },
  attemptsUsed: {
    type: Number,
    default: 0
  },
  finalRelevanceScore: {
    type: Number,
    default: 0.0
  },
  loading: {
    type: Boolean,
    default: false
  }
})

function shouldShowTransform(index) {
  if (index >= props.trace.length - 1) return false
  const current = props.trace[index]
  const next = props.trace[index + 1]
  return !current.is_relevant && next && next.transform_type
}
</script>

<style scoped>
.trace-timeline {
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  background: #fff;
  padding: 16px;
}

header h4 {
  margin: 0;
  font-size: 16px;
  color: #303133;
}

header p {
  margin: 4px 0 0;
  font-size: 13px;
  color: #606266;
}

.attempts-summary {
  font-weight: 500;
}

.loading-state,
.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 40px 20px;
  color: #909399;
}

.timeline-content {
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.connector-line {
  width: 2px;
  height: 16px;
  background: #14b8a6;
  margin: 0 auto;
}

.generate-node {
  display: flex;
  flex-direction: column;
  align-items: center;
}
</style>
```

**Step 2: Verify component compiles**

Run: `cd frontend && npm run build 2>&1 | head -20`
Expected: No errors

**Step 3: Commit**

```bash
git add frontend/src/components/multi-turn-rag/TraceTimeline.vue
git commit -m "feat: add TraceTimeline component for full trace visualization"
```

---

## Task 8: Create ChatInterface Component

**Files:**
- Create: `frontend/src/components/multi-turn-rag/ChatInterface.vue`

**Step 1: Create the ChatInterface component**

```vue
<!-- frontend/src/components/multi-turn-rag/ChatInterface.vue -->
<template>
  <section class="chat-interface">
    <header>
      <h4>对话界面</h4>
    </header>

    <div class="chat-history" ref="historyContainer">
      <div
        v-for="msg in messages"
        :key="msg.id"
        class="chat-message"
        :class="msg.role"
      >
        <span class="message-icon">{{ msg.role === 'user' ? '👤' : '🤖' }}</span>
        <div class="message-content">{{ msg.content }}</div>
      </div>
      <div v-if="messages.length === 0" class="no-messages">
        开始对话吧！输入您的问题。
      </div>
    </div>

    <div class="chat-input">
      <el-input
        v-model="inputMessage"
        type="textarea"
        :rows="3"
        resize="none"
        placeholder="输入您的问题..."
        :disabled="sending"
        @keydown.enter.ctrl="handleSend"
      />

      <details class="config-panel">
        <summary>配置选项</summary>
        <div class="config-grid">
          <el-select v-model="rerankProvider" placeholder="Rerank Provider">
            <el-option
              v-for="option in rerankProviderOptions"
              :key="option"
              :label="option"
              :value="option"
            />
          </el-select>

          <el-input v-model="rerankModel" placeholder="可选：Rerank 模型" />

          <el-input-number
            v-model="maxAttempts"
            :min="1"
            :max="5"
            controls-position="right"
            placeholder="最大尝试次数"
          />
        </div>
      </details>

      <div class="actions">
        <el-button
          type="primary"
          :disabled="!canSend"
          :loading="sending"
          @click="handleSend"
        >
          发送
        </el-button>
      </div>
    </div>
  </section>
</template>

<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import { RERANK_PROVIDER_OPTIONS, DEFAULT_MAX_ATTEMPTS, DEFAULT_RERANK_PROVIDER } from '../../config/multiTurnRagConfig'

const props = defineProps({
  sessionId: {
    type: String,
    default: ''
  },
  history: {
    type: Array,
    default: () => []
  }
})

const emit = defineEmits(['send'])

const historyContainer = ref(null)
const inputMessage = ref('')
const sending = ref(false)
const rerankProvider = ref(DEFAULT_RERANK_PROVIDER)
const rerankModel = ref('')
const maxAttempts = ref(DEFAULT_MAX_ATTEMPTS)
const rerankProviderOptions = RERANK_PROVIDER_OPTIONS

const messages = computed(() => props.history)

const canSend = computed(() => {
  return inputMessage.value.trim().length > 0 && !sending.value && props.sessionId
})

watch(() => props.history, () => {
  nextTick(() => {
    if (historyContainer.value) {
      historyContainer.value.scrollTop = historyContainer.value.scrollHeight
    }
  })
}, { deep: true })

async function handleSend() {
  const message = inputMessage.value.trim()
  if (!message || !canSend.value) return

  sending.value = true

  const rerankConfig = {
    provider: rerankProvider.value,
    model: rerankModel.value.trim() || null
  }

  emit('send', {
    message,
    max_attempts: maxAttempts.value,
    rerank_config: rerankConfig
  })

  inputMessage.value = ''
  sending.value = false
}
</script>

<style scoped>
.chat-interface {
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  background: #fff;
  padding: 16px;
  display: flex;
  flex-direction: column;
  height: 100%;
}

header h4 {
  margin: 0;
  font-size: 16px;
  color: #303133;
}

.chat-history {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
  margin: 12px 0;
  background: #fafafa;
  border-radius: 8px;
  min-height: 200px;
  max-height: 400px;
}

.chat-message {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}

.chat-message:last-child {
  margin-bottom: 0;
}

.message-icon {
  font-size: 16px;
  flex-shrink: 0;
}

.message-content {
  background: #fff;
  padding: 8px 12px;
  border-radius: 8px;
  font-size: 13px;
  line-height: 1.5;
  word-break: break-word;
}

.chat-message.user .message-content {
  background: #ecf5ff;
}

.no-messages {
  color: #909399;
  font-size: 13px;
  text-align: center;
  padding: 40px 0;
}

.chat-input {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.config-panel {
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 8px;
  font-size: 13px;
}

.config-panel summary {
  cursor: pointer;
  color: #606266;
}

.config-grid {
  margin-top: 10px;
  display: grid;
  gap: 10px;
}

.actions {
  display: flex;
  justify-content: flex-end;
}
</style>
```

**Step 2: Verify component compiles**

Run: `cd frontend && npm run build 2>&1 | head -20`
Expected: No errors

**Step 3: Commit**

```bash
git add frontend/src/components/multi-turn-rag/ChatInterface.vue
git commit -m "feat: add ChatInterface component for interactive chat mode"
```

---

## Task 9: Create SingleQueryPanel Component

**Files:**
- Create: `frontend/src/components/multi-turn-rag/SingleQueryPanel.vue`

**Step 1: Create the SingleQueryPanel component**

```vue
<!-- frontend/src/components/multi-turn-rag/SingleQueryPanel.vue -->
<template>
  <section class="single-query-panel">
    <header>
      <h4>单次查询分析</h4>
    </header>

    <div class="query-input">
      <el-select
        v-model="selectedTemplateId"
        clearable
        placeholder="可选：套用问题模板"
        @change="onTemplateChange"
      >
        <el-option
          v-for="template in templates"
          :key="template.id"
          :label="template.label"
          :value="template.id"
        />
      </el-select>

      <el-input
        v-model="query"
        type="textarea"
        :rows="4"
        resize="vertical"
        placeholder="输入测试问题..."
      />
    </div>

    <details class="config-panel">
      <summary>配置选项</summary>
      <div class="config-grid">
        <el-form-item label="最大尝试次数">
          <el-input-number
            v-model="maxAttempts"
            :min="1"
            :max="5"
            controls-position="right"
          />
        </el-form-item>

        <el-form-item label="Rerank Provider">
          <el-select v-model="rerankProvider">
            <el-option
              v-for="option in rerankProviderOptions"
              :key="option"
              :label="option"
              :value="option"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="Rerank 模型">
          <el-input v-model="rerankModel" placeholder="可选" />
        </el-form-item>
      </div>
    </details>

    <div class="actions">
      <el-button
        type="primary"
        :disabled="!canSubmit"
        :loading="sending"
        @click="handleSubmit"
      >
        运行分析
      </el-button>
    </div>
  </section>
</template>

<script setup>
import { ref, computed } from 'vue'
import { MULTI_TURN_RAG_TEMPLATES, RERANK_PROVIDER_OPTIONS, DEFAULT_MAX_ATTEMPTS, DEFAULT_RERANK_PROVIDER } from '../../config/multiTurnRagConfig'

const props = defineProps({
  sessionId: {
    type: String,
    default: ''
  },
  templates: {
    type: Array,
    default: () => MULTI_TURN_RAG_TEMPLATES
  }
})

const emit = defineEmits(['submit'])

const query = ref('')
const selectedTemplateId = ref('')
const maxAttempts = ref(DEFAULT_MAX_ATTEMPTS)
const rerankProvider = ref(DEFAULT_RERANK_PROVIDER)
const rerankModel = ref('')
const sending = ref(false)
const rerankProviderOptions = RERANK_PROVIDER_OPTIONS

const canSubmit = computed(() => {
  return query.value.trim().length > 0 && props.sessionId
})

function onTemplateChange(templateId) {
  const selected = props.templates.find((t) => t.id === templateId)
  if (selected) {
    query.value = selected.query
  }
}

async function handleSubmit() {
  const message = query.value.trim()
  if (!message || !canSubmit.value) return

  sending.value = true

  const rerankConfig = {
    provider: rerankProvider.value,
    model: rerankModel.value.trim() || null
  }

  emit('submit', {
    message,
    max_attempts: maxAttempts.value,
    rerank_config: rerankConfig
  })

  sending.value = false
}
</script>

<style scoped>
.single-query-panel {
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  background: #fff;
  padding: 16px;
}

header h4 {
  margin: 0 0 12px;
  font-size: 16px;
  color: #303133;
}

.query-input {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.config-panel {
  margin-top: 12px;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 8px;
  font-size: 13px;
}

.config-panel summary {
  cursor: pointer;
  color: #606266;
}

.config-grid {
  margin-top: 10px;
  display: grid;
  gap: 12px;
}

.config-grid .el-form-item {
  margin-bottom: 0;
}

.actions {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
}
</style>
```

**Step 2: Verify component compiles**

Run: `cd frontend && npm run build 2>&1 | head -20`
Expected: No errors

**Step 3: Commit**

```bash
git add frontend/src/components/multi-turn-rag/SingleQueryPanel.vue
git commit -m "feat: add SingleQueryPanel component for single query analysis mode"
```

---

## Task 10: Create MultiTurnRagTestPage Component

**Files:**
- Create: `frontend/src/pages/MultiTurnRagTestPage.vue`

**Step 1: Create the main page component**

```vue
<!-- frontend/src/pages/MultiTurnRagTestPage.vue -->
<template>
  <section class="multi-turn-rag-test-page">
    <h2>Multi-Turn RAG 测试台</h2>
    <p>测试多轮检索增强生成功能，可视化完整检索链路。</p>

    <el-tabs v-model="activeTab" class="mode-tabs">
      <el-tab-pane label="交互对话" name="chat">
        <div class="layout-grid">
          <div class="left-column">
            <SessionSelector v-model="sessionId" />
            <ChatInterface
              :session-id="sessionId"
              :history="chatHistory"
              @send="handleChatSend"
            />
          </div>
          <div class="right-column">
            <TraceTimeline
              :trace="currentTrace"
              :final-answer="currentAnswer"
              :attempts-used="attemptsUsed"
              :final-relevance-score="finalRelevanceScore"
              :loading="loading"
            />
          </div>
        </div>
      </el-tab-pane>

      <el-tab-pane label="单次分析" name="analysis">
        <div class="layout-grid">
          <div class="left-column">
            <SessionSelector v-model="sessionId" />
            <SingleQueryPanel
              :session-id="sessionId"
              @submit="handleAnalysisSubmit"
            />
          </div>
          <div class="right-column">
            <TraceTimeline
              :trace="currentTrace"
              :final-answer="currentAnswer"
              :attempts-used="attemptsUsed"
              :final-relevance-score="finalRelevanceScore"
              :loading="loading"
            />
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>

    <section class="result-panel">
      <h3>结果摘要</h3>
      <div v-if="error" class="error-state">
        <el-alert :title="error" type="error" show-icon :closable="false" />
      </div>
      <div v-else-if="currentAnswer" class="result-content">
        <p class="answer-text">{{ currentAnswer }}</p>
        <div class="result-meta">
          <span>尝试次数: {{ attemptsUsed }}</span>
          <span>相关性分数: {{ finalRelevanceScore.toFixed(2) }}</span>
        </div>
      </div>
      <p v-else class="empty-hint">提交问题后显示结果</p>
    </section>
  </section>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import SessionSelector from '../components/multi-turn-rag/SessionSelector.vue'
import ChatInterface from '../components/multi-turn-rag/ChatInterface.vue'
import SingleQueryPanel from '../components/multi-turn-rag/SingleQueryPanel.vue'
import TraceTimeline from '../components/multi-turn-rag/TraceTimeline.vue'
import { runMultiTurnRag, fetchSessionMessages } from '../services/multiTurnRagApi'

const activeTab = ref('chat')
const sessionId = ref('')
const chatHistory = ref([])
const currentTrace = ref([])
const currentAnswer = ref('')
const attemptsUsed = ref(0)
const finalRelevanceScore = ref(0.0)
const loading = ref(false)
const error = ref('')

async function loadChatHistory() {
  if (!sessionId.value) {
    chatHistory.value = []
    return
  }

  try {
    const messages = await fetchSessionMessages(sessionId.value)
    chatHistory.value = (Array.isArray(messages) ? messages : []).map((msg) => ({
      id: msg.id || `${msg.role}-${msg.created_at}`,
      role: msg.role,
      content: msg.content
    }))
  } catch (e) {
    console.error('Failed to load chat history:', e)
    chatHistory.value = []
  }
}

async function handleChatSend(payload) {
  await processRequest(payload)
}

async function handleAnalysisSubmit(payload) {
  await processRequest(payload)
}

async function processRequest(payload) {
  if (!sessionId.value) {
    ElMessage.warning('请先选择或创建会话')
    return
  }

  loading.value = true
  error.value = ''
  currentTrace.value = []
  currentAnswer.value = ''

  try {
    const result = await runMultiTurnRag({
      session_id: sessionId.value,
      message: payload.message,
      max_attempts: payload.max_attempts,
      rerank_config: payload.rerank_config
    })

    currentTrace.value = result.trace
    currentAnswer.value = result.answer
    attemptsUsed.value = result.attempts_used
    finalRelevanceScore.value = result.final_relevance_score

    chatHistory.value.push(
      { id: `user-${Date.now()}`, role: 'user', content: payload.message },
      { id: `assistant-${Date.now()}`, role: 'assistant', content: result.answer }
    )
  } catch (e) {
    error.value = e.message || '请求失败'
    ElMessage.error(error.value)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.multi-turn-rag-test-page {
  border: 1px solid #ebeef5;
  border-radius: 8px;
  background: #fff;
  padding: 16px;
}

h2 {
  margin: 0 0 8px;
  font-size: 20px;
  color: #303133;
}

p {
  margin: 0 0 16px;
  color: #606266;
}

.mode-tabs {
  margin-top: 8px;
}

.layout-grid {
  display: grid;
  gap: 16px;
  margin-top: 16px;
}

.left-column {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.right-column {
  min-height: 400px;
}

.result-panel {
  margin-top: 16px;
  border: 1px solid #dbeafe;
  border-radius: 8px;
  background: linear-gradient(180deg, #f8fbff 0%, #ffffff 100%);
  padding: 12px;
}

.result-panel h3 {
  margin: 0 0 10px;
  font-size: 14px;
  color: #1e3a8a;
}

.answer-text {
  margin: 0;
  color: #1f2937;
  line-height: 1.6;
}

.result-meta {
  margin-top: 10px;
  display: flex;
  gap: 16px;
  font-size: 13px;
  color: #334155;
}

.empty-hint {
  margin: 0;
  color: #909399;
  font-size: 13px;
}

.error-state {
  margin-top: 8px;
}

@media (min-width: 1080px) {
  .layout-grid {
    grid-template-columns: minmax(400px, 1fr) minmax(400px, 1fr);
    align-items: start;
  }
}

@media (max-width: 768px) {
  .layout-grid {
    grid-template-columns: 1fr;
  }
}
</style>
```

**Step 2: Verify component compiles**

Run: `cd frontend && npm run build 2>&1 | head -30`
Expected: No errors

**Step 3: Commit**

```bash
git add frontend/src/pages/MultiTurnRagTestPage.vue
git commit -m "feat: add MultiTurnRagTestPage with chat and analysis modes"
```

---

## Task 11: Integrate Page into App.vue

**Files:**
- Modify: `frontend/src/App.vue`

**Step 1: Add Multi-Turn RAG page to the app**

Find the existing `App.vue` and make these changes:

1. Add import for the new page:
```javascript
import MultiTurnRagTestPage from './pages/MultiTurnRagTestPage.vue'
```

2. Add a new radio-button in the page-switch:
```vue
<el-radio-button value="multi-turn-rag">Multi-Turn RAG</el-radio-button>
```

3. Add the template section for the new page:
```vue
<template v-else-if="activePage === 'multi-turn-rag'">
  <MultiTurnRagTestPage />
</template>
```

4. Update the page-hint text:
```vue
<p class="page-hint">
  {{ 
    activePage === 'api' ? '当前为接口逐项验证模式' : 
    activePage === 'rag-lab' ? '当前为RAG链路实验模式（含trace降级提示）' : 
    '当前为Multi-Turn RAG测试模式' 
  }}
</p>
```

**Step 2: Verify the app compiles and runs**

Run: `cd frontend && npm run build`
Expected: Build succeeds

**Step 3: Commit**

```bash
git add frontend/src/App.vue
git commit -m "feat: integrate MultiTurnRagTestPage into App.vue navigation"
```

---

## Task 12: Final Verification

**Step 1: Build the frontend**

Run: `cd frontend && npm run build`
Expected: Build succeeds with no errors

**Step 2: Run the development server**

Run: `cd frontend && npm run dev &`
Expected: Dev server starts

**Step 3: Manual test checklist**

1. Navigate to "Multi-Turn RAG" tab
2. Create a test session
3. Switch between "交互对话" and "单次分析" tabs
4. Send a message and verify trace timeline renders
5. Test error handling (no session selected)
6. Verify chat history updates after response

**Step 4: Final commit if any fixes needed**

```bash
git add -A
git commit -m "fix: address any issues from final verification"
```

---

## Summary

| Phase | Tasks | Estimated Time |
|-------|-------|----------------|
| API & Config | Tasks 1-2 | 20 min |
| Components | Tasks 3-9 | 2-3 hours |
| Page Integration | Tasks 10-11 | 1 hour |
| Verification | Task 12 | 30 min |
| **Total** | **12 tasks** | **4-5 hours** |
