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
    const status = error?.response?.status
    const message = error.response?.data?.detail || error.message || '请求失败'
    const isRagTraceEndpointUnavailable =
      Boolean(error.config?.ragLabSilentOnNotFound) && (status === 404 || status === 405)

    if (!error.config?.suppressErrorToast && !isRagTraceEndpointUnavailable) {
      ElMessage.error(message)
    }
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
