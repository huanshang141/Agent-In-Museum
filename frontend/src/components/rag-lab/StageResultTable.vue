<template>
  <el-table :data="normalizedRows" size="small" stripe empty-text="该阶段暂无检索结果">
    <el-table-column prop="rank" label="#" width="70" />
    <el-table-column prop="document_id" label="Document ID" min-width="170" />
    <el-table-column prop="score" label="Score" width="110" />
    <el-table-column prop="content" label="Snippet" min-width="260" />
  </el-table>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  rows: {
    type: Array,
    default: () => []
  }
})

const normalizedRows = computed(() => {
  return props.rows.map((row, index) => ({
    rank: row.rank ?? index + 1,
    document_id: row.document_id ?? row.id ?? '-',
    score: typeof row.score === 'number' ? row.score.toFixed(3) : '-',
    content: row.content ?? row.text ?? row.chunk ?? '-'
  }))
})
</script>
