<template>
  <div class="chat-interface">
    <div class="chat-history" ref="historyRef">
      <div v-if="messages.length === 0" class="empty-state">
        <p>Start a conversation...</p>
      </div>
      <div
        v-for="(msg, index) in messages"
        :key="index"
        :class="['chat-message', msg.role]"
      >
        <div class="message-icon">
          <el-icon v-if="msg.role === 'user'" :size="20"><User /></el-icon>
          <el-icon v-else :size="20"><ChatDotRound /></el-icon>
        </div>
        <div class="message-content">
          <div class="message-role">{{ msg.role === 'user' ? 'You' : 'Assistant' }}</div>
          <div class="message-text">{{ msg.content }}</div>
        </div>
      </div>
    </div>

    <div class="config-panel">
      <div class="config-header" @click="configExpanded = !configExpanded">
        <span>Configuration</span>
        <el-icon :class="{ 'is-expanded': configExpanded }"><ArrowDown /></el-icon>
      </div>
      <div v-show="configExpanded" class="config-content">
        <div class="config-row">
          <label>Rerank Provider</label>
          <el-select v-model="rerankProvider" style="width: 150px">
            <el-option
              v-for="option in RERANK_PROVIDER_OPTIONS"
              :key="option"
              :label="option"
              :value="option"
            />
          </el-select>
        </div>
        <div class="config-row">
          <label>Rerank Model</label>
          <el-input
            v-model="rerankModel"
            placeholder="Optional"
            style="width: 200px"
          />
        </div>
        <div class="config-row">
          <label>Max Attempts</label>
          <el-input-number
            v-model="maxAttempts"
            :min="1"
            :max="5"
            style="width: 120px"
          />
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
        data-test="message-input"
      />
      <el-button
        type="primary"
        :loading="sending"
        :disabled="!canSend"
        @click="handleSend"
        data-test="send-btn"
      >
        <el-icon v-if="!sending"><Promotion /></el-icon>
        Send
      </el-button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import { User, ChatDotRound, ArrowDown, Promotion } from '@element-plus/icons-vue'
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
const configExpanded = ref(false)
const historyRef = ref(null)

const messages = computed(() => props.history)

const canSend = computed(() => {
  return inputMessage.value.trim() !== '' && !sending.value && props.sessionId
})

function scrollToBottom() {
  nextTick(() => {
    if (historyRef.value) {
      historyRef.value.scrollTop = historyRef.value.scrollHeight
    }
  })
}

watch(
  () => props.history,
  () => {
    scrollToBottom()
  },
  { deep: true }
)

function handleSend() {
  if (!canSend.value) return

  const message = inputMessage.value.trim()
  inputMessage.value = ''

  emit('send', {
    message,
    max_attempts: maxAttempts.value,
    rerank_config: {
      provider: rerankProvider.value,
      model: rerankModel.value || undefined
    }
  })
}

defineExpose({
  setSending: (value) => {
    sending.value = value
  }
})
</script>

<style scoped>
.chat-interface {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: #fff;
  border-radius: 10px;
  overflow: hidden;
}

.chat-history {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  background: #f9fafb;
}

.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: #9ca3af;
}

.chat-message {
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
  padding: 12px;
  border-radius: 8px;
  background: #fff;
}

.chat-message.user {
  background: #eff6ff;
}

.message-icon {
  flex-shrink: 0;
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: #e5e7eb;
}

.chat-message.user .message-icon {
  background: #3b82f6;
  color: #fff;
}

.chat-message.assistant .message-icon {
  background: #10b981;
  color: #fff;
}

.message-content {
  flex: 1;
  min-width: 0;
}

.message-role {
  font-size: 12px;
  font-weight: 500;
  color: #6b7280;
  margin-bottom: 4px;
}

.message-text {
  font-size: 14px;
  line-height: 1.5;
  color: #1f2937;
  white-space: pre-wrap;
  word-break: break-word;
}

.config-panel {
  border-top: 1px solid #e5e7eb;
  background: #fff;
}

.config-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  cursor: pointer;
  font-size: 14px;
  font-weight: 500;
  color: #374151;
  user-select: none;
}

.config-header:hover {
  background: #f3f4f6;
}

.config-header .el-icon {
  transition: transform 0.2s;
}

.config-header .el-icon.is-expanded {
  transform: rotate(180deg);
}

.config-content {
  padding: 12px 16px;
  border-top: 1px solid #e5e7eb;
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
}

.config-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.config-row label {
  font-size: 13px;
  color: #6b7280;
  white-space: nowrap;
}

.chat-input {
  display: flex;
  gap: 12px;
  padding: 16px;
  border-top: 1px solid #e5e7eb;
  background: #fff;
}

.chat-input .el-textarea {
  flex: 1;
}

.chat-input .el-button {
  align-self: flex-end;
  height: 40px;
}
</style>
