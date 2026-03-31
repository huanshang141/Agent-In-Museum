<template>
  <section class="rag-lab-page">
    <h2>RAG实验台</h2>
    <p>从提问到发起实验，先在问题工作台模拟真实问答流程。</p>
    <QuestionWorkbench :templates="RAG_LAB_TEMPLATES" @submit="handleQuestionSubmit" />
  </section>
</template>

<script setup>
import QuestionWorkbench from '../components/rag-lab/QuestionWorkbench.vue'
import { RAG_LAB_TEMPLATES } from '../config/ragLabTemplates'

function handleQuestionSubmit(payload) {
  return payload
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
</style>
