<template>
  <section class="tokenization-test-panel">
    <header class="panel-header">
      <h3>分词测试</h3>
      <p>输入文本，使用jieba进行分词并查看结果。</p>
    </header>

    <div class="panel-controls">
      <el-input
        v-model="inputText"
        type="textarea"
        :rows="4"
        resize="vertical"
        placeholder="请输入要分词的文本，例如：自然语言处理是人工智能的重要分支"
        data-test="tokenization-input"
      />

      <div class="mode-selector">
        <span class="mode-label">分词模式：</span>
        <el-radio-group v-model="selectedMode" data-test="mode-selector">
          <el-radio value="precise">精确模式</el-radio>
          <el-radio value="full">全模式</el-radio>
        </el-radio-group>
      </div>

      <div class="actions">
        <el-button
          type="primary"
          :disabled="!canSubmit"
          :loading="isLoading"
          data-test="tokenize-btn"
          @click="onTokenize"
        >
          开始分词
        </el-button>
      </div>
    </div>

    <div v-if="result" class="result-section">
      <div class="result-header">
        <h4>分词结果</h4>
        <el-tag type="info" data-test="token-count">共 {{ result.token_count }} 个token</el-tag>
      </div>

      <div class="word-cloud" data-test="word-cloud">
        <el-tag
          v-for="(token, index) in result.tokens"
          :key="index"
          class="word-tag"
          :type="getTagType(index)"
          effect="light"
        >
          {{ token }}
        </el-tag>
      </div>

      <div class="token-list">
        <h5>详细列表</h5>
        <el-scrollbar max-height="200px">
          <div class="token-items" data-test="token-list">
            <el-tag
              v-for="(token, index) in result.tokens"
              :key="`list-${index}`"
              class="token-item"
              size="small"
            >
              {{ index + 1 }}. {{ token }}
            </el-tag>
          </div>
        </el-scrollbar>
      </div>
    </div>

    <el-empty
      v-else-if="!isLoading && !result"
      description='点击"开始分词"查看结果'
      :image-size="100"
    />
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'
import { tokenize, TOKENIZATION_MODES } from '../../services/tokenizationApi.js'

const inputText = ref('')
const selectedMode = ref(TOKENIZATION_MODES.PRECISE)
const isLoading = ref(false)
const result = ref(null)
const error = ref(null)

const canSubmit = computed(() => inputText.value.trim().length > 0)

const tagTypes = ['primary', 'success', 'warning', 'danger', 'info']

function getTagType(index) {
  return tagTypes[index % tagTypes.length]
}

async function onTokenize() {
  const trimmedText = inputText.value.trim()
  if (!trimmedText) {
    return
  }

  isLoading.value = true
  error.value = null
  result.value = null

  try {
    const response = await tokenize(trimmedText, selectedMode.value)
    result.value = response
  } catch (err) {
    error.value = err.message || '分词请求失败'
    // Error is already handled by request interceptor (ElMessage.error)
  } finally {
    isLoading.value = false
  }
}
</script>

<style scoped>
.tokenization-test-panel {
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  background: #fff;
  padding: 16px;
}

.panel-header h3 {
  margin: 0;
  font-size: 18px;
  color: #1f2937;
}

.panel-header p {
  margin: 6px 0 0;
  color: #4b5563;
  font-size: 14px;
}

.panel-controls {
  margin-top: 14px;
  display: grid;
  gap: 12px;
}

.mode-selector {
  display: flex;
  align-items: center;
  gap: 12px;
}

.mode-label {
  color: #374151;
  font-size: 14px;
  font-weight: 500;
}

.actions {
  display: flex;
  justify-content: flex-end;
}

.result-section {
  margin-top: 20px;
  padding-top: 20px;
  border-top: 1px solid #e5e7eb;
}

.result-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.result-header h4 {
  margin: 0;
  font-size: 16px;
  color: #1f2937;
}

.word-cloud {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 16px;
  background: #f9fafb;
  border-radius: 8px;
  margin-bottom: 16px;
}

.word-tag {
  font-size: 14px;
  padding: 6px 12px;
}

.token-list {
  margin-top: 16px;
}

.token-list h5 {
  margin: 0 0 10px;
  font-size: 14px;
  color: #4b5563;
}

.token-items {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.token-item {
  font-family: 'Courier New', monospace;
  justify-content: flex-start;
}
</style>
