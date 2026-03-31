# Phase 2 工业级 RAG 与史料深度整合设计

## Goal

在现有 MuseAI Phase 1 的基础 RAG 上，解决“回答干瘪、专有名词匹配错误”的核心问题，落地可生产演进的混合检索链路：三级滑窗分块、PostgreSQL L1/L2 级联存储、BM25 稀疏 + 稠密双路召回、RRF 融合与可插拔 Rerank。

## Scope

本次设计聚焦检索与上下文构建链路，不改动 API 契约与前端交互协议。

### In scope

- 三级滑窗分块（L1/L2/L3）策略与可配置参数
- L1/L2 在 PostgreSQL `documents` 表中的级联存储
- 稠密检索（Milvus）+ 稀疏检索（PostgreSQL FTS/BM25 风格）并行召回
- RRF 融合与可插拔 Rerank 接口（先实现 Noop/Heuristic）
- 检索异常降级、耗时与召回指标埋点
- 单元/集成测试与性能验收基线（P95 2-3s 平衡档）

### Out of scope

- 引入 OpenSearch/Elasticsearch 等新检索基础设施
- 前端页面与 API 协议层改动
- 强依赖外部 Rerank API（本阶段仅预留可插拔接口）

## Approaches

### A) 推荐方案：Milvus dense + PostgreSQL sparse + 应用层 RRF + 可插拔 Rerank

在保持现有 Milvus 能力不变的前提下，新增 PostgreSQL 稀疏检索路径，通过应用层编排并行召回、RRF 融合和 Rerank。优点是对当前仓库侵入最小、风险可控、上线路径最短，能够直接对准“专有名词命中”和“内容密度”两个痛点。

### B) PostgreSQL 单库方案：pgvector + FTS 一体化

统一到 PG 检索能简化系统边界，但需要迁移 Milvus 路径并新增 pgvector 维护成本，Phase 2 周期内风险偏高。

### C) 新增搜索引擎方案：OpenSearch/Elasticsearch

能力上限高，但引入新基础设施成本大，超出本阶段“快速增强质量”的目标。

## Design (Approved)

### 1) 总体架构

索引阶段将展品描述文本切成 L1/L2/L3：

- L1/L2 入 PostgreSQL `documents`，维持父子关系；
- L3 仅向量化后入 Milvus，并把 `document_id` 关联到所属 L2。

查询阶段执行：

1. 并行 dense（Milvus）与 sparse（PostgreSQL FTS/BM25 风格）召回；
2. 使用 RRF 按 rank 融合候选，不混用原始分值；
3. 将融合结果送入可插拔 Rerank；
4. 取 TopN 上下文进入 `generate_answer`。

### 2) 三级滑窗与级联存储

默认参数（可配置）：

- L1: `window=1200`, `overlap=240`
- L2: `window=420`, `overlap=100`
- L3: `window=160`, `overlap=40`

语义定位：

- L1：章节级背景，保证回答“有骨架”；
- L2：检索主粒度，平衡准确度和上下文长度；
- L3：向量召回精粒度，提升语义匹配细节。

存储策略：

- `L2.parent_id -> L1.id`
- `L3` 不入 `documents` 主表，Milvus `document_id` 指向其所属 `L2.id`

上下文构建：

- 命中 L2 后回补对应 L1，输出 `L2 + L1` 组合上下文，降低“碎片化回答”。

### 3) 检索与融合策略

并行召回目标配置（平衡档）：

- dense topK = 24
- sparse topK = 24
- RRF 后保留 = 30
- Rerank 输入 = 12
- 最终给生成 = 6-8

RRF 规则：

- 公式：`score += 1 / (k + rank)`
- 默认 `k=60`
- 按 `document_id` 聚合并去重

Rerank 接口：

- `Reranker.rerank(query, candidates, top_n)`
- 首版实现：
  - `NoopReranker`（降级保障）
  - `HeuristicReranker`（关键词覆盖 + 长度惩罚 + 层级权重）
- 后续可替换 CrossEncoder/API Rerank，无需改主链路。

### 4) 错误处理与降级

- dense/sparse 任一路失败：继续单路流程
- Rerank 失败：自动降级 `NoopReranker`
- 全部召回为空：走现有无资料兜底回答
- 保留现有 timeout 保护，避免 API 阻塞

### 5) 可观测性

最小指标集：

- 耗时：`embed_ms`, `dense_ms`, `sparse_ms`, `rrf_ms`, `rerank_ms`, `total_ms`
- 质量：`dense_hit`, `sparse_hit`, `rrf_size`, `rerank_in`, `rerank_out`
- 维度：`session_id`, `query_hash`, `exhibit_id`

目标是可快速回答：为什么这次专有名词没命中、慢在哪一段。

## Testing Strategy

### Unit Tests

- 分块器：边界切分、重叠区正确性、父子链路完整性
- 融合器：RRF 分数累计与排序稳定性
- Rerank：Noop 稳定性、Heuristic 对关键词提升效果

### Integration Tests

- 混合检索在“专有名词 + 同义改写”场景优于 dense-only
- 稀疏或稠密单路故障时依然可返回结果

### Regression Tests

- `retrieve_context`/`generate_answer` 既有 fallback 语义不破坏
- 现有 auth/chat/exhibit 主流程测试持续通过

## Performance and Acceptance

### Performance Target

- 默认平衡档：问答链路 P95 = 2-3s

### Completion Criteria

- 三级滑窗 + L1/L2 级联存储完成
- dense+sparse+RRF+Rerank 全链路可运行
- 专有名词命中表现相对现状有可观提升
- 异常降级、测试、指标齐备

## Rollout Notes

- Phase 2 默认 Rerank 使用本地可运行实现，避免新增密钥依赖
- 如需提升上限，可在 Phase 3 插拔外部 Rerank 模型
- 若后续引入中文分词增强，可仅替换 sparse 检索内部实现，不改上层编排
