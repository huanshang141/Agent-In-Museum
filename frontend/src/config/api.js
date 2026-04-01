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
        { name: 'message', label: '消息内容', type: 'textarea', required: true },
        { name: 'rerank_provider', label: '重排服务商 (可选)', type: 'text', required: false },
        { name: 'rerank_model', label: '重排模型 (可选)', type: 'text', required: false },
        { name: 'rerank_top_n', label: '重排Top N (可选)', type: 'number', required: false },
        { name: 'rerank_timeout_ms', label: '重排超时毫秒 (可选)', type: 'number', required: false }
      ]
    }
  ],
  debug: [
    {
      id: 'tokenize',
      name: '文本分词',
      method: 'POST',
      path: '/api/v1/debug/tokenize',
      requiresAuth: true,
      fields: [
        { name: 'text', label: '文本', type: 'textarea', required: true },
        { name: 'mode', label: '模式', type: 'text', required: false, default: 'precise' }
      ]
    },
    {
      id: 'ask_debug',
      name: '调试聊天',
      method: 'POST',
      path: '/api/v1/debug/ask-debug',
      requiresAuth: true,
      fields: [
        { name: 'session_id', label: '会话ID', type: 'text', required: true },
        { name: 'message', label: '消息内容', type: 'textarea', required: true },
        { name: 'rerank_provider', label: '重排服务商 (可选)', type: 'text', required: false },
        { name: 'rerank_model', label: '重排模型 (可选)', type: 'text', required: false },
        { name: 'rerank_top_n', label: '重排Top N (可选)', type: 'number', required: false },
        { name: 'rerank_timeout_ms', label: '重排超时毫秒 (可选)', type: 'number', required: false }
      ]
    }
  ]
}

export const tabs = [
  { key: 'auth', label: '认证', icon: 'User' },
  { key: 'exhibits', label: '展品', icon: 'Collection' },
  { key: 'chat', label: '聊天', icon: 'ChatDotRound' },
  { key: 'debug', label: '调试', icon: 'Tools' }
]
