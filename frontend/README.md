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
