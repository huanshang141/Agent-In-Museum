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
  if (field.default !== undefined) {
    formData[field.name] = field.default
  } else if (field.type === 'number') {
    formData[field.name] = null
  } else {
    formData[field.name] = ''
  }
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

    // 处理路径参数，并清理空值
    props.endpoint.fields.forEach(field => {
      if (url.includes(`{${field.name}}`)) {
        url = url.replace(`{${field.name}}`, data[field.name])
        delete data[field.name]
      } else if (field.type === 'number' && (data[field.name] === null || data[field.name] === '')) {
        delete data[field.name]
      } else if (data[field.name] === '') {
        data[field.name] = null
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
