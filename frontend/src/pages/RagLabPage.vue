<template>
  <section class="rag-lab-page">
    <h2>RAG实验台</h2>
    <p>从提问到发起实验，先在问题工作台模拟真实问答流程。</p>
    <QuestionWorkbench :templates="RAG_LAB_TEMPLATES" @submit="handleQuestionSubmit" />

    <section v-if="latestSubmission" class="submission-shell" data-test="latest-submission">
      <h3>最近一次提交</h3>
      <pre>{{ JSON.stringify(latestSubmission, null, 2) }}</pre>
    </section>
  </section>
</template>

<script setup>
import { ref } from 'vue'
import QuestionWorkbench from '../components/rag-lab/QuestionWorkbench.vue'
import { RAG_LAB_TEMPLATES } from '../config/ragLabTemplates'

const latestSubmission = ref(null)

function handleQuestionSubmit(payload) {
  latestSubmission.value = payload
}
</script>

<style scoped>
.rag-lab-page {
  border: 1px solid #ebeef5;
  border-radius: 8px;
  background: #fff;
  padding: 16px;
}

h2 {
  margin: 0 0 8px;
  font-size: 20px;
  color: #303133;
}

p {
  margin: 0;
  color: #606266;
}

.submission-shell {
  margin-top: 16px;
  border: 1px dashed #dcdfe6;
  border-radius: 8px;
  background: #fafafa;
  padding: 12px;
}

.submission-shell h3 {
  margin: 0 0 8px;
  font-size: 14px;
  color: #303133;
}

.submission-shell pre {
  margin: 0;
  color: #606266;
  font-size: 12px;
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
