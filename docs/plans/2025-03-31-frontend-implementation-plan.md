# MuseAI API测试前端实施计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 创建一个基于Vue 3 + Element Plus的单页面API测试工具，用于验证MuseAI后端所有API端点

**Architecture:** 使用Vite构建工具，Element Plus组件库提供UI，Axios处理HTTP请求并自动注入JWT Token。采用卡片式布局展示每个API端点的测试表单。

**Tech Stack:** Vue 3 (Composition API), Element Plus, Vite, Axios

---

## 任务清单

### Task 1: 初始化前端项目

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/vite.config.js`
- Create: `frontend/index.html`
- Create: `frontend/.gitignore`

**Step 1: 创建package.json**

```json
{
  "name": "museai-api-tester",
  "version": "1.0.0",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "vue": "^3.4.0",
    "element-plus": "^2.5.0",
    "axios": "^1.6.0"
  },
  "devDependencies": {
    "@vitejs/plugin-vue": "^5.0.0",
    "vite": "^5.0.0"
  }
}
```

**Step 2: 创建vite.config.js**

```javascript
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      }
    }
  }
})
```

**Step 3: 创建index.html**

```html
<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <link rel="icon" type="image/svg+xml" href="/vite.svg" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>MuseAI API测试工具</title>
  </head>
  <body>
    <div id="app"></div>
    <script type="module" src="/src/main.js"></script>
  </body>
</html>
```

**Step 4: 创建.gitignore**

```
node_modules
/dist
*.local
```

**Step 5: 安装依赖**

Run: `cd frontend && npm install`
Expected: 成功安装所有依赖

**Step 6: Commit**

```bash
git add frontend/
git commit -m "feat: init frontend project with Vue 3 + Vite + Element Plus"
```

---

### Task 2: 配置Axios和Token管理

**Files:**
- Create: `frontend/src/utils/request.js`

**Step 1: 创建请求工具**

```javascript
import axios from 'axios'
import { ElMessage } from 'element-plus'

const request = axios.create({
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json'
  }
})

// 请求拦截器 - 自动添加Token
request.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('museai_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    
    // 添加baseURL
    const baseURL = localStorage.getItem('museai_base_url') || 'http://localhost:8000'
    config.baseURL = baseURL
    
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// 响应拦截器 - 统一错误处理
request.interceptors.response.use(
  (response) => {
    return response.data
  },
  (error) => {
    const message = error.response?.data?.detail || error.message || '请求失败'
    ElMessage.error(message)
    return Promise.reject(error)
  }
)

export default request

// Token管理函数
export const tokenManager = {
  getToken() {
    return localStorage.getItem('museai_token')
  },
  
  setToken(token) {
    localStorage.setItem('museai_token', token)
  },
  
  removeToken() {
    localStorage.removeItem('museai_token')
  },
  
  getBaseURL() {
    return localStorage.getItem('museai_base_url') || 'http://localhost:8000'
  },
  
  setBaseURL(url) {
    localStorage.setItem('museai_base_url', url)
  }
}
```

**Step 2: Commit**

```bash
git add frontend/src/utils/request.js
git commit -m "feat: add axios request utility with token management"
```

---

### Task 3: 创建API端点配置

**Files:**
- Create: `frontend/src/config/api.js`

**Step 1: 定义所有API端点**

```javascript
export const apiEndpoints = {
  auth: [
    {
      id: 'register',
      name: '用户注册',
      method: 'POST',
      path: '/api/v1/auth/register',
      requiresAuth: false,
      fields: [
        { name: 'username', label: '用户名', type: 'text', required: true },
        { name: 'email', label: '邮箱', type: 'email', required: true },
        { name: 'password', label: '密码', type: 'password', required: true }
      ]
    },
    {
      id: 'login',
      name: '用户登录',
      method: 'POST',
      path: '/api/v1/auth/login',
      requiresAuth: false,
      fields: [
        { name: 'username', label: '用户名', type: 'text', required: true },
        { name: 'password', label: '密码', type: 'password', required: true }
      ]
    }
  ],
  exhibits: [
    {
      id: 'list_exhibits',
      name: '获取展品列表',
      method: 'GET',
      path: '/api/v1/exhibits/',
      requiresAuth: false,
      fields: [
        { name: 'skip', label: '跳过数量', type: 'number', default: 0 },
        { name: 'limit', label: '限制数量', type: 'number', default: 100 }
      ]
    },
    {
      id: 'get_exhibit',
      name: '获取展品详情',
      method: 'GET',
      path: '/api/v1/exhibits/{exhibit_id}',
      requiresAuth: false,
      fields: [
        { name: 'exhibit_id', label: '展品ID', type: 'text', required: true }
      ]
    },
    {
      id: 'create_exhibit',
      name: '创建展品',
      method: 'POST',
      path: '/api/v1/exhibits/',
      requiresAuth: true,
      fields: [
        { name: 'name', label: '展品名称', type: 'text', required: true },
        { name: 'hall', label: '展厅', type: 'text', required: false },
        { name: 'description', label: '描述', type: 'textarea', required: false }
      ]
    }
  ],
  chat: [
    {
      id: 'create_session',
      name: '创建聊天会话',
      method: 'POST',
      path: '/api/v1/chat/sessions',
      requiresAuth: true,
      fields: [
        { name: 'exhibit_id', label: '展品ID (可选)', type: 'text', required: false },
        { name: 'title', label: '会话标题 (可选)', type: 'text', required: false }
      ]
    },
    {
      id: 'list_sessions',
      name: '获取会话列表',
      method: 'GET',
      path: '/api/v1/chat/sessions',
      requiresAuth: true,
      fields: []
    },
    {
      id: 'get_messages',
      name: '获取会话消息',
      method: 'GET',
      path: '/api/v1/chat/sessions/{session_id}/messages',
      requiresAuth: true,
      fields: [
        { name: 'session_id', label: '会话ID', type: 'text', required: true },
        { name: 'skip', label: '跳过数量', type: 'number', default: 0 },
        { name: 'limit', label: '限制数量', type: 'number', default: 100 }
      ]
    },
    {
      id: 'send_message',
      name: '发送聊天消息',
      method: 'POST',
      path: '/api/v1/chat/ask',
      requiresAuth: true,
      fields: [
        { name: 'session_id', label: '会话ID', type: 'text', required: true },
        { name: 'message', label: '消息内容', type: 'textarea', required: true }
      ]
    }
  ]
}

export const tabs = [
  { key: 'auth', label: '认证', icon: 'User' },
  { key: 'exhibits', label: '展品', icon: 'Collection' },
  { key: 'chat', label: '聊天', icon: 'ChatDotRound' }
]
```

**Step 2: Commit**

```bash
git add frontend/src/config/api.js
git commit -m "feat: add API endpoints configuration"
```

---

### Task 4: 创建API测试卡片组件

**Files:**
- Create: `frontend/src/components/ApiTestCard.vue`

**Step 1: 实现组件**

```vue
<template>
  <el-card class="api-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-tag :type="methodType" size="small" effect="dark">
            {{ endpoint.method }}
          </el-tag>
          <span class="path">{{ endpoint.path }}</span>
          <el-tag v-if="endpoint.requiresAuth" type="warning" size="small">
            需登录
          </el-tag>
        </div>
        <span class="name">{{ endpoint.name }}</span>
      </div>
    </template>
    
    <el-form :model="formData" label-position="top" size="small">
      <el-form-item 
        v-for="field in endpoint.fields" 
        :key="field.name"
        :label="field.label"
        :required="field.required"
      >
        <el-input
          v-if="field.type === 'textarea'"
          v-model="formData[field.name]"
          type="textarea"
          :rows="3"
          :placeholder="getPlaceholder(field)"
        />
        <el-input-number
          v-else-if="field.type === 'number'"
          v-model="formData[field.name]"
          :min="0"
          :placeholder="getPlaceholder(field)"
        />
        <el-input
          v-else
          v-model="formData[field.name]"
          :type="field.type"
          :placeholder="getPlaceholder(field)"
        />
      </el-form-item>
      
      <el-form-item>
        <el-button 
          type="primary" 
          @click="handleSubmit"
          :loading="loading"
        >
          发送请求
        </el-button>
      </el-form-item>
    </el-form>
    
    <el-collapse v-if="response">
      <el-collapse-item title="响应结果">
        <pre class="response-json">{{ formattedResponse }}</pre>
      </el-collapse-item>
    </el-collapse>
  </el-card>
</template>

<script setup>
import { ref, reactive, computed } from 'vue'
import { ElMessage } from 'element-plus'
import request from '../utils/request.js'
import { tokenManager } from '../utils/request.js'

const props = defineProps({
  endpoint: {
    type: Object,
    required: true
  }
})

const loading = ref(false)
const response = ref(null)

// 初始化表单数据
const formData = reactive({})
props.endpoint.fields.forEach(field => {
  formData[field.name] = field.default !== undefined ? field.default : ''
})

const methodType = computed(() => {
  const types = {
    'GET': 'success',
    'POST': 'primary',
    'PUT': 'warning',
    'DELETE': 'danger'
  }
  return types[props.endpoint.method] || 'info'
})

const formattedResponse = computed(() => {
  return JSON.stringify(response.value, null, 2)
})

const getPlaceholder = (field) => {
  if (field.default !== undefined) {
    return `默认值: ${field.default}`
  }
  return field.required ? '必填' : '可选'
}

const handleSubmit = async () => {
  // 检查必填字段
  for (const field of props.endpoint.fields) {
    if (field.required && !formData[field.name]) {
      ElMessage.warning(`请填写${field.label}`)
      return
    }
  }
  
  // 检查登录状态
  if (props.endpoint.requiresAuth && !tokenManager.getToken()) {
    ElMessage.warning('此接口需要登录，请先登录')
    return
  }
  
  loading.value = true
  response.value = null
  
  try {
    let url = props.endpoint.path
    const data = { ...formData }
    
    // 处理路径参数
    props.endpoint.fields.forEach(field => {
      if (url.includes(`{${field.name}}`)) {
        url = url.replace(`{${field.name}}`, data[field.name])
        delete data[field.name]
      }
    })
    
    // 处理查询参数
    let params = {}
    if (props.endpoint.method === 'GET') {
      params = data
    }
    
    const result = await request({
      method: props.endpoint.method,
      url,
      data: props.endpoint.method !== 'GET' ? data : undefined,
      params: props.endpoint.method === 'GET' ? params : undefined
    })
    
    response.value = result
    ElMessage.success('请求成功')
    
    // 如果是登录接口，自动保存token
    if (props.endpoint.id === 'login' && result.access_token) {
      tokenManager.setToken(result.access_token)
      ElMessage.success('登录成功，Token已保存')
    }
  } catch (error) {
    if (error.response?.data) {
      response.value = error.response.data
    }
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.api-card {
  margin-bottom: 16px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.path {
  font-family: monospace;
  font-size: 14px;
  color: #606266;
}

.name {
  font-size: 14px;
  color: #303133;
  font-weight: 500;
}

.response-json {
  background: #f5f7fa;
  padding: 12px;
  border-radius: 4px;
  font-family: monospace;
  font-size: 12px;
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-all;
}
</style>
```

**Step 2: Commit**

```bash
git add frontend/src/components/ApiTestCard.vue
git commit -m "feat: add ApiTestCard component"
```

---

### Task 5: 创建主应用组件

**Files:**
- Create: `frontend/src/App.vue`

**Step 1: 实现主组件**

```vue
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
import { apiEndpoints, tabs } from './config/api.js'
import { tokenManager } from './utils/request.js'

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
```

**Step 2: Commit**

```bash
git add frontend/src/App.vue
git commit -m "feat: add main App component with tabs and global config"
```

---

### Task 6: 创建入口文件

**Files:**
- Create: `frontend/src/main.js`

**Step 1: 创建入口文件**

```javascript
import { createApp } from 'vue'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import App from './App.vue'

const app = createApp(App)

// 注册所有图标
for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}

app.use(ElementPlus)
app.mount('#app')
```

**Step 2: 更新package.json添加图标库**

修改 `frontend/package.json` 的dependencies：

```json
"dependencies": {
  "vue": "^3.4.0",
  "element-plus": "^2.5.0",
  "axios": "^1.6.0",
  "@element-plus/icons-vue": "^2.3.0"
}
```

**Step 3: 重新安装依赖**

Run: `cd frontend && npm install`
Expected: 成功安装 @element-plus/icons-vue

**Step 4: Commit**

```bash
git add frontend/src/main.js frontend/package.json
git commit -m "feat: add entry file and icons support"
```

---

### Task 7: 创建前端README文档

**Files:**
- Create: `frontend/README.md`

**Step 1: 创建README**

```markdown
# MuseAI API测试工具

基于Vue 3 + Element Plus的API测试前端，用于验证MuseAI后端接口。

## 功能特性

- 🔐 支持所有认证接口测试（注册/登录）
- 🎨 支持所有展品接口测试（列表/详情/创建）
- 💬 支持所有聊天接口测试（会话/消息）
- 🔑 自动管理JWT Token
- 📱 响应式设计
- 🎯 实时显示请求响应

## 快速开始

### 安装依赖

```bash
npm install
```

### 开发模式

```bash
npm run dev
```

访问 http://localhost:5173

### 构建生产版本

```bash
npm run build
```

## 使用说明

1. **配置API地址**: 在页面顶部输入后端API地址（默认：http://localhost:8000）
2. **登录**: 在"认证"标签页使用登录接口获取Token
3. **测试API**: 切换到其他标签页测试需要认证的接口
4. **查看响应**: 每个API卡片下方会显示响应结果

## 技术栈

- Vue 3 (Composition API)
- Element Plus
- Vite
- Axios

## 项目结构

```
frontend/
├── src/
│   ├── components/
│   │   └── ApiTestCard.vue    # API测试卡片组件
│   ├── config/
│   │   └── api.js             # API端点配置
│   ├── utils/
│   │   └── request.js         # Axios封装
│   ├── App.vue                # 主组件
│   └── main.js                # 入口文件
├── index.html
├── package.json
└── vite.config.js
```

## 注意事项

- 需要先在本地启动后端服务
- 登录后会自动保存Token到localStorage
- 需要认证的接口会自动携带Token
```

**Step 2: Commit**

```bash
git add frontend/README.md
git commit -m "docs: add frontend README"
```

---

### Task 8: 联调测试

**Step 1: 启动后端服务**

确保后端服务在 http://localhost:8000 运行：

```bash
# 在项目根目录
docker-compose up -d  # 启动数据库等依赖
uv run uvicorn app.main:app --reload  # 启动API服务
```

**Step 2: 启动前端开发服务器**

```bash
cd frontend
npm run dev
```

Expected: 
- Vite开发服务器启动
- 控制台显示 http://localhost:5173

**Step 3: 功能验证**

1. 打开浏览器访问 http://localhost:5173
2. 测试用户注册：
   - 切换到"认证"标签
   - 填写username, email, password
   - 点击"发送请求"
   - Expected: 显示注册成功响应

3. 测试用户登录：
   - 填写刚才注册的账号密码
   - 点击"发送请求"
   - Expected: 显示登录成功，右上角显示"已登录"

4. 测试创建展品：
   - 切换到"展品"标签
   - 填写展品信息
   - 点击"发送请求"
   - Expected: 显示创建的展品信息

5. 测试获取展品列表：
   - 使用"获取展品列表"接口
   - Expected: 显示刚才创建的展品

**Step 4: Commit**

```bash
git commit -m "test: verify frontend works with backend API" --allow-empty
```

---

## 完成标准

✅ 所有文件创建完成  
✅ 前端可以正常启动  
✅ 可以成功测试所有API端点  
✅ Token自动管理正常工作  
✅ 响应式设计正常  

---

## 执行方式

**计划已保存到 `docs/plans/2025-03-31-frontend-implementation-plan.md`**

### 执行选项：

**1. Subagent-Driven（本会话）**
- 我可以在本会话中逐个任务执行
- 每个任务使用subagent完成
- 任务间进行代码审查

**2. Parallel Session（新会话）**
- 在新会话中使用 executing-plans skill
- 批量执行任务，带有检查点

**请选择执行方式**
