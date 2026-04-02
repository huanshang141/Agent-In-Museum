<template>
  <section class="session-selector">
    <header class="selector-header">
      <h4>Session</h4>
    </header>

    <div v-if="loading" class="selector-content loading-state">
      <el-icon class="is-loading" :size="24">
        <Loading />
      </el-icon>
      <span>Loading sessions...</span>
    </div>

    <div v-else-if="sessions.length === 0" class="selector-content empty-state">
      <p>No test sessions yet.</p>
      <el-button type="primary" @click="handleCreate">Create Test Session</el-button>
    </div>

    <div v-else class="selector-content">
      <el-select
        v-model="selectedSessionId"
        placeholder="Select a session"
        style="width: 100%"
        data-test="session-select"
      >
        <el-option
          v-for="session in sessions"
          :key="session.id"
          :label="formatSessionLabel(session)"
          :value="session.id"
        />
      </el-select>
      <el-button @click="handleCreate" data-test="create-session-btn">
        <el-icon><Plus /></el-icon>
      </el-button>
    </div>

    <el-dialog
      v-model="createDialogVisible"
      title="Create Test Session"
      width="400px"
      :close-on-click-modal="false"
    >
      <el-form :model="createForm" label-width="100px">
        <el-form-item label="Name">
          <el-input
            v-model="createForm.name"
            placeholder="Optional: session name"
            data-test="session-name-input"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialogVisible = false">Cancel</el-button>
        <el-button type="primary" :loading="creating" @click="confirmCreate" data-test="confirm-create-btn">
          Create
        </el-button>
      </template>
    </el-dialog>
  </section>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Loading, Plus } from '@element-plus/icons-vue'
import { fetchChatSessions, createChatSession } from '../../services/multiTurnRagApi'

const selectedSessionId = defineModel()
const sessions = ref([])
const loading = ref(false)
const createDialogVisible = ref(false)
const creating = ref(false)
const createForm = ref({
  name: ''
})

async function loadSessions() {
  loading.value = true
  try {
    sessions.value = await fetchChatSessions()
  } catch (error) {
    ElMessage.error('Failed to load sessions: ' + (error.message || 'Unknown error'))
  } finally {
    loading.value = false
  }
}

function handleCreate() {
  createForm.value.name = ''
  createDialogVisible.value = true
}

async function confirmCreate() {
  creating.value = true
  try {
    await createChatSession({ name: createForm.value.name || undefined })
    createDialogVisible.value = false
    ElMessage.success('Session created successfully')
    await loadSessions()
  } catch (error) {
    ElMessage.error('Failed to create session: ' + (error.message || 'Unknown error'))
  } finally {
    creating.value = false
  }
}

function formatSessionLabel(session) {
  if (session.name) {
    return `${session.name} (${session.id.slice(0, 8)})`
  }
  return session.id.slice(0, 12)
}

onMounted(() => {
  loadSessions()
})
</script>

<style scoped>
.session-selector {
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  background: #fff;
  padding: 16px;
}

.selector-header h4 {
  margin: 0;
  font-size: 16px;
  color: #1f2937;
}

.selector-content {
  margin-top: 12px;
}

.selector-content:not(.loading-state):not(.empty-state) {
  display: flex;
  gap: 8px;
  align-items: center;
}

.loading-state,
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 24px;
  color: #6b7280;
  gap: 12px;
}

.loading-state .is-loading {
  animation: rotating 2s linear infinite;
}

@keyframes rotating {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}
</style>
