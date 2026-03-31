<template>
  <section class="question-workbench">
    <header class="workbench-header">
      <h3>问题工作台</h3>
      <p>输入真实问题，或套用模板后再调整语义，观察检索链路差异。</p>
    </header>

    <div class="workbench-controls">
      <el-select
        v-model="selectedTemplateId"
        clearable
        placeholder="可选：套用问题模板"
        data-test="template-select"
        @change="onTemplateChange"
      >
        <el-option
          v-for="template in templates"
          :key="template.id"
          :label="template.label"
          :value="template.id"
        />
      </el-select>

      <el-input
        v-model="query"
        type="textarea"
        :rows="5"
        resize="vertical"
        placeholder="例如：四羊方尊在商代礼制中的象征意义是什么？"
      />

      <div class="actions">
        <el-button type="primary" data-test="submit-btn" :disabled="!canSubmit" @click="onSubmit">
          运行实验
        </el-button>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  templates: {
    type: Array,
    default: () => []
  }
})

const emit = defineEmits(['submit'])

const query = ref('')
const selectedTemplateId = ref('')
const canSubmit = computed(() => query.value.trim().length > 0)

function onTemplateChange(templateId) {
  const selected = props.templates.find((item) => item.id === templateId)
  if (!selected) {
    return
  }
  query.value = selected.query
}

function onSubmit() {
  const trimmedQuery = query.value.trim()
  if (!trimmedQuery) {
    return
  }

  emit('submit', {
    query: trimmedQuery,
    templateId: selectedTemplateId.value || null
  })
}
</script>

<style scoped>
.question-workbench {
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  background: #fff;
  padding: 16px;
}

.workbench-header h3 {
  margin: 0;
  font-size: 18px;
  color: #1f2937;
}

.workbench-header p {
  margin: 6px 0 0;
  color: #4b5563;
  font-size: 14px;
}

.workbench-controls {
  margin-top: 14px;
  display: grid;
  gap: 12px;
}

.actions {
  display: flex;
  justify-content: flex-end;
}
</style>
