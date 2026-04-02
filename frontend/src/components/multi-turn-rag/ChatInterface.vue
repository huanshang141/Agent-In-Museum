<template>
  <section class="chat-interface">
    <header class="chat-header">
      <h4>Chat</h4>
    </header>

    <div class="chat-history" ref="historyContainer">
      <div v-if="messages.length === 0" class="no-messages">
        <p>No messages yet. Start a conversation!</p>
      </div>
      <div
        v-for="message in messages"
        :key="message.id"
        class="chat-message"
        :class="`message-${message.role}`"
      >
        <span class="message-icon">
          {{ message.role === 'user' ? '👤' : '🤖' }}
        </span>
        <div class="message-content">
          {{ message.content }}
        </div>
      </div>
    </div>

    <div class="chat-input">
      <el-input
        v-model="inputMessage"
        type="textarea"
        :rows="3"
        placeholder="Type your message..."
        :disabled="sending"
        @keydown.enter.ctrl="handleSend"
        data-test="chat-input"
      />

      <div class="config-panel">
        <el-button
          text
          @click="configExpanded = !configExpanded"
          data-test="toggle-config"
        >
          {{ configExpanded ? '▼' : '▶' }} Config
        </el-button>
        <div v-show="configExpanded" class="config-grid">
          <div class="config-item">
            <label>Rerank Provider</label>
            <el-select v-model="rerankProvider" size="small" data-test="rerank-provider">
              <el-option
                v-for="opt in RERANK_PROVIDER_OPTIONS"
                :key="opt"
                :label="opt"
                :value="opt"
              />
            </el-select>
          </div>
          <div class="config-item">
            <label>Rerank Model</label>
            <el-input
              v-model="rerankModel"
              size="small"
              placeholder="Optional"
              data-test="rerank-model"
            />
          </div>
          <div class="config-item">
            <label>Max Attempts</label>
            <el-input-number
              v-model="maxAttempts"
              :min="1"
              :max="10"
              size="small"
              data-test="max-attempts"
            />
          </div>
        </div>
      </div>

      <div class="chat-actions">
        <el-button
          type="primary"
          :loading="sending"
          :disabled="!canSend"
          @click="handleSend"
          data-test="send-btn"
        >
          Send
        </el-button>
      </div>
    </div>
  </section>
</template>

<script setup>
import { ref, computed } from 'vue'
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
const configExpanded = ref(false)
const rerankProvider = ref(DEFAULT_RERANK_PROVIDER)
const rerankModel = ref('')
const maxAttempts = ref(DEFAULT_MAX_ATTEMPTS)
const historyContainer = ref(null)

const messages = computed(() => props.history)

const canSend = computed(() => {
  return inputMessage.value.trim() !== '' && !sending.value && props.sessionId !== ''
})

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

.chat-header h4 {
  margin: 0;
  font-size: 16px;
  color: #1f2937;
}

.chat-history {
  flex: 1;
  overflow-y: auto;
  margin-top: 12px;
  padding: 12px;
  background: #f9fafb;
  border-radius: 8px;
  min-height: 200px;
}

.chat-message {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
  align-items: flex-start;
}

.chat-message.message-user {
  flex-direction: row-reverse;
}

.chat-message.message-user .message-content {
  background: #3b82f6;
  color: #fff;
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
  word-wrap: break-word;
  white-space: pre-wrap;
}

.no-messages {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  min-height: 150px;
  color: #6b7280;
}

.no-messages p {
  margin: 0;
}

.chat-input {
  margin-top: 12px;
  border-top: 1px solid #e4e7ed;
  padding-top: 12px;
}

.config-panel {
  margin-top: 8px;
}

.config-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin-top: 8px;
  padding: 12px;
  background: #f3f4f6;
  border-radius: 6px;
}

.config-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.config-item label {
  font-size: 12px;
  color: #6b7280;
}

.config-item .el-select,
.config-item .el-input,
.config-item .el-input-number {
  width: 100%;
}

.chat-actions {
  margin-top: 12px;
  display: flex;
  justify-content: flex-end;
}
</style>
