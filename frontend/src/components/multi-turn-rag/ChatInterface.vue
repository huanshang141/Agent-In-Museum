<template>
  <section class="chat-interface">
    <header><h4>对话界面</h4></header>
    
    <div class="chat-history" ref="historyContainer">
      <div v-for="msg in messages" :key="msg.id" class="chat-message" :class="msg.role">
        <span class="message-icon">{{ msg.role === 'user' ? '👤' : '🤖' }}</span>
        <div class="message-content">{{ msg.content }}</div>
      </div>
      <div v-if="messages.length === 0" class="no-messages">开始对话吧！输入您的问题。</div>
    </div>
    
    <div class="chat-input">
      <el-input v-model="inputMessage" type="textarea" :rows="3" resize="none" placeholder="输入您的问题..." :disabled="sending" @keydown.enter.ctrl="handleSend" />
      
      <details class="config-panel">
        <summary>配置选项</summary>
        <div class="config-grid">
          <el-select v-model="rerankProvider" placeholder="Rerank Provider">
            <el-option v-for="option in rerankProviderOptions" :key="option" :label="option" :value="option" />
          </el-select>
          <el-input v-model="rerankModel" placeholder="可选：Rerank 模型" />
          <el-input-number v-model="maxAttempts" :min="1" :max="5" controls-position="right" placeholder="最大尝试次数" />
        </div>
      </details>
      
      <div class="actions">
        <el-button type="primary" :disabled="!canSend" :loading="sending" @click="handleSend">发送</el-button>
      </div>
    </div>
  </section>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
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

const inputMessage = ref('')
const sending = ref(false)
const rerankProvider = ref(DEFAULT_RERANK_PROVIDER)
const rerankModel = ref('')
const maxAttempts = ref(DEFAULT_MAX_ATTEMPTS)
const rerankProviderOptions = RERANK_PROVIDER_OPTIONS
const historyContainer = ref(null)

const messages = computed(() => props.history)

const canSend = computed(() => {
  return inputMessage.value.trim() !== '' && !sending.value && props.sessionId !== ''
})

watch(() => props.history, () => {
  if (historyContainer.value) {
    historyContainer.value.scrollTop = historyContainer.value.scrollHeight
  }
}, { deep: true })

function handleSend() {
  if (!canSend.value) return
  
  const payload = {
    message: inputMessage.value.trim(),
    max_attempts: maxAttempts.value,
    rerank_config: {
      provider: rerankProvider.value,
      model: rerankModel.value || undefined
    }
  }
  
  emit('send', payload)
  inputMessage.value = ''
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

.chat-interface header h4 {
  margin: 0;
  font-size: 16px;
  color: #1f2937;
}

.chat-history {
  flex: 1;
  overflow-y: auto;
  min-height: 200px;
  max-height: 400px;
  background: #fafafa;
  margin-top: 12px;
  padding: 12px;
  border-radius: 8px;
}

.chat-message {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
  align-items: flex-start;
}

.chat-message.user {
  flex-direction: row-reverse;
}

.chat-message.user .message-content {
  background: #ecf5ff;
}

.message-icon {
  font-size: 20px;
  flex-shrink: 0;
}

.message-content {
  background: #fff;
  padding: 10px 14px;
  border-radius: 12px;
  max-width: 70%;
  word-break: break-word;
}

.no-messages {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  min-height: 150px;
  color: #6b7280;
}

.chat-input {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.config-panel {
  border: 1px solid #e4e7ed;
  padding: 8px 12px;
  border-radius: 6px;
}

.config-panel summary {
  cursor: pointer;
  font-size: 14px;
  color: #6b7280;
}

.config-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin-top: 12px;
}

.actions {
  display: flex;
  justify-content: flex-end;
}
</style>
