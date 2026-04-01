<template>
  <section class="rag-lab-page">
    <h2>RAG实验台</h2>
    <p>从提问到回答全链路验证检索增强策略，并观察关键阶段的命中变化。</p>
    <el-tabs v-model="activeTab" class="lab-tabs">
      <el-tab-pane label="问题工作台" name="workbench">
        <div class="layout-grid">
          <QuestionWorkbench :templates="RAG_LAB_TEMPLATES" @submit="handleQuestionSubmit" />

          <RetrievalTracePanel :trace="currentTrace" />
        </div>
      </el-tab-pane>
      <el-tab-pane label="分词测试" name="tokenization">
        <TokenizationTestPanel />
      </el-tab-pane>
    </el-tabs>

    <section class="result-shell" data-test="run-answer">
      <div class="result-header">
        <h3>回答结果</h3>
        <el-tag v-if="isRunning" type="warning" size="small">运行中</el-tag>
        <el-tag v-else-if="runResult" type="success" size="small">完成</el-tag>
      </div>

      <p v-if="runResult" class="answer-text">{{ runResult.answer || '未返回回答内容。' }}</p>
      <p v-else-if="runDraft" class="answer-text">正在请求回答，请稍候...</p>
      <p v-else class="answer-text muted">提交问题后将在这里展示最终回答。</p>

      <p v-if="runResult" class="result-meta">延迟: {{ runResult.latency_ms }}ms</p>
      <p v-if="runDraft" class="result-meta">重排配置: {{ formatRerankSummary(runDraft.rerankConfig) }}</p>
      <p v-if="showTraceFallback" class="trace-fallback" data-test="trace-fallback">
        Trace unavailable: 调试链路暂不可用，已回退为基础问答结果。
      </p>
      <p v-else-if="runResult" class="trace-ok">Trace available: 可在右侧逐阶段查看检索结果。</p>
    </section>

    <section class="history-shell" data-test="run-history">
      <div class="history-header">
        <h3>运行历史</h3>
        <el-button
          data-test="open-comparison-btn"
          size="small"
          type="primary"
          :disabled="runHistory.length < 2"
          @click="openComparison"
        >
          对比最近两次
        </el-button>
      </div>

      <ul v-if="runHistory.length > 0" class="history-list">
        <li v-for="run in runHistory" :key="run.id">
          <strong>{{ run.query }}</strong>
          <span> · {{ formatTime(run.submitted_at) }}</span>
          <span> · {{ formatRerankSummary(run.rerankConfig) }}</span>
          <el-tag v-if="run.status === 'running'" size="small" effect="plain" type="warning">运行中</el-tag>
          <el-tag v-else-if="run.status === 'failed'" size="small" effect="plain" type="danger">失败</el-tag>
          <el-tag v-else size="small" effect="plain" type="success">完成</el-tag>
        </li>
      </ul>
      <p v-else class="history-empty">尚无运行记录。</p>
    </section>

    <section v-if="latestSubmission" class="submission-shell" data-test="latest-submission">
      <h3>最近一次提交</h3>
      <pre>{{ JSON.stringify(latestSubmission, null, 2) }}</pre>
    </section>

    <RunComparisonDrawer
      :visible="comparisonVisible"
      :left-run="comparisonLeftRun"
      :right-run="comparisonRightRun"
      @update:visible="comparisonVisible = $event"
    />
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'
import QuestionWorkbench from '../components/rag-lab/QuestionWorkbench.vue'
import RetrievalTracePanel from '../components/rag-lab/RetrievalTracePanel.vue'
import TokenizationTestPanel from '../components/rag-lab/TokenizationTestPanel.vue'
import RunComparisonDrawer from '../components/rag-lab/RunComparisonDrawer.vue'
import { RAG_LAB_TEMPLATES } from '../config/ragLabTemplates'
import { EMPTY_TRACE, runRagExperiment } from '../services/ragLabApi'

const activeTab = ref('workbench')
const runDraft = ref(null)
const runResult = ref(null)
const currentTrace = ref(EMPTY_TRACE)
const runHistory = ref([])
const comparisonVisible = ref(false)
const activeRequestId = ref(null)
const chatSessionId = ref(null)
const isRunning = computed(() => runDraft.value?.status === 'running')

const comparisonLeftRun = computed(() => runHistory.value[0] ?? null)
const comparisonRightRun = computed(() => runHistory.value[1] ?? null)
const showTraceFallback = computed(() => runResult.value?.trace_available === false)
const latestSubmission = computed(() => {
  if (!runDraft.value) {
    return null
  }

  return {
    query: runDraft.value.query,
    templateId: runDraft.value.templateId,
    rerankConfig: runDraft.value.rerankConfig,
    answer: runResult.value?.answer ?? `回答预览：${runDraft.value.query}`,
    latency_ms: runResult.value?.latency_ms ?? 0,
    submitted_at: runDraft.value.submitted_at,
    trace_available: runResult.value?.trace_available ?? null
  }
})

function hasUsableTrace(payload) {
  return typeof payload?.trace === 'object' && payload.trace !== null
}

function buildPreviewTrace(query) {
  const normalizedQuery = String(query ?? '').trim()
  if (!normalizedQuery) {
    return EMPTY_TRACE
  }

  const keyword = normalizedQuery.replace(/\s+/g, ' ').slice(0, 24)

  return {
    dense: [
      {
        rank: 1,
        document_id: 'preview-dense-1',
        score: 0.782,
        content: `语义召回预览：${keyword}`
      }
    ],
    sparse: [
      {
        rank: 1,
        document_id: 'preview-sparse-1',
        score: 0.641,
        content: `关键词召回预览：${keyword}`
      }
    ],
    rrf: [
      {
        rank: 1,
        document_id: 'preview-rrf-1',
        score: 0.711,
        content: 'RRF融合后的候选文档'
      }
    ],
    rerank: [
      {
        rank: 1,
        document_id: 'preview-rerank-1',
        score: 0.903,
        content: '重排后Top文档'
      }
    ],
    final_context: [
      {
        rank: 1,
        document_id: 'preview-final-1',
        score: 1,
        content: '最终上下文片段（预览）'
      }
    ]
  }
}

function normalizePageTrace(trace) {
  const stage = trace ?? {}
  const asArray = (value) => (Array.isArray(value) ? value : [])
  return {
    dense: asArray(stage.dense),
    sparse: asArray(stage.sparse),
    rrf: asArray(stage.rrf),
    rerank: asArray(stage.rerank),
    final_context: asArray(stage.final_context)
  }
}

function hasAnyTraceRows(trace) {
  return Object.values(trace).some((stageRows) => Array.isArray(stageRows) && stageRows.length > 0)
}

function formatTime(timestamp) {
  const date = new Date(timestamp)
  if (Number.isNaN(date.getTime())) {
    return '-'
  }
  return date.toLocaleString('zh-CN', { hour12: false })
}

function buildHistoryRecord(payload) {
  const query = String(payload?.query ?? '').trim()
  const templateId = payload?.templateId ?? null
  const rerankConfig = payload?.rerankConfig ?? null
  const submitted_at = new Date().toISOString()

  return {
    id: `${Date.now()}-${Math.random().toString(16).slice(2, 8)}`,
    query,
    templateId,
    rerankConfig,
    answer: `回答预览：${query}`,
    latency_ms: 0,
    submitted_at,
    status: 'running',
    trace_available: null
  }
}

function formatRerankSummary(rerankConfig) {
  if (!rerankConfig || typeof rerankConfig !== 'object') {
    return '重排: 未配置'
  }

  const provider = String(rerankConfig.provider ?? 'unknown').trim() || 'unknown'
  const model = String(rerankConfig.model ?? '').trim()
  const topN = Number.isFinite(rerankConfig.top_n) ? `top_n=${rerankConfig.top_n}` : ''
  const timeoutMs = Number.isFinite(rerankConfig.timeout_ms) ? `timeout_ms=${rerankConfig.timeout_ms}` : ''
  const details = [model, topN, timeoutMs].filter(Boolean).join(', ')

  return details ? `重排: ${provider} (${details})` : `重排: ${provider}`
}

function openComparison() {
  if (runHistory.value.length < 2) {
    return
  }
  comparisonVisible.value = true
}

function replaceHistoryRecord(id, patch) {
  runHistory.value = runHistory.value.map((item) => (item.id === id ? { ...item, ...patch } : item))
}

async function handleQuestionSubmit(payload) {
  const runRecord = buildHistoryRecord(payload)
  activeRequestId.value = runRecord.id
  runDraft.value = {
    id: runRecord.id,
    query: runRecord.query,
    templateId: runRecord.templateId,
    rerankConfig: runRecord.rerankConfig,
    submitted_at: runRecord.submitted_at,
    status: 'running'
  }
  runResult.value = null
  runHistory.value = [runRecord, ...runHistory.value].slice(0, 20)
  currentTrace.value = hasUsableTrace(payload) ? normalizePageTrace(payload.trace) : buildPreviewTrace(payload?.query)

  try {
    const experimentResult = await runRagExperiment({
      session_id: chatSessionId.value,
      message: runRecord.query,
      rerank_config: runRecord.rerankConfig
    })
    const nextSessionId = experimentResult?.session_id ?? chatSessionId.value
    const normalizedTrace = normalizePageTrace(experimentResult?.trace)
    const traceAvailable = hasAnyTraceRows(normalizedTrace)
    const nextRunResult = {
      answer: String(experimentResult?.answer ?? '').trim(),
      latency_ms: typeof experimentResult?.latency_ms === 'number' ? experimentResult.latency_ms : 0,
      trace: normalizedTrace,
      trace_available: traceAvailable
    }

    replaceHistoryRecord(runRecord.id, {
      answer: nextRunResult.answer,
      latency_ms: nextRunResult.latency_ms,
      status: 'success',
      trace_available: traceAvailable
    })

    if (activeRequestId.value !== runRecord.id) {
      return
    }

    chatSessionId.value = nextSessionId

    runResult.value = nextRunResult

    currentTrace.value = traceAvailable ? normalizedTrace : EMPTY_TRACE
    runDraft.value = { ...runDraft.value, status: 'success' }
  } catch (error) {
    const failedRunResult = {
      answer: '请求失败，请检查后端服务状态或接口地址。',
      latency_ms: 0,
      trace: EMPTY_TRACE,
      trace_available: false
    }

    replaceHistoryRecord(runRecord.id, {
      answer: failedRunResult.answer,
      latency_ms: 0,
      status: 'failed',
      trace_available: false
    })

    if (activeRequestId.value !== runRecord.id) {
      return
    }

    runResult.value = failedRunResult
    currentTrace.value = EMPTY_TRACE
    runDraft.value = { ...runDraft.value, status: 'failed' }
  }
}
</script>

<style scoped>
.rag-lab-page {
  border: 1px solid #ebeef5;
  border-radius: 8px;
  background: #fff;
  padding: 16px;
}

.lab-tabs {
  margin-top: 16px;
}

.lab-tabs :deep(.el-tabs__content) {
  padding-top: 16px;
}

h2 {
  margin: 0 0 8px;
  font-size: 20px;
  color: #303133;
}

p {
  margin: 0;
  color: #606266;
}

.layout-grid {
  margin-top: 16px;
  display: grid;
  gap: 16px;
}

.result-shell {
  margin-top: 16px;
  border: 1px solid #dbeafe;
  border-radius: 8px;
  background: linear-gradient(180deg, #f8fbff 0%, #ffffff 100%);
  padding: 12px;
}

.result-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.result-header h3 {
  margin: 0;
  color: #1e3a8a;
  font-size: 14px;
}

.answer-text {
  margin-top: 10px;
  color: #1f2937;
  line-height: 1.6;
}

.answer-text.muted {
  color: #6b7280;
}

.result-meta {
  margin-top: 8px;
  color: #334155;
  font-size: 13px;
}

.trace-fallback,
.trace-ok {
  margin-top: 8px;
  font-size: 13px;
}

.trace-fallback {
  color: #92400e;
}

.trace-ok {
  color: #166534;
}

.submission-shell {
  margin-top: 16px;
  border: 1px dashed #dcdfe6;
  border-radius: 8px;
  background: #fafafa;
  padding: 12px;
}

.history-shell {
  margin-top: 16px;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  background: #fff;
  padding: 12px;
}

.history-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.history-header h3 {
  margin: 0;
  font-size: 14px;
  color: #303133;
}

.history-list {
  margin: 10px 0 0;
  padding-left: 18px;
  color: #4b5563;
}

.history-list li {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  line-height: 1.6;
}

.history-empty {
  margin: 10px 0 0;
  color: #909399;
  font-size: 13px;
}

.submission-shell h3 {
  margin: 0 0 8px;
  font-size: 14px;
  color: #303133;
}

.submission-shell pre {
  margin: 0;
  color: #606266;
  font-size: 12px;
  white-space: pre-wrap;
  word-break: break-word;
}

@media (min-width: 1080px) {
  .layout-grid {
    grid-template-columns: minmax(320px, 1fr) minmax(360px, 1.1fr);
    align-items: start;
  }
}

@media (max-width: 768px) {
  .rag-lab-page {
    padding: 12px;
  }

  .history-header {
    align-items: flex-start;
    flex-direction: column;
  }

  .result-header {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
