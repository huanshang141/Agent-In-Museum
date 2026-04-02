<template>
  <div v-if="transformType" class="transform-badge">
    <div class="connector-line"></div>
    <div class="badge-content">
      <span class="transform-icon" aria-hidden="true">🔄</span>
      <span class="transform-label">TRANSFORM: {{ transformLabel }}</span>
      <span v-if="newQuery" class="new-query">{{ truncatedQuery }}</span>
    </div>
    <div class="connector-line"></div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { TRANSFORM_TYPES } from '../../config/multiTurnRagConfig'

const props = defineProps({
  transformType: {
    type: String,
    default: ''
  },
  newQuery: {
    type: String,
    default: ''
  }
})

const transformLabel = computed(() => {
  if (!props.transformType) return ''
  return TRANSFORM_TYPES[props.transformType]?.label || props.transformType
})

const truncatedQuery = computed(() => {
  if (!props.newQuery) return ''
  return props.newQuery.length > 40 
    ? props.newQuery.slice(0, 40) + '...' 
    : props.newQuery
})
</script>

<style scoped>
.transform-badge {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin: 8px 0;
}

.connector-line {
  width: 2px;
  height: 16px;
  background: #f59e0b;
}

.badge-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 12px 16px;
  background: #fffbeb;
  border: 1px solid #fcd34d;
  border-radius: 8px;
  gap: 4px;
}

.transform-icon {
  font-size: 20px;
}

.transform-label {
  font-size: 12px;
  font-weight: 600;
  color: #92400e;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.new-query {
  font-size: 13px;
  color: #78350f;
  text-align: center;
  max-width: 300px;
}
</style>
