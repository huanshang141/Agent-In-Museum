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

1. **配置API地址**: 在页面顶部输入后端API地址（默认：http://localhost:8000）
2. **登录**: 在"认证"标签页使用登录接口获取Token
3. **测试API**: 切换到其他标签页测试需要认证的接口
4. **查看响应**: 每个API卡片下方会显示响应结果

### RAG实验台使用说明

1. 在顶部切换到 **RAG实验台**。
2. 在“问题工作台”输入问题（可先选模板再改写）。
3. 点击“运行实验”后，左侧会展示回答与延迟，右侧展示 Dense/Sparse/RRF/Rerank/Final 阶段数据。
4. 若后端未提供 `/api/v1/chat/ask-debug` 或未返回trace，页面会显示 `Trace unavailable` 提示，并保留回答结果。
5. 页面会保留最近运行历史，可打开“对比最近两次”抽屉查看回答差异。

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
