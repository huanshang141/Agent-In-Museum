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
