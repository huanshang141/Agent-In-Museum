<template>
  <section class="single-query-panel">
    <header><h4>单次查询分析</h4></header>
    
    <div class="query-input">
      <el-select v-model="selectedTemplateId" clearable placeholder="可选：套用问题模板" @change="onTemplateChange">
        <el-option v-for="template in templates" :key="template.id" :label="template.label" :value="template.id" />
      </el-select>
      
      <el-input v-model="query" type="textarea" :rows="4" resize="vertical" placeholder="输入测试问题..." />
    </div>
    
    <details class="config-panel">
      <summary>配置选项</summary>
      <div class="config-grid">
        <el-form-item label="最大尝试次数">
          <el-input-number v-model="maxAttempts" :min="1" :max="5" controls-position="right" />
        </el-form-item>
        <el-form-item label="Rerank Provider">
          <el-select v-model="rerankProvider">
            <el-option v-for="option in rerankProviderOptions" :key="option" :label="option" :value="option" />
          </el-select>
        </el-form-item>
        <el-form-item label="Rerank 模型">
          <el-input v-model="rerankModel" placeholder="可选" />
        </el-form-item>
      </div>
    </details>
    
    <div class="actions">
      <el-button type="primary" :disabled="!canSubmit" :loading="sending" @click="handleSubmit">运行分析</el-button>
    </div>
  </section>
</template>

<script setup>
import { ref, computed } from 'vue'
import {
  MULTI_TURN_RAG_TEMPLATES,
  RERANK_PROVIDER_OPTIONS,
  DEFAULT_MAX_ATTEMPTS,
  DEFAULT_RERANK_PROVIDER
} from '../../config/multiTurnRagConfig'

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

const canSubmit = computed(() => !!query.value && !!props.sessionId)

function onTemplateChange(templateId) {
  if (!templateId) return
  const template = props.templates.find(t => t.id === templateId)
  if (template) {
    query.value = template.query
  }
}

function handleSubmit() {
  if (!canSubmit.value) return
  
  sending.value = true
  
  const rerankConfig = {
    provider: rerankProvider.value
  }
  if (rerankModel.value) {
    rerankConfig.model = rerankModel.value
  }
  
  emit('submit', {
    message: query.value,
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

.single-query-panel header h4 {
  margin: 0;
  font-size: 16px;
  color: #1f2937;
}

.query-input {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 12px;
}

.config-panel {
  margin-top: 16px;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  padding: 12px;
}

.config-panel summary {
  cursor: pointer;
  font-weight: 500;
  color: #374151;
}

.config-grid {
  display: grid;
  gap: 12px;
  margin-top: 12px;
}

.config-grid .el-form-item {
  margin-bottom: 0;
}

.actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
