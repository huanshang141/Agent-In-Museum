# MuseAI 后端服务

[English](README.md)

MuseAI 是一个面向博物馆场景的 AI 导览后端，基于 FastAPI 构建。
系统支持 JWT 鉴权、多用户会话隔离，以及基于 RAG 的展品问答导览。

## 检索链路（Phase 2）

- 三级层次化滑窗分块（`L1/L2/L3`）
  - 默认窗口/重叠：`1200/240`、`420/100`、`160/40`
- 分层存储策略
  - `L1/L2` 落 PostgreSQL `documents`，并维护父子关联
  - `L3` 仅做向量化并入 Milvus，`document_id` 回指所属 `L2`
- 混合检索增强问答
  - Milvus 稠密召回 + PostgreSQL FTS 稀疏召回（BM25 风格排序）
  - RRF 融合后进入可插拔重排（内置 `Noop` 与 `Heuristic`）

### 默认检索参数

- `RAG_DENSE_TOP_K=24`
- `RAG_SPARSE_TOP_K=24`
- `RAG_FUSION_TOP_K=30`
- `RAG_RERANK_TOP_N=12`

以上参数默认平衡相关性与延迟，可通过 `.env` 覆盖。

## 技术栈

- FastAPI + SQLAlchemy (异步)
- PostgreSQL + Redis + Milvus (Docker Compose)
- 模型访问采用 provider factory：
  - OpenAI-compatible LLM（支持 `base_url` / `api_key` / `model`）
  - Embedding 支持 `openai` 与 `ollama`（默认 `ollama`）

## 快速开始

1. 安装依赖：

```bash
uv sync --extra dev
```

2. 创建本地环境变量文件：

```bash
cp .env.example .env
```

3. 启动基础设施：

```bash
docker-compose up -d
```

4. 初始化示例展品数据：

```bash
uv run python scripts/init_data.py
```

5. 启动 API 服务：

```bash
uv run uvicorn app.main:app --reload
```

健康检查：

```bash
curl http://localhost:8000/health
```

## Provider 配置说明

完整变量模板见 `.env.example`。

- LLM（OpenAI-compatible）：
  - `LLM_PROVIDER=openai_compatible`
  - `LLM_BASE_URL`
  - `LLM_API_KEY`
  - `LLM_MODEL`
- Embedding：
  - `EMBEDDING_PROVIDER=ollama`（默认）
  - `EMBEDDING_PROVIDER=openai`

如果使用本地 Ollama embedding，请确保 Ollama 服务已启动，且
`EMBEDDING_OLLAMA_MODEL` 对应模型已可用。

## 主要接口

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /api/v1/exhibits/`
- `POST /api/v1/chat/sessions`
- `POST /api/v1/chat/ask`

## 测试与校验

```bash
uv run ruff check app tests scripts
uv run ruff format --check .
uv run pytest tests/ -v --cov=app --cov-report=term-missing
```

## 中期偿债验收

运行一键验收脚本验证中期偿债结果：

```bash
bash scripts/verify_debt_remediation.sh
```

该脚本将执行：
- Ruff 代码检查
- Python 单元测试
- 前端测试
- 前端构建

## 诊断脚本

诊断脚本用于手动测试和调试，位于 `scripts/diagnostics/` 目录。

```bash
# 检查 RAG 链路完整性（稠密检索、稀疏检索、RRF 融合、重排序）
uv run python scripts/diagnostics/rag_pipeline_check.py

# 检查 SiliconFlow rerank API 配置与连通性
uv run python scripts/diagnostics/siliconflow_rerank_check.py
```
