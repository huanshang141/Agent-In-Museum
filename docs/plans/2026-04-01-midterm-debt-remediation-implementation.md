# 中期技术债务修复实施计划

**日期**: 2026-04-01  
**主题**: 中期技术债务修复 - 测试覆盖、BM25稀疏检索、多Provider重排序  
**状态**: 已完成

---

## 1. 任务概览

### 已完成任务

| 任务 | 描述 | 状态 |
|------|------|------|
| Task 1 | 测试修复：monkeypatch目标修正 | ✅ 已完成 |
| Task 2 | BM25分词器实现（jieba） | ✅ 已完成 |
| Task 3 | BM25引擎实现 | ✅ 已完成 |
| Task 4 | BM25统计管理 | ✅ 已完成 |
| Task 5 | 稀疏检索服务重构 | ✅ 已完成 |
| Task 6 | Rerank参数透传 | ✅ 已完成 |
| Task 7 | 测试覆盖完善 | ✅ 已完成 |
| Task 8 | 验证脚本 | ✅ 已完成 |
| Task 9 | 最终验收与交付记录 | ✅ 已完成 |

---

## 2. 关键成果

### 2.1 BM25稀疏检索

- **设计文档**: `docs/plans/2026-04-01-bm25-sparse-retrieval-design.md`
- **实现文件**:
  - `app/services/bm25_tokenizer.py` - jieba中文分词
  - `app/services/bm25_engine.py` - BM25算法实现
  - `app/services/bm25_stats.py` - 统计信息管理
  - `app/services/sparse_retrieval.py` - 稀疏检索服务
- **数据模型**:
  - `app/models/bm25.py` - BM25Vocab, BM25DocStats, BM25TermFreq

### 2.2 多Provider重排序

- **设计文档**: `docs/plans/2026-04-01-rerank-manual-multi-provider-design.md`
- **支持的Provider**: noop, heuristic, vllm, siliconflow
- **API参数**: `rerank_provider`, `rerank_model`, `rerank_top_n`, `rerank_timeout_ms`

### 2.3 测试覆盖

- **单元测试**: 95个测试全部通过
- **前端测试**: 61个测试全部通过
- **测试分层**: unit (默认), integration (--run-integration), live_api (--run-live-api)

---

## 3. 验证命令

```bash
# 后端验证
uv run ruff check .
uv run pytest tests/ -v

# 前端验证
cd frontend && npm run test -- --run && npm run build

# 一键验证
bash scripts/verify_debt_remediation.sh
```

---

## 4. 实际偏差与决策说明

### 4.1 分词器选择

- **原设计**: 字符级分词
- **实际实现**: jieba精确模式分词
- **原因**: 保留词语语义信息，提高检索准确性

### 4.2 测试修复

- **问题**: 部分测试monkeypatch目标不正确
- **修复**: 将目标从`app.services.rag.retrieve_candidates`改为正确的模块路径
- **额外修复**: 添加缺失的mock（BM25统计更新、Milvus删除操作）

### 4.3 SQLite兼容性

- **问题**: BM25统计使用PostgreSQL特定的`pg_insert`
- **解决方案**: 单元测试中mock统计更新函数
- **后续优化**: 实现跨数据库兼容的统计更新

---

## 5. 后续优化建议

1. **博物馆专有名词词典**: 可添加jieba自定义词典提升专有名词识别
2. **SQLite兼容**: 实现跨数据库的统计更新逻辑
3. **性能监控**: 添加BM25检索延迟指标

---

**验收日期**: 2026-04-02  
**验收结果**: 通过
