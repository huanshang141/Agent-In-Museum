<template>
  <div
    class="node-trace-card"
    :class="[
      `node-type-${nodeType.toLowerCase()}`,
      { expanded: expanded, failed: isFailed }
    ]"
    @click="toggleExpand"
    @keyup.enter="toggleExpand"
    @keyup.space="toggleExpand"
    tabindex="0"
    role="button"
    :aria-expanded="hasDetails ? expanded : undefined"
  >
    <div class="card-header">
      <span class="node-icon">{{ nodeConfig.icon }}</span>
      <span class="node-label">{{ nodeConfig.label }}</span>
      
      <span v-if="nodeType === 'RETRIEVE' && docCount !== undefined" class="doc-count">
        {{ docCount }} docs
      </span>
      
      <span v-if="nodeType === 'GRADE'" class="relevance-badge" :class="isRelevant ? 'relevant' : 'not-relevant'">
        <span class="relevance-icon">{{ relevanceIcon }}</span>
        <span v-if="relevanceScore !== undefined" class="relevance-score">{{ relevanceScore.toFixed(2) }}</span>
      </span>
      
      <span v-if="hasDetails" class="expand-arrow">
        <el-icon><component :is="expanded ? ArrowUp : ArrowDown" /></el-icon>
      </span>
    </div>

    <div v-if="expanded && hasDetails" class="card-details">
      <div v-if="queryText && (nodeType === 'REWRITE' || nodeType === 'TRANSFORM')" class="detail-item">
        <span class="detail-label">Query:</span>
        <span class="detail-value">{{ queryText }}</span>
      </div>
      
      <div v-if="transformType && nodeType === 'TRANSFORM'" class="detail-item">
        <span class="detail-label">Transform Type:</span>
        <span class="detail-value">{{ transformTypeLabel }}</span>
      </div>
      
      <div v-if="nodeType === 'GRADE'" class="detail-item">
        <span class="detail-label">Relevance:</span>
        <span class="detail-value" :class="isRelevant ? 'relevant' : 'not-relevant'">
          {{ isRelevant ? 'Relevant' : 'Not Relevant' }}
        </span>
      </div>
      
      <div v-if="gradeReason && nodeType === 'GRADE'" class="detail-item">
        <span class="detail-label">Reason:</span>
        <span class="detail-value">{{ gradeReason }}</span>
      </div>
      
      <div v-if="answerText && nodeType === 'GENERATE'" class="detail-item">
        <span class="detail-label">Answer:</span>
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
    validator: (value) => Object.keys(NODE_TYPES).includes(value)
  },
  queryText: {
    type: String,
    default: ''
  },
  docCount: {
    type: Number,
    default: undefined
  },
  relevanceScore: {
    type: Number,
    default: undefined
  },
  isRelevant: {
    type: Boolean,
    default: undefined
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

const nodeConfig = computed(() => NODE_TYPES[props.nodeType] || {})

const relevanceIcon = computed(() => {
  if (props.isRelevant === undefined) return ''
  return props.isRelevant ? '✅' : '❌'
})

const isFailed = computed(() => {
  return props.nodeType === 'GRADE' && props.isRelevant === false
})

const hasDetails = computed(() => {
  if (props.nodeType === 'REWRITE' || props.nodeType === 'TRANSFORM') {
    return !!props.queryText
  }
  if (props.nodeType === 'GRADE') {
    return props.isRelevant !== undefined || !!props.gradeReason
  }
  if (props.nodeType === 'GENERATE') {
    return !!props.answerText
  }
  return false
})

const transformTypeLabel = computed(() => {
  if (!props.transformType) return ''
  return TRANSFORM_TYPES[props.transformType]?.label || props.transformType
})

const answerPreview = computed(() => {
  if (!props.answerText) return ''
  return props.answerText.length > 150 
    ? props.answerText.slice(0, 150) + '...' 
    : props.answerText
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
  border-radius: 8px;
  background: #fff;
  padding: 12px 16px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.node-trace-card:hover {
  border-color: #409eff;
}

.node-trace-card.failed {
  border-color: #f56c6c;
  background: #fef0f0;
}

.node-trace-card.expanded {
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
}

.card-header {
  display: flex;
  align-items: center;
  gap: 8px;
}

.node-icon {
  font-size: 16px;
}

.node-label {
  font-weight: 600;
  color: #1f2937;
}

.doc-count {
  font-size: 12px;
  color: #6b7280;
  background: #f3f4f6;
  padding: 2px 8px;
  border-radius: 4px;
  margin-left: auto;
}

.relevance-badge {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-left: auto;
}

.relevance-badge.relevant {
  color: #10b981;
}

.relevance-badge.not-relevant {
  color: #ef4444;
}

.relevance-icon {
  font-size: 14px;
}

.relevance-score {
  font-size: 12px;
  font-weight: 500;
}

.expand-arrow {
  color: #9ca3af;
  margin-left: 8px;
}

.card-details {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid #e4e7ed;
}

.detail-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 8px;
}

.detail-item:last-child {
  margin-bottom: 0;
}

.detail-label {
  font-size: 12px;
  color: #6b7280;
  font-weight: 500;
}

.detail-value {
  font-size: 14px;
  color: #374151;
}

.detail-value.relevant {
  color: #10b981;
}

.detail-value.not-relevant {
  color: #ef4444;
}

.answer-preview {
  line-height: 1.5;
  white-space: pre-wrap;
}
</style>
