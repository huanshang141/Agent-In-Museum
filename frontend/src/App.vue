<template>
  <div class="app-container">
    <el-header class="app-header">
      <div class="header-content">
        <h1 class="title">MuseAI API测试工具</h1>
        
        <div class="config-section">
          <el-input
            v-model="baseURL"
            placeholder="API Base URL"
            style="width: 300px"
            size="small"
          >
            <template #prefix>🔧</template>
          </el-input>
          
          <el-tag v-if="token" type="success" size="small">
            已登录
          </el-tag>
          <el-tag v-else type="info" size="small">
            未登录
          </el-tag>
          
          <el-button 
            v-if="token" 
            type="danger" 
            size="small"
            @click="clearToken"
          >
            清除Token
          </el-button>
        </div>
      </div>
    </el-header>
    
    <el-main class="app-main">
      <div class="page-switch">
        <button
          type="button"
          class="page-switch-btn"
          :class="{ active: activePage === 'api' }"
          @click="activePage = 'api'"
        >
          API测试
        </button>
        <button
          type="button"
          class="page-switch-btn"
          :class="{ active: activePage === 'rag-lab' }"
          @click="activePage = 'rag-lab'"
        >
          RAG实验台
        </button>
      </div>

      <template v-if="activePage === 'api'">
        <el-tabs v-model="activeTab" type="border-card">
          <el-tab-pane
            v-for="tab in tabs"
            :key="tab.key"
            :label="tab.label"
            :name="tab.key"
          >
            <div class="endpoints-list">
              <ApiTestCard
                v-for="endpoint in apiEndpoints[tab.key]"
                :key="endpoint.id"
                :endpoint="endpoint"
              />
            </div>
          </el-tab-pane>
        </el-tabs>
      </template>
      <template v-else>
        <RagLabPage />
      </template>
    </el-main>
    
    <el-footer class="app-footer">
      <p>MuseAI Backend API Tester - Vue 3 + Element Plus</p>
    </el-footer>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import ApiTestCard from './components/ApiTestCard.vue'
import RagLabPage from './pages/RagLabPage.vue'
import { apiEndpoints, tabs } from './config/api.js'
import { tokenManager } from './utils/request.js'

const activePage = ref('api')
const activeTab = ref('auth')

const baseURL = ref(tokenManager.getBaseURL())

watch(baseURL, (newVal) => {
  tokenManager.setBaseURL(newVal)
})

const token = computed(() => tokenManager.getToken())

const clearToken = () => {
  tokenManager.removeToken()
  ElMessage.success('Token已清除')
}
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
  background: #f0f2f5;
}

.app-container {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.app-header {
  background: #fff;
  box-shadow: 0 2px 8px rgba(0,0,0,0.1);
  position: sticky;
  top: 0;
  z-index: 100;
  height: auto !important;
  padding: 16px 0;
}

.header-content {
  max-width: 1200px;
  margin: 0 auto;
  padding: 0 20px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 16px;
}

.title {
  font-size: 24px;
  color: #409EFF;
  margin: 0;
}

.config-section {
  display: flex;
  align-items: center;
  gap: 12px;
}

.app-main {
  flex: 1;
  max-width: 1200px;
  width: 100%;
  margin: 0 auto;
  padding: 20px;
}

.page-switch {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;
}

.page-switch-btn {
  border: 1px solid #dcdfe6;
  background: #fff;
  color: #606266;
  border-radius: 4px;
  padding: 6px 12px;
  cursor: pointer;
  font-size: 14px;
}

.page-switch-btn.active {
  color: #fff;
  border-color: #409eff;
  background: #409eff;
}

.endpoints-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.app-footer {
  background: #fff;
  text-align: center;
  padding: 20px;
  color: #909399;
  font-size: 14px;
  border-top: 1px solid #ebeef5;
}

@media (max-width: 768px) {
  .header-content {
    flex-direction: column;
    align-items: flex-start;
  }
  
  .config-section {
    width: 100%;
    flex-wrap: wrap;
  }
  
  .config-section .el-input {
    width: 100% !important;
  }
}
</style>
