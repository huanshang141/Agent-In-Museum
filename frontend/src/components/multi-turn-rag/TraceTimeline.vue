<template>
  <section class="trace-timeline">
    <div class="timeline-header">
      <h4>Retrieval Trace</h4>
      <div class="timeline-summary">
        <span class="summary-item">
          <span class="summary-label">Attempts:</span>
          <span class="summary-value">{{ attemptsUsed }}</span>
        </span>
        <span v-if="finalRelevanceScore !== undefined" class="summary-item">
          <span class="summary-label">Final Relevance:</span>
          <span class="summary-value">{{ finalRelevanceScore.toFixed(2) }}</span>
        </span>
      </div>
    </div>

    <div v-if="loading" class="loading-state">
      <el-icon class="loading-icon" :size="32">
        <Loading />
      </el-icon>
      <span class="loading-text">Processing retrieval...</span>
    </div>

    <div v-else-if="!trace || trace.length === 0" class="empty-state">
      <span class="empty-icon">📭</span>
      <span class="empty-text">No retrieval trace available</span>
    </div>

    <div v-else class="timeline-content">
      <template v-for="(attempt, index) in trace" :key="index">
        <AttemptGroup
          :attempt-number="index + 1"
          :query="attempt.query"
          :original-query="attempt.original_query"
          :rewritten-query="attempt.rewritten_query"
          :retrieved-count="attempt.retrievedCount"
          :relevance-score="attempt.relevanceScore"
          :is-relevant="attempt.isRelevant"
          :grade-reason="attempt.gradeReason"
          :transform-type="attempt.transform_type"
        />
        
        <TransformBadge
          v-if="shouldShowTransform(index)"
          :transform-type="trace[index + 1]?.transform_type"
          :new-query="trace[index + 1]?.query"
        />
        
        <div v-if="index < trace.length - 1 && !shouldShowTransform(index)" class="connector-line"></div>
      </template>

      <div v-if="finalAnswer" class="generate-node">
        <div class="connector-line"></div>
        <NodeTraceCard
          node-type="GENERATE"
          :answer-text="finalAnswer"
        />
      </div>
    </div>
  </section>
</template>

<script setup>
import { Loading } from '@element-plus/icons-vue'
import AttemptGroup from './AttemptGroup.vue'
import TransformBadge from './TransformBadge.vue'
import NodeTraceCard from './NodeTraceCard.vue'

const props = defineProps({
  trace: {
    type: Array,
    default: () => []
  },
  finalAnswer: {
    type: String,
    default: ''
  },
  attemptsUsed: {
    type: Number,
    default: 0
  },
  finalRelevanceScore: {
    type: Number,
    default: undefined
  },
  loading: {
    type: Boolean,
    default: false
  }
})

function shouldShowTransform(index) {
  const currentAttempt = props.trace[index]
  const nextAttempt = props.trace[index + 1]
  return currentAttempt && 
         currentAttempt.isRelevant === false && 
         nextAttempt && 
         nextAttempt.transformType
}
</script>

<style scoped>
.trace-timeline {
  background: #f9fafb;
  border-radius: 12px;
  padding: 16px;
  border: 1px solid #e5e7eb;
}

.timeline-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid #e5e7eb;
}

.timeline-header h4 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: #1f2937;
}

.timeline-summary {
  display: flex;
  gap: 16px;
}

.summary-item {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
}

.summary-label {
  color: #6b7280;
}

.summary-value {
  font-weight: 600;
  color: #374151;
}

.loading-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 32px;
  gap: 12px;
}

.loading-icon {
  animation: spin 1s linear infinite;
  color: #409eff;
}

.loading-text {
  color: #6b7280;
  font-size: 14px;
}

@keyframes spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 32px;
  gap: 8px;
}

.empty-icon {
  font-size: 32px;
}

.empty-text {
  color: #9ca3af;
  font-size: 14px;
}

.timeline-content {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.connector-line {
  width: 2px;
  height: 16px;
  background: #d1d5db;
  margin: 0 auto;
}

.generate-node {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-top: 8px;
}
</style>
