# MuseAI API 接口文档

## 概述

MuseAI 是一个基于 FastAPI 构建的 AI 博物馆导览后端服务，提供用户认证、展品管理和基于 RAG 的智能问答功能。

- **Base URL**: `http://localhost:8000/api/v1`
- **认证方式**: Bearer Token (JWT)
- **内容类型**: `application/json`

---

## 目录

1. [系统接口](#系统接口)
2. [认证接口](#认证接口)
3. [展品接口](#展品接口)
4. [聊天接口](#聊天接口)
5. [调试接口](#调试接口)
6. [数据模型](#数据模型)
7. [错误处理](#错误处理)

---

## 系统接口

### Health Check

检查 API 服务是否正常运行。

```http
GET /health
```

**请求参数**: 无

**响应**:

```json
{
  "status": "healthy"
}
```

---

## 认证接口

### 1. 用户注册

创建新用户账号。

```http
POST /auth/register
```

**请求体**:

| 字段 | 类型 | 必填 | 描述 |
|------|------|------|------|
| session_id | UUID | 是 | 会话ID |
| message | string | 是 | 用户消息内容 |
| rerank_provider | string | 否 | 重排序提供者：`noop`、`heuristic`、`vllm`、`siliconflow` |
| rerank_model | string | 否 | 重排序模型名称（覆盖默认配置，1-255字符） |
| rerank_top_n | integer | 否 | 重排序返回数量（覆盖默认配置，1-100） |
| rerank_timeout_ms | integer | 否 | 重排序超时时间（覆盖默认配置，100-10000毫秒） |

**请求示例**:

```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440002",
  "message": "请介绍一下兵马俑的历史背景",
  "rerank_provider": "heuristic"
}
```

**响应** (201 Created):

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "username": "john_doe",
  "email": "john@example.com",
  "is_active": true,
  "is_superuser": false,
  "created_at": "2024-01-15T10:30:00Z"
}
```

**错误响应**:
- `400 Bad Request`: 用户名或邮箱已存在

---

### 2. 用户登录

用户登录并获取访问令牌。

```http
POST /auth/login
```

**请求体**:

| 字段 | 类型 | 必填 | 描述 |
|------|------|------|------|
| username | string | 是 | 用户名 |
| password | string | 是 | 密码 |

**请求示例**:

```json
{
  "username": "john_doe",
  "password": "securepassword123"
}
```

**响应** (200 OK):

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

**错误响应**:
- `401 Unauthorized`: 用户名或密码错误

**使用说明**:
登录成功后，将 `access_token` 保存在请求头的 `Authorization` 字段中：

```http
Authorization: Bearer <access_token>
```

---

## 展品接口

### 1. 获取展品列表

获取所有展品的分页列表。

```http
GET /exhibits/
```

**查询参数**:

| 参数 | 类型 | 必填 | 默认值 | 描述 |
|------|------|------|--------|------|
| skip | integer | 否 | 0 | 跳过的记录数 |
| limit | integer | 否 | 100 | 返回的最大记录数（1-100） |

**请求示例**:

```http
GET /exhibits/?skip=0&limit=20
```

**响应** (200 OK):

```json
[
  {
    "id": "550e8400-e29b-41d4-a716-446655440001",
    "name": "秦始皇兵马俑",
    "hall": "一号坑展厅",
    "description": "世界文化遗产，被誉为世界第八大奇迹...",
    "created_at": "2024-01-15T10:30:00Z"
  }
]
```

---

### 2. 获取展品详情

获取特定展品的详细信息。

```http
GET /exhibits/{exhibit_id}
```

**路径参数**:

| 参数 | 类型 | 必填 | 描述 |
|------|------|------|------|
| exhibit_id | UUID | 是 | 展品ID |

**响应** (200 OK):

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440001",
  "name": "秦始皇兵马俑",
  "hall": "一号坑展厅",
  "description": "世界文化遗产，被誉为世界第八大奇迹...",
  "created_at": "2024-01-15T10:30:00Z"
}
```

**错误响应**:
- `404 Not Found`: 展品不存在

---

### 3. 创建展品 ⭐需认证

创建新的展品（需要管理员权限）。

```http
POST /exhibits/
```

**请求头**:
```http
Authorization: Bearer <token>
```

**请求体**:

| 字段 | 类型 | 必填 | 描述 |
|------|------|------|------|
| name | string | 是 | 展品名称（最大200字符） |
| hall | string | 否 | 展厅位置（最大100字符） |
| description | string | 否 | 展品描述 |

**请求示例**:

```json
{
  "name": "秦始皇兵马俑",
  "hall": "一号坑展厅",
  "description": "世界文化遗产，被誉为世界第八大奇迹..."
}
```

**响应** (201 Created):

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440001",
  "name": "秦始皇兵马俑",
  "hall": "一号坑展厅",
  "description": "世界文化遗产，被誉为世界第八大奇迹...",
  "created_at": "2024-01-15T10:30:00Z"
}
```

**错误响应**:
- `400 Bad Request`: 无效的展品数据
- `401 Unauthorized`: 未提供认证令牌

---

## 聊天接口

### 1. 创建聊天会话 ⭐需认证

创建新的聊天会话。

```http
POST /chat/sessions
```

**请求头**:
```http
Authorization: Bearer <token>
```

**请求体**:

| 字段 | 类型 | 必填 | 描述 |
|------|------|------|------|
| exhibit_id | UUID | 否 | 关联的展品ID |
| title | string | 否 | 会话标题 |

**请求示例**:

```json
{
  "exhibit_id": "550e8400-e29b-41d4-a716-446655440001",
  "title": "关于兵马俑的对话"
}
```

**响应** (201 Created):

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440002",
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "exhibit_id": "550e8400-e29b-41d4-a716-446655440001",
  "title": "关于兵马俑的对话",
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T10:30:00Z"
}
```

**错误响应**:
- `401 Unauthorized`: 未提供认证令牌
- `404 Not Found`: 指定的展品不存在

---

### 2. 获取会话列表 ⭐需认证

获取当前用户的所有聊天会话。

```http
GET /chat/sessions
```

**请求头**:
```http
Authorization: Bearer <token>
```

**响应** (200 OK):

```json
[
  {
    "id": "550e8400-e29b-41d4-a716-446655440002",
    "user_id": "550e8400-e29b-41d4-a716-446655440000",
    "exhibit_id": "550e8400-e29b-41d4-a716-446655440001",
    "title": "关于兵马俑的对话",
    "created_at": "2024-01-15T10:30:00Z",
    "updated_at": "2024-01-15T11:00:00Z"
  }
]
```

**错误响应**:
- `401 Unauthorized`: 未提供认证令牌

---

### 3. 获取会话消息 ⭐需认证

获取指定会话的所有消息。

```http
GET /chat/sessions/{session_id}/messages
```

**请求头**:
```http
Authorization: Bearer <token>
```

**路径参数**:

| 参数 | 类型 | 必填 | 描述 |
|------|------|------|------|
| session_id | UUID | 是 | 会话ID |

**查询参数**:

| 参数 | 类型 | 必填 | 默认值 | 描述 |
|------|------|------|--------|------|
| skip | integer | 否 | 0 | 跳过的记录数 |
| limit | integer | 否 | 100 | 返回的最大记录数（1-100） |

**响应** (200 OK):

```json
[
  {
    "id": "550e8400-e29b-41d4-a716-446655440003",
    "session_id": "550e8400-e29b-41d4-a716-446655440002",
    "role": "user",
    "content": "请介绍一下兵马俑的历史",
    "created_at": "2024-01-15T10:30:00Z"
  },
  {
    "id": "550e8400-e29b-41d4-a716-446655440004",
    "session_id": "550e8400-e29b-41d4-a716-446655440002",
    "role": "assistant",
    "content": "兵马俑是秦始皇陵的陪葬坑，位于陕西省西安市临潼区...",
    "created_at": "2024-01-15T10:30:05Z"
  }
]
```

**错误响应**:
- `401 Unauthorized`: 未提供认证令牌
- `404 Not Found`: 会话不存在或不属于当前用户

---

### 4. 发送消息 ⭐需认证

向AI助手发送消息并获取回答。

```http
POST /chat/ask
```

**请求头**:
```http
Authorization: Bearer <token>
```

**请求体**:

| 字段 | 类型 | 必填 | 描述 |
|------|------|------|------|
| session_id | UUID | 是 | 会话ID |
| message | string | 是 | 用户消息内容 |
| rerank_provider | string | 否 | 重排序提供者：`noop`、`heuristic`、`vllm`、`siliconflow` |
| rerank_model | string | 否 | 重排序模型名称（覆盖默认配置，1-255字符） |
| rerank_top_n | integer | 否 | 重排序返回数量（覆盖默认配置，1-100） |
| rerank_timeout_ms | integer | 否 | 重排序超时时间（覆盖默认配置，100-10000毫秒） |

**请求示例**:

```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440002",
  "message": "请介绍一下兵马俑的历史背景",
  "rerank_provider": "heuristic"
}
```

**响应** (200 OK):

```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440002",
  "answer": "兵马俑是秦始皇陵的陪葬坑，位于陕西省西安市临潼区..."
}
```

**错误响应**:
- `401 Unauthorized`: 未提供认证令牌
- `404 Not Found`: 会话不存在或不属于当前用户
- `502 Bad Gateway`: AI 服务错误，无法生成回答

---

## 调试接口

### 1. 文本分词

对文本进行分词测试，用于调试和验证分词效果。

```http
POST /debug/tokenize
```

**请求体**:

| 字段 | 类型 | 必填 | 描述 |
|------|------|------|------|
| text | string | 是 | 需要分词的文本 |
| mode | string | 是 | 分词模式：`precise`（精确模式）或 `full`（全模式） |

**请求示例**:

```json
{
  "text": "秦始皇兵马俑是世界文化遗产",
  "mode": "precise"
}
```

**响应** (200 OK):

```json
{
  "tokens": ["秦始皇", "兵马俑", "是", "世界", "文化", "遗产"],
  "token_count": 6,
  "mode": "precise"
}
```

**错误响应**:
- `422 Validation Error`: mode 参数值无效

---

### 2. 调试聊天 ⭐需认证

发送消息并获取详细的调试追踪信息。与普通聊天接口相比，返回 RAG 检索过程的详细数据。

```http
POST /debug/ask-debug
```

**请求头**:
```http
Authorization: Bearer <token>
```

**请求体**:

| 字段 | 类型 | 必填 | 描述 |
|------|------|------|------|
| session_id | UUID | 是 | 会话ID |
| message | string | 是 | 用户消息内容 |
| rerank_provider | string | 否 | 重排序提供者：`noop`、`heuristic`、`vllm`、`siliconflow` |
| rerank_model | string | 否 | 重排序模型名称（覆盖默认配置，1-255字符） |
| rerank_top_n | integer | 否 | 重排序返回数量（覆盖默认配置，1-100） |
| rerank_timeout_ms | integer | 否 | 重排序超时时间（覆盖默认配置，100-10000毫秒） |

**请求示例**:

```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440002",
  "message": "请介绍一下兵马俑的历史背景",
  "rerank_provider": "heuristic"
}
```

**响应** (200 OK):

```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440002",
  "answer": "兵马俑是秦始皇陵的陪葬坑，位于陕西省西安市临潼区...",
  "latency_ms": 1250,
  "trace": {
    "dense": [
      {"document_id": "doc1", "rank": 1, "score": 0.85, "source": "milvus", "content": "..."}
    ],
    "sparse": [
      {"document_id": "doc2", "rank": 1, "score": 2.5, "source": "bm25", "content": "..."}
    ],
    "rrf": [
      {"document_id": "doc1", "rank": 1, "score": 0.0234, "content": "..."}
    ],
    "rerank": [
      {"document_id": "doc1", "rank": 1, "score": 0.92, "content": "..."}
    ],
    "final_context": [
      {"document_id": "doc1", "rank": 1, "score": 0.92, "content": "..."}
    ]
  }
}
```

**错误响应**:
- `401 Unauthorized`: 未提供认证令牌
- `404 Not Found`: 会话不存在或不属于当前用户
- `502 Bad Gateway`: AI 服务错误，无法生成回答

---

## 数据模型

### 用户模型

#### UserCreate
```json
{
  "username": "string",    // 必填，3-50字符
  "email": "string",       // 必填，邮箱格式
  "password": "string"     // 必填，至少8位
}
```

#### UserResponse
```json
{
  "id": "uuid",
  "username": "string",
  "email": "string",
  "is_active": true,
  "is_superuser": false,
  "created_at": "datetime"
}
```

#### Token
```json
{
  "access_token": "string",  // JWT令牌
  "token_type": "bearer"
}
```

### 展品模型

#### ExhibitCreate
```json
{
  "name": "string",         // 必填，最大200字符
  "hall": "string",         // 可选，最大100字符
  "description": "string"   // 可选
}
```

#### ExhibitResponse
```json
{
  "id": "uuid",
  "name": "string",
  "hall": "string",
  "description": "string",
  "created_at": "datetime"
}
```

### 聊天模型

#### ChatSessionCreate
```json
{
  "exhibit_id": "uuid",    // 可选
  "title": "string"        // 可选，最大200字符
}
```

#### ChatSessionResponse
```json
{
  "id": "uuid",
  "user_id": "uuid",
  "exhibit_id": "uuid",
  "title": "string",
  "created_at": "datetime",
  "updated_at": "datetime"
}
```

#### ChatMessageResponse
```json
{
  "id": "uuid",
  "session_id": "uuid",
  "role": "user|assistant",
  "content": "string",
  "created_at": "datetime"
}
```

#### ChatRequest
```json
{
  "session_id": "uuid",           // 必填
  "message": "string",            // 必填
  "rerank_provider": "string",    // 可选，值：noop、heuristic、vllm、siliconflow
  "rerank_model": "string",       // 可选，重排序模型名称（1-255字符）
  "rerank_top_n": "integer",      // 可选，重排序返回数量（1-100）
  "rerank_timeout_ms": "integer"  // 可选，重排序超时时间（100-10000毫秒）
}
```

#### ChatResponse
```json
{
  "session_id": "uuid",
  "answer": "string"
}
```

#### ChatDebugResponse
```json
{
  "session_id": "uuid",
  "answer": "string",
  "latency_ms": "integer",
  "trace": "ChatTracePayload"
}
```

#### ChatTracePayload
```json
{
  "dense": ["ChatTraceItem"],      // 稠密向量检索结果
  "sparse": ["ChatTraceItem"],     // 稀疏向量(BM25)检索结果
  "rrf": ["ChatTraceItem"],        // RRF融合结果
  "rerank": ["ChatTraceItem"],     // 重排序结果
  "final_context": ["ChatTraceItem"]  // 最终上下文
}
```

#### ChatTraceItem
```json
{
  "document_id": "string",
  "rank": "integer",
  "score": "float",
  "source": "string",             // 可选
  "content": "string"             // 可选
}
```

### 调试模型

#### TokenizeRequest
```json
{
  "text": "string",               // 必填，需要分词的文本
  "mode": "string"                // 必填，precise 或 full
}
```

#### TokenizeResponse
```json
{
  "tokens": ["string"],           // 分词结果列表
  "token_count": "integer",       // 分词数量
  "mode": "string"                // 使用的分词模式
}
```

---

## 错误处理

### 错误响应格式

所有错误响应都使用以下格式：

```json
{
  "detail": "错误描述信息"
}
```

### HTTP 状态码

| 状态码 | 描述 |
|--------|------|
| 200 OK | 请求成功 |
| 201 Created | 资源创建成功 |
| 400 Bad Request | 请求参数错误 |
| 401 Unauthorized | 未认证或认证失败 |
| 404 Not Found | 资源不存在 |
| 422 Validation Error | 请求数据验证失败 |
| 502 Bad Gateway | 外部服务错误（如AI服务） |

### 常见错误示例

#### 401 Unauthorized
```json
{
  "detail": "Not authenticated"
}
```

#### 404 Not Found
```json
{
  "detail": "Exhibit not found"
}
```

#### 400 Bad Request
```json
{
  "detail": "Username already registered"
}
```

---

## 认证流程示例

```javascript
// 1. 用户登录
const loginResponse = await fetch('/api/v1/auth/login', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    username: 'john_doe',
    password: 'securepassword123'
  })
});

const { access_token } = await loginResponse.json();

// 2. 使用 Token 访问受保护接口
const exhibitsResponse = await fetch('/api/v1/exhibits/', {
  headers: {
    'Authorization': `Bearer ${access_token}`
  }
});
```

---

## 相关资源

- **OpenAPI 规范**: [openapi.yaml](./openapi.yaml)
- **后端仓库**: [MuseAI Backend](https://github.com/your-org/museai-backend)
- **前端测试工具**: `frontend/` 目录

---

**文档版本**: 0.2.0  
**更新日期**: 2025-04-01
