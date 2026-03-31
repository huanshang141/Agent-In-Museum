# MuseAI API验证前端设计文档

**日期**: 2025-03-31  
**状态**: 已批准  
**作者**: AI Assistant

---

## 1. 项目背景

MuseAI是一个基于FastAPI构建的AI博物馆导览后端服务，提供JWT认证、展品管理和RAG聊天功能。为了便于验证API功能，需要开发一个简单的前端页面用于接口测试。

---

## 2. 目标

创建一个单页面API测试工具，支持：
- 测试所有后端API端点
- 自动管理JWT Token
- 展示请求/响应详情
- 简洁直观的操作界面

---

## 3. 技术选型

### 3.1 前端框架
- **Vue 3** (Composition API) - 现代化、响应式
- **Element Plus** - 成熟的Vue组件库，表单组件丰富

### 3.2 构建工具
- **Vite** - 快速开发服务器，现代化构建

### 3.3 HTTP客户端
- **Axios** - 功能完善，拦截器支持Token自动注入

---

## 4. 功能设计

### 4.1 页面结构

```
┌─────────────────────────────────────────────┐
│  🔧 API Base URL: http://localhost:8000     │
├─────────────────────────────────────────────┤
│  [认证] [展品] [聊天]                        │
├─────────────────────────────────────────────┤
│  各API测试卡片区域                           │
└─────────────────────────────────────────────┘
```

### 4.2 全局配置区
- **API Base URL**: 可配置的API基础地址
- **当前Token**: 显示已登录状态，提供清除按钮

### 4.3 标签页分组

#### 认证标签 (Auth)
1. **POST /api/v1/auth/register**
   - 输入：username, email, password
   - 输出：用户信息

2. **POST /api/v1/auth/login**
   - 输入：username, password
   - 输出：access_token (自动保存)

#### 展品标签 (Exhibits)
1. **GET /api/v1/exhibits/**
   - 输入：skip, limit (分页参数)
   - 输出：展品列表
   - 认证：否

2. **GET /api/v1/exhibits/{exhibit_id}**
   - 输入：exhibit_id
   - 输出：展品详情
   - 认证：否

3. **POST /api/v1/exhibits/**
   - 输入：name, hall, description
   - 输出：创建的展品
   - 认证：需要

#### 聊天标签 (Chat)
1. **POST /api/v1/chat/sessions**
   - 输入：exhibit_id (可选), title (可选)
   - 输出：会话信息
   - 认证：需要

2. **GET /api/v1/chat/sessions**
   - 输入：无
   - 输出：当前用户的所有会话
   - 认证：需要

3. **GET /api/v1/chat/sessions/{session_id}/messages**
   - 输入：session_id, skip, limit
   - 输出：消息列表
   - 认证：需要

4. **POST /api/v1/chat/ask**
   - 输入：session_id, message
   - 输出：AI回答
   - 认证：需要

### 4.4 测试卡片组件

每个API测试卡片包含：
- **标题栏**: HTTP方法 + 路径 + 认证标识
- **请求区**: 动态表单输入
- **操作区**: 发送请求按钮
- **响应区**: 折叠面板，显示格式化JSON响应

---

## 5. Token管理策略

### 5.1 存储
- 登录成功后自动保存到localStorage
- Key: `museai_token`

### 5.2 自动注入
- Axios请求拦截器自动添加Authorization头
- 格式：`Bearer <token>`

### 5.3 清除
- 提供"清除Token"按钮
- 清除后需要重新登录

---

## 6. 错误处理

| 场景 | 处理方式 |
|------|----------|
| HTTP 4xx/5xx | Element Plus消息提示，红色 |
| 网络错误 | 消息提示"连接失败，请检查API地址" |
| 请求成功 | Element Plus消息提示，绿色 |
| JSON解析错误 | 显示原始响应文本 |

---

## 7. 项目结构

```
frontend/
├── public/
│   └── vite.svg
├── src/
│   ├── components/
│   │   └── ApiTestCard.vue    # API测试卡片组件
│   ├── views/
│   │   └── ApiTester.vue      # 主页面
│   ├── utils/
│   │   └── request.js         # Axios封装
│   ├── App.vue                # 根组件
│   └── main.js                # 入口文件
├── index.html
├── package.json
├── vite.config.js
└── README.md
```

---

## 8. API端点清单

### 8.1 认证相关
| 方法 | 路径 | 认证 | 描述 |
|------|------|------|------|
| POST | /api/v1/auth/register | 否 | 用户注册 |
| POST | /api/v1/auth/login | 否 | 用户登录 |

### 8.2 展品相关
| 方法 | 路径 | 认证 | 描述 |
|------|------|------|------|
| GET | /api/v1/exhibits/ | 否 | 展品列表 |
| GET | /api/v1/exhibits/{id} | 否 | 展品详情 |
| POST | /api/v1/exhibits/ | 是 | 创建展品 |

### 8.3 聊天相关
| 方法 | 路径 | 认证 | 描述 |
|------|------|------|------|
| POST | /api/v1/chat/sessions | 是 | 创建会话 |
| GET | /api/v1/chat/sessions | 是 | 会话列表 |
| GET | /api/v1/chat/sessions/{id}/messages | 是 | 获取消息 |
| POST | /api/v1/chat/ask | 是 | 发送消息 |

---

## 9. 后续规划

1. 实现OpenAPI文档（可选增强）
2. 前端应用开发
3. 联调测试

---

## 10. 附录

### 10.1 环境要求
- Node.js 18+
- 后端服务运行在 http://localhost:8000

### 10.2 启动命令
```bash
npm install
npm run dev
```
