<template>
  <div class="attempt-group" :class="{ failed: isRelevant === false }">
    <div class="attempt-header" tabindex="0" role="button" @click="toggleExpand" @keyup.enter="toggleExpand" @keyup.space="toggleExpand" :aria-expanded="expanded">
      <span class="attempt-icon">{{ relevanceIcon }}</span>
      <span class="attempt-label">Attempt {{ attemptNumber }}</span>
      <span v-if="relevanceScore !== undefined" class="attempt-score">
        Score: {{ relevanceScore.toFixed(2) }}
      </span>
      <span class="expand-icon">
        <el-icon><component :is="expanded ? ArrowUp : ArrowDown" /></el-icon>
      </span>
    </div>

    <div v-show="expanded" class="attempt-nodes">
      <NodeTraceCard
        v-if="rewrittenQuery"
        node-type="REWRITE"
        :query-text="rewrittenQuery"
        :transform-type="transformType"
      />
      <NodeTraceCard
        node-type="RETRIEVE"
        :query-text="query"
        :doc-count="retrievedCount"
      />
      <NodeTraceCard
        node-type="GRADE"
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
  originalQuery: {
    type: String,
    default: ''
  },
  rewrittenQuery: {
    type: String,
    default: null
  },
  retrievedCount: {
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
  showRewrite: {
    type: Boolean,
    default: false
  }
})

const expanded = ref(true)

const relevanceIcon = computed(() => {
  if (props.isRelevant === undefined) return '❓'
  return props.isRelevant ? '✅' : '❌'
})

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

.attempt-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 16px;
  background: #f5f7fa;
  cursor: pointer;
  transition: background 0.2s ease;
}

.attempt-header:hover {
  background: #ebeef5;
}

.failed .attempt-header {
  background: #fef0f0;
}

.failed .attempt-header:hover {
  background: #fde2e2;
}

.attempt-icon {
  font-size: 16px;
}

.attempt-label {
  font-weight: 600;
  color: #1f2937;
}

.attempt-score {
  font-size: 12px;
  color: #6b7280;
  background: #f3f4f6;
  padding: 2px 8px;
  border-radius: 4px;
}

.expand-icon {
  margin-left: auto;
  color: #9ca3af;
}

.attempt-nodes {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
</style>
