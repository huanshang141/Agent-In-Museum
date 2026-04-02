// frontend/src/config/multiTurnRagConfig.js
export const MULTI_TURN_RAG_TEMPLATES = [
  {
    id: 'simple-fact',
    label: '简单事实查询',
    query: '故宫的占地面积是多少？'
  },
  {
    id: 'ambiguous',
    label: '模糊查询（触发多轮）',
    query: '那件青铜器有什么特点？'
  },
  {
    id: 'follow-up',
    label: '追问式（需上下文）',
    query: '它是什么时候发现的？'
  }
]

export const RERANK_PROVIDER_OPTIONS = ['auto', 'heuristic', 'vllm', 'siliconflow', 'noop']

export const NODE_TYPES = {
  REWRITE: {
    key: 'rewrite',
    label: 'REWRITE',
    icon: '📝',
    color: '#3b82f6'
  },
  RETRIEVE: {
    key: 'retrieve',
    label: 'RETRIEVE',
    icon: '🔍',
    color: '#8b5cf6'
  },
  GRADE: {
    key: 'grade',
    label: 'GRADE',
    icon: '⚖️',
    color: '#10b981'
  },
  TRANSFORM: {
    key: 'transform',
    label: 'TRANSFORM',
    icon: '🔄',
    color: '#f59e0b'
  },
  GENERATE: {
    key: 'generate',
    label: 'GENERATE',
    icon: '✨',
    color: '#14b8a6'
  }
}

export const TRANSFORM_TYPES = {
  stepback: { label: 'Stepback', description: '抽象化问题' },
  hyde: { label: 'HyDE', description: '假设文档' },
  multi_query: { label: 'Multi-Query', description: '多角度分解' }
}

export const DEFAULT_MAX_ATTEMPTS = 2
export const DEFAULT_RERANK_PROVIDER = 'auto'
