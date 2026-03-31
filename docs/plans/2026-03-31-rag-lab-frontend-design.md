# Phase 2 RAG 实验台前端设计

## Goal

在现有 API Tester 基础上新增独立“RAG 实验台”页面，用于贴近真实讲解问答场景地验证 Phase 2 检索增强能力，重点呈现“相关性 + 命中解释”。

## Scope

### In Scope

- 新增独立入口，不替换现有 API 卡片测试页
- 双栏实验台：左侧问答工作台，右侧检索链路解析台
- 支持 dense/sparse/RRF/rerank/final context 阶段结果展示
- 支持同问题多次运行并行对比
- 支持 trace 缺失时降级显示
- 兼容桌面与移动端布局

### Out of Scope

- 新增复杂图表库
- 改动后端核心问答协议（仅建议增加 debug trace 端点）
- 替换现有 UI 框架（继续使用 Vue3 + Element Plus）

## Approach Chosen

采用“方案 A：双栏实验台（提问工作台 + 命中解析台）”。

选择理由：在可维护复杂度可控前提下，最接近真实业务使用路径，并能直观验证专有名词命中、排序变化与答案质量之间的关系。

## Information Architecture

- 顶层导航：
  - `API 测试`（现有）
  - `RAG 实验台`（新增）
- `RAG 实验台` 页面结构：
  - 左栏 `QuestionWorkbench`
    - 场景配置（展品/会话）
    - 问题输入与模板
    - 发送/重跑
    - 最终回答展示
  - 右栏 `RetrievalTracePanel`
    - 阶段时间线：Dense / Sparse / RRF / Rerank / Final Context
    - 每阶段候选表格与排序变化
    - 解释标签（命中原因）
  - 对比抽屉 `RunComparisonDrawer`
    - 两次运行的候选变化
    - 最终答案差异对照

## Component Design

- `frontend/src/pages/RagLabPage.vue`
  - 页面编排、全局状态承载、双栏布局
- `frontend/src/components/rag-lab/QuestionWorkbench.vue`
  - 提问入口、模板快捷填充、回答展示
- `frontend/src/components/rag-lab/RetrievalTracePanel.vue`
  - 阶段切换与阶段汇总
- `frontend/src/components/rag-lab/StageResultTable.vue`
  - 通用候选表格组件
- `frontend/src/components/rag-lab/RunComparisonDrawer.vue`
  - 运行对比与差异展示
- `frontend/src/services/ragLabApi.js`
  - 请求封装、trace 数据标准化

## Data Contracts (Frontend)

```ts
type StageHit = {
  document_id: string
  rank: number
  score: number
  snippet: string
  source: "dense" | "sparse" | "rrf" | "rerank" | "final"
  explain?: string[]
}

type TraceStages = {
  dense: StageHit[]
  sparse: StageHit[]
  rrf: StageHit[]
  rerank: StageHit[]
  final_context: StageHit[]
}

type LabRun = {
  id: string
  query: string
  answer: string
  latency_ms: number
  trace?: TraceStages
  created_at: string
}
```

## Interaction Flow

1. 选择会话与测试场景
2. 输入问题（可由模板填充）
3. 发送请求
4. 左栏展示回答 + 基本指标
5. 右栏自动切到阶段解析，展示各阶段候选与排名变化
6. 可点击“重跑并对比”加入历史并打开对比抽屉

## Error Handling and Degradation

- 请求失败：保留输入与历史，展示可读错误
- trace 缺失：问答照常显示，右栏显示“trace 不可用”空态
- 任意阶段为空：对应卡片显示空态，不影响其他阶段

## Visual and UX Direction

- 延续现有 Element Plus 体系，强化信息层级
- 桌面双栏（问答与解析并行）
- 移动端改为上下结构（问答优先，解析次之）
- 阶段结果以“解释优先”展示，而非纯原始 JSON

## Testing Strategy

- 组件测试：
  - 问答提交流程
  - trace 渲染流程
  - 对比抽屉流程
- 交互测试：
  - 模板填充
  - 重跑对比
  - 空态与错误态
- 回归验证：
  - 不破坏现有 API Tester 页面

## Acceptance Criteria

- 存在独立“RAG 实验台”入口
- 一次提问后可看到回答与阶段解析（或明确降级）
- 支持至少两次运行结果对比
- 桌面与移动端都可用

## Notes

- 推荐后端提供 trace 结构化端点（例如 `/api/v1/chat/ask-debug`），若暂不可用，前端先做降级兼容。
- 该页面优先用于内部评测与调优，不替代正式访客界面。
