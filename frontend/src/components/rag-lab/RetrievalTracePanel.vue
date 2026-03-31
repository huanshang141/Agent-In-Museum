<template>
  <section class="retrieval-trace-panel">
    <header>
      <h3>检索链路追踪</h3>
      <p>按阶段查看 Dense/Sparse/RRF/Rerank/Final 的命中变化。</p>
    </header>

    <el-steps :active="activeStageIndex" finish-status="success" simple class="trace-steps">
      <el-step v-for="stage in stageDefs" :key="stage.key" :title="stage.title" />
    </el-steps>

    <div class="stage-switcher">
      <el-button
        v-for="(stage, index) in stageDefs"
        :key="stage.key"
        size="small"
        :type="index === activeStageIndex ? 'primary' : 'default'"
        :data-test="`stage-btn-${stage.key}`"
        @click="activeStageIndex = index"
      >
        {{ stage.title }} ({{ stageRows(stage.key).length }})
      </el-button>
    </div>

    <p class="stage-meta" data-test="active-stage-meta">
      当前阶段文档: {{ activeDocumentIds || '无' }}
    </p>

    <StageResultTable :rows="activeRows" />
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'
import StageResultTable from './StageResultTable.vue'

const props = defineProps({
  trace: {
    type: Object,
    default: () => ({})
  }
})

const stageDefs = [
  { key: 'dense', title: 'Dense' },
  { key: 'sparse', title: 'Sparse' },
  { key: 'rrf', title: 'RRF' },
  { key: 'rerank', title: 'Rerank' },
  { key: 'final_context', title: 'Final' }
]

const activeStageIndex = ref(0)

function stageRows(stageKey) {
  const rows = props.trace?.[stageKey]
  return Array.isArray(rows) ? rows : []
}

const activeRows = computed(() => {
  return stageRows(stageDefs[activeStageIndex.value].key)
})

const activeDocumentIds = computed(() => {
  return activeRows.value.map((row) => row.document_id ?? row.id).filter(Boolean).join(', ')
})
</script>

<style scoped>
.retrieval-trace-panel {
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  background: #fff;
  padding: 16px;
}

header h3 {
  margin: 0;
  color: #1f2937;
  font-size: 18px;
}

header p {
  margin: 6px 0 0;
  color: #4b5563;
  font-size: 14px;
}

.trace-steps {
  margin-top: 12px;
}

.stage-switcher {
  margin: 12px 0;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.stage-meta {
  margin: 0 0 10px;
  color: #4b5563;
  font-size: 13px;
}
</style>
