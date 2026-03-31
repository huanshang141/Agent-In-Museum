<template>
  <section class="rag-lab-page">
    <h2>RAG实验台</h2>
    <p>从提问到发起实验，先在问题工作台模拟真实问答流程。</p>
    <div class="layout-grid">
      <QuestionWorkbench :templates="RAG_LAB_TEMPLATES" @submit="handleQuestionSubmit" />

      <RetrievalTracePanel :trace="currentTrace" />
    </div>

    <section v-if="latestSubmission" class="submission-shell" data-test="latest-submission">
      <h3>最近一次提交</h3>
      <pre>{{ JSON.stringify(latestSubmission, null, 2) }}</pre>
    </section>
  </section>
</template>

<script setup>
import { ref } from 'vue'
import QuestionWorkbench from '../components/rag-lab/QuestionWorkbench.vue'
import RetrievalTracePanel from '../components/rag-lab/RetrievalTracePanel.vue'
import { RAG_LAB_TEMPLATES } from '../config/ragLabTemplates'
import { EMPTY_TRACE } from '../services/ragLabApi'

const latestSubmission = ref(null)
const currentTrace = ref(EMPTY_TRACE)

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

function handleQuestionSubmit(payload) {
  latestSubmission.value = payload
  currentTrace.value = hasUsableTrace(payload)
    ? normalizePageTrace(payload.trace)
    : buildPreviewTrace(payload?.query)
}
</script>

<style scoped>
.rag-lab-page {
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
  margin: 0;
  color: #606266;
}

.layout-grid {
  margin-top: 16px;
  display: grid;
  gap: 16px;
}

.submission-shell {
  margin-top: 16px;
  border: 1px dashed #dcdfe6;
  border-radius: 8px;
  background: #fafafa;
  padding: 12px;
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
</style>
