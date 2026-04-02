# BM25稀疏检索改进设计文档

**日期**: 2026-04-01  
**主题**: RAG稀疏检索从简单PostgreSQL全文搜索升级为BM25算法  
**参考**: docs/reference/RAG使用指南.md

---

## 1. 当前问题分析

### 1.1 现有实现的问题

当前稀疏检索（`sparse_retrieval.py`）直接使用PostgreSQL全文搜索：

```sql
to_tsvector('simple', content) @@ plainto_tsquery('simple', :query)
```

**存在的问题**:
1. **没有BM25算法**: 仅简单关键词匹配，缺乏TF-IDF加权和文档长度归一化
2. **分词粗糙**: 没有针对中英文混合场景优化分词策略
3. **评分不精确**: 无法计算基于词频和逆文档频率的科学评分
4. **无全局统计**: 没有维护语料库的IDF统计信息

### 1.2 与参考方案的差距

参考文档中的成熟方案使用:
- BM25算法（k1=1.5, b=0.75）
- 中英文混合分词（中文按字符，英文按单词）
- 语料库拟合预计算IDF
- 精确的BM25评分公式

---

## 2. 改进方案

### 2.1 架构设计

```
┌─────────────────────────────────────────────────────────────┐
│                    查询处理层                                 │
│  用户查询 → 中英文分词 → BM25稀疏向量生成 → 文档评分排序        │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    数据层                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │ 文档存储      │  │ BM25统计表    │  │ 词汇表        │       │
│  │ documents    │  │ bm25_stats   │  │ bm25_vocab   │       │
│  └──────────────┘  └──────────────┘  └──────────────┘       │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 核心组件

#### 组件1: BM25分词器 (app/services/bm25_tokenizer.py)

```python
class BM25Tokenizer:
    """中英文混合分词器"""
    
    def tokenize(self, text: str) -> list[str]:
        # 中文: 按字符分割
        # 英文: 按单词分割（小写化）
        # 移除标点符号
```

**分词规则**:
- 中文: `"自然语言处理"` → `['自', '然', '语', '言', '处', '理']`
- 英文: `"Machine Learning"` → `['machine', 'learning']`
- 混合: `"Python编程"` → `['python', '编', '程']`

#### 组件2: BM25稀疏检索服务 (app/services/bm25_sparse_retrieval.py)

```python
class BM25SparseRetrieval:
    """BM25稀疏检索实现"""
    
    k1: float = 1.5  # 词频饱和参数
    b: float = 0.75  # 文档长度归一化参数
    
    async def search(
        self, 
        query: str, 
        exhibit_id: str | None, 
        top_k: int
    ) -> list[BM25Hit]
```

**BM25公式**:
```
score(D, Q) = Σ IDF(q_i) * [f(q_i, D) * (k1 + 1)] / [f(q_i, D) + k1 * (1 - b + b * |D| / avgdl)]

其中:
- IDF(q_i) = log((N - df(q_i) + 0.5) / (df(q_i) + 0.5) + 1)
- f(q_i, D): 词项在文档中的频率
- |D|: 文档长度（token数）
- avgdl: 平均文档长度
- N: 总文档数
- df(q_i): 包含该词的文档数
```

#### 组件3: 统计信息维护

**数据库表设计**:

```sql
-- BM25词汇表
CREATE TABLE bm25_vocab (
    id SERIAL PRIMARY KEY,
    term VARCHAR(255) UNIQUE NOT NULL,
    doc_freq INTEGER DEFAULT 0,  -- 包含该词的文档数
    updated_at TIMESTAMP DEFAULT NOW()
);

-- BM25文档统计
CREATE TABLE bm25_doc_stats (
    document_id UUID PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
    term_count INTEGER DEFAULT 0,  -- 文档token总数
    updated_at TIMESTAMP DEFAULT NOW()
);

-- BM25文档词频（可选，用于精确计算）
CREATE TABLE bm25_term_freq (
    id SERIAL PRIMARY KEY,
    document_id UUID REFERENCES documents(id) ON DELETE CASCADE,
    term VARCHAR(255) NOT NULL,
    freq INTEGER DEFAULT 0,
    UNIQUE(document_id, term)
);
```

### 2.3 数据流

#### 文档入库流程

```
1. 文档分块 → 生成L1/L2/L3层级
2. 提取L2层（检索层）文本
3. 分词并更新词汇表
4. 计算文档长度，更新文档统计表
5. 更新词频统计
```

#### 查询检索流程

```
1. 用户查询 → 分词
2. 获取全局统计(N, avgdl)和各词IDF
3. 对每个候选文档计算BM25分数
4. 按分数排序返回top_k
```

---

## 3. 实现计划

### 阶段1: 核心BM25实现
1. 创建 `app/services/bm25_tokenizer.py` - 中英文分词器
2. 创建 `app/services/bm25_engine.py` - BM25计算引擎
3. 创建数据库迁移 - bm25_vocab, bm25_doc_stats表

### 阶段2: 检索服务重构
1. 重写 `app/services/sparse_retrieval.py` - 使用BM25
2. 保持原有接口不变，内部逻辑替换

### 阶段3: 文档入库集成
1. 修改 `app/services/rag.py` - 在文档入库时更新BM25统计

### 阶段4: 测试验证
1. 单元测试分词器和BM25引擎
2. 集成测试检索功能
3. 对比测试新旧实现的效果

---

## 4. 关键技术决策

### 4.1 为什么不用PostgreSQL内置全文检索的ranking?

PostgreSQL的`ts_rank`/`ts_rank_cd`使用的是基于覆盖密度的算法，不是标准的BM25。我们需要:
- 标准的BM25算法以便与其他向量库(如Milvus)兼容
- 更精确的TF-IDF控制
- 与参考文档中成熟方案保持一致

### 4.2 统计信息更新策略

**增量更新**:
- 文档入库时增量更新词汇表和文档统计
- 避免全量重算IDF

**定期同步**:
- 后台任务定期校准全局统计(N, avgdl)
- 可选: 使用Redis缓存热点词汇IDF

### 4.3 性能考虑

**优化点**:
1. 词汇表使用内存缓存（LRU Cache）
2. 文档统计预计算并持久化
3. 查询时使用索引加速文档筛选
4. 限制候选集大小（先过滤再精排）

---

## 5. 预期效果

### 5.1 准确性提升

- **词频加权**: 关键词出现多次会获得更高权重
- **IDF区分**: 常见词(如"的")权重降低，罕见词权重提高
- **长度归一化**: 避免长文档因词多而占优

### 5.2 对比指标

| 指标 | 当前实现 | BM25改进后 |
|------|----------|------------|
| 关键词匹配 | 简单布尔匹配 | TF-IDF加权 |
| 中文分词 | 无特殊处理 | 字符级分词 |
| 文档长度 | 无归一化 | BM25长度归一化 |
| 语料库感知 | 无 | 全局IDF统计 |

---

## 6. 回滚策略

如果新实现出现问题，可以快速回滚:
1. 保留原 `sparse_retrieval.py` 作为 `sparse_retrieval_legacy.py`
2. 通过配置切换使用新旧实现
3. 监控检索成功率和延迟指标

---

**批准状态**: 已实施/已验证  
**实施日期**: 2026-04-02
**实际偏差与决策说明**:
- 使用jieba中文分词库替代了原设计中的简单字符级分词
- BM25参数k1=1.5, b=0.75与设计一致
- 实现了幂等的文档统计更新机制
- 测试覆盖：单元测试95个全部通过
