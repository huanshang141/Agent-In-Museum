<template>
  <el-drawer
    :model-value="visible"
    :teleported="false"
    size="70%"
    title="运行结果对比"
    @close="emit('update:visible', false)"
  >
    <div class="compare-grid">
      <section class="run-column" data-test="compare-left">
        <h4>运行 A</h4>
        <p class="meta">问题：{{ normalizeText(leftRun?.query) }}</p>
        <p class="meta">模板：{{ normalizeText(leftRun?.templateId) }}</p>
        <p class="meta">延迟：{{ normalizeLatency(leftRun?.latency_ms) }}</p>
        <p class="meta">时间：{{ normalizeText(leftRun?.submitted_at) }}</p>
        <article class="answer">{{ normalizeText(leftRun?.answer) }}</article>
      </section>

      <section class="run-column" data-test="compare-right">
        <h4>运行 B</h4>
        <p class="meta">问题：{{ normalizeText(rightRun?.query) }}</p>
        <p class="meta">模板：{{ normalizeText(rightRun?.templateId) }}</p>
        <p class="meta">延迟：{{ normalizeLatency(rightRun?.latency_ms) }}</p>
        <p class="meta">时间：{{ normalizeText(rightRun?.submitted_at) }}</p>
        <article class="answer">{{ normalizeText(rightRun?.answer) }}</article>
      </section>
    </div>
  </el-drawer>
</template>

<script setup>
defineProps({
  visible: {
    type: Boolean,
    default: false
  },
  leftRun: {
    type: Object,
    default: null
  },
  rightRun: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['update:visible'])

function normalizeText(value) {
  const text = String(value ?? '').trim()
  return text || '-'
}

function normalizeLatency(value) {
  return typeof value === 'number' ? `${value}ms` : '-'
}
</script>

<style scoped>
.compare-grid {
  display: grid;
  gap: 12px;
}

.run-column {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 12px;
}

.run-column h4 {
  margin: 0 0 8px;
  color: #1f2937;
}

.meta {
  margin: 0 0 6px;
  color: #4b5563;
  font-size: 13px;
}

.answer {
  margin-top: 10px;
  border-top: 1px dashed #dcdfe6;
  padding-top: 10px;
  color: #111827;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-word;
}

@media (min-width: 1024px) {
  .compare-grid {
    grid-template-columns: 1fr 1fr;
  }
}
</style>
