# MuseAI API测试工具

基于Vue 3 + Element Plus的API测试前端，用于验证MuseAI后端接口。

## 功能特性

- 🔐 支持所有认证接口测试（注册/登录）
- 🎨 支持所有展品接口测试（列表/详情/创建）
- 💬 支持所有聊天接口测试（会话/消息）
- 🔑 自动管理JWT Token
- 📱 响应式设计
- 🎯 实时显示请求响应
- 🧪 新增 RAG实验台（问答结果 + 检索链路 + 运行历史对比）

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

1. **配置API地址**: 开发环境默认使用同源相对路径（通过 Vite 代理转发到后端）；如需直连远程后端，可在页面顶部输入完整 API Base URL。
2. **登录**: 在"认证"标签页使用登录接口获取Token
3. **测试API**: 切换到其他标签页测试需要认证的接口
4. **查看响应**: 每个API卡片下方会显示响应结果

### RAG实验台使用说明

1. 在顶部切换到 **RAG实验台**。
2. 在“问题工作台”输入问题（可先选模板再改写）。
3. 点击“运行实验”后，左侧会展示回答与延迟，右侧展示 Dense/Sparse/RRF/Rerank/Final 阶段数据。
4. 若后端未提供 `/api/v1/chat/ask-debug` 或未返回trace，页面会显示 `Trace unavailable` 提示，并保留回答结果。
5. 页面会保留最近运行历史，可打开“对比最近两次”抽屉查看回答差异。

### Rerank Provider 开发配置

RAG实验台当前通过“请求参数 + 环境变量”共同控制 rerank 行为。建议先配置环境变量作为后端默认值，再在实验台按需切换 provider。

#### /api/v1/chat/ask 与 /api/v1/chat/ask-debug 请求字段说明

- 可选字段：`rerank_provider`
- 允许值：`noop`、`heuristic`、`vllm`、`siliconflow`
- 未传时：使用后端环境变量默认值 `RERANK_PROVIDER`
- 传入非法值时：由后端请求体验证返回 `422 Unprocessable Entity`

请求示例（显式指定 provider）：

```json
{
  "message": "介绍这件展品的历史背景",
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "rerank_provider": "vllm"
}
```

#### vLLM 环境变量示例

```bash
RERANK_PROVIDER=vllm
RERANK_VLLM_BASE_URL=http://127.0.0.1:8001
RERANK_VLLM_MODEL=BAAI/bge-reranker-v2-m3
RERANK_VLLM_TIMEOUT=10
RERANK_VLLM_ENDPOINT=/v1/rerank
```

#### SiliconFlow 环境变量示例

```bash
RERANK_PROVIDER=siliconflow
RERANK_SILICONFLOW_BASE_URL=https://api.siliconflow.cn
RERANK_SILICONFLOW_API_KEY=your_api_key_here
RERANK_SILICONFLOW_MODEL=BAAI/bge-reranker-v2-m3
RERANK_SILICONFLOW_TIMEOUT=10
```

#### 当前生效规则（与实现一致）

当前可保证的生效优先级为：请求级 `rerank_provider` > 环境默认 `RERANK_PROVIDER`。
后端会按最终选中的 provider 读取对应环境变量。

- 请求级 provider：在RAG实验台高级面板中切换 provider（如 `vllm` 或 `siliconflow`），会随请求下发并生效。
- 环境默认值：未在请求中指定 provider 时，使用后端启动时读取的 `RERANK_PROVIDER` 及对应 provider 的环境配置。
- provider 对应变量：
  - `vllm` 使用 `RERANK_VLLM_BASE_URL`、`RERANK_VLLM_MODEL`、`RERANK_VLLM_TIMEOUT`、`RERANK_VLLM_ENDPOINT`
  - `siliconflow` 使用 `RERANK_SILICONFLOW_BASE_URL`、`RERANK_SILICONFLOW_API_KEY`、`RERANK_SILICONFLOW_MODEL`、`RERANK_SILICONFLOW_TIMEOUT`
- 高级字段下发说明：前端高级面板会发送 `model`、`top_n`、`timeout_ms`。仅当后端启用对应覆盖逻辑时，这些请求级配置才会覆盖 provider 默认配置并最终生效。
- 当前不支持：不要依赖面板中的 `base_url`、`endpoint`、`api_key` 做请求级覆盖；这些值目前仍以后端环境变量配置为准。

#### RAG实验台高级面板实操

1. 启动后端前设置上述环境变量，并重启服务使配置生效。
2. 打开前端 RAG实验台，在“高级配置”中选择 `provider`（请求级可生效）。
3. 可选填写 `model`、`top_n`、`timeout_ms` 用于实验；若后端支持对应覆盖逻辑，则会在 rerank 阶段体现。
4. 运行实验，重点确认右侧链路中的 Rerank 阶段 provider 是否符合预期。
5. 调整 provider 并重复运行，可快速对比不同 provider 的效果与延迟。

### 开发环境代理（推荐）

为避免跨域问题，前端开发环境默认使用 Vite 代理：

- 浏览器请求路径：`/api/...`
- Vite 转发目标：`http://localhost:8000`
- 配置位置：`frontend/vite.config.js`

默认情况下，不需要在 UI 手动填写 `http://localhost:8000`。保持 API Base URL 为空即可走同源代理。

如需直连远程或非代理后端，再在页面顶部填入完整地址（例如 `http://192.168.1.10:8000`）。

### 运行测试

```bash
npm run test -- --run
```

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
│   ├── services/
│   │   └── ragLabApi.js       # RAG实验台 API 适配层
│   ├── pages/
│   │   └── RagLabPage.vue     # RAG实验台页面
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
