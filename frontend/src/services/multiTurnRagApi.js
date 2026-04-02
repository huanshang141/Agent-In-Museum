import request from '../utils/request'

export const EMPTY_MULTI_TURN_TRACE = Object.freeze({
  attempts: [],
  final_answer: '',
  attempts_used: 0,
  final_relevance_score: 0.0
})

export function normalizeMultiTurnResponse(payload) {
  const trace = payload?.trace ?? []
  const attempts = Array.isArray(trace) ? trace : []

  return {
    session_id: payload?.session_id ?? null,
    answer: payload?.answer ?? '',
    attempts_used: payload?.attempts_used ?? 1,
    final_relevance_score: payload?.final_relevance_score ?? 0.0,
    trace: attempts.map((item) => ({
      attempt: item.attempt ?? 1,
      query: item.query ?? '',
      original_query: item.original_query ?? item.query ?? '',
      rewritten_query: item.rewritten_query ?? null,
      transform_type: item.transform_type ?? null,
      retrievedCount: item.retrieved_count ?? 0,
      relevanceScore: item.relevance_score ?? 0.0,
      isRelevant: item.is_relevant ?? false,
      gradeReason: item.grade_reason ?? '',
      showRewrite: item.rewritten_query !== null && item.rewritten_query !== undefined
    }))
  }
}

function normalizeRerankConfig(rerankConfig) {
  if (!rerankConfig || typeof rerankConfig !== 'object') {
    return {}
  }

  const provider = String(rerankConfig.provider ?? '').trim()
  const model = String(rerankConfig.model ?? '').trim()
  const topN = Number(rerankConfig.top_n)

  const normalized = {}

  if (provider && provider !== 'auto') {
    normalized.rerank_provider = provider
  }
  if (model) {
    normalized.rerank_model = model
  }
  if (Number.isFinite(topN) && topN > 0) {
    normalized.rerank_top_n = Math.trunc(topN)
  }

  return normalized
}

export async function fetchChatSessions() {
  return request({
    method: 'GET',
    url: '/api/v1/chat/sessions'
  })
}

export async function createChatSession(data = {}) {
  return request({
    method: 'POST',
    url: '/api/v1/chat/sessions',
    data
  })
}

export async function fetchSessionMessages(sessionId, limit = 20) {
  return request({
    method: 'GET',
    url: `/api/v1/chat/sessions/${sessionId}/messages`,
    params: { limit }
  })
}

export async function runMultiTurnRag(data) {
  const sessionId = String(data?.session_id ?? '').trim()
  const message = String(data?.message ?? '').trim()

  if (!sessionId) {
    throw new Error('session_id is required')
  }
  if (!message) {
    throw new Error('message is required')
  }

  const rerankPayload = normalizeRerankConfig(data?.rerank_config)
  const maxAttempts = Number(data?.max_attempts)
  const payload = {
    session_id: sessionId,
    message,
    max_attempts: Number.isFinite(maxAttempts) && maxAttempts > 0 ? Math.trunc(maxAttempts) : 2,
    ...rerankPayload
  }

  const responsePayload = await request({
    method: 'POST',
    url: '/api/v1/multi-turn-chat/ask',
    data: payload,
    timeout: 90000
  })

  return normalizeMultiTurnResponse(responsePayload)
}
