import request from '../utils/request'

export const EMPTY_TRACE = Object.freeze({
  dense: [],
  sparse: [],
  rrf: [],
  rerank: [],
  final_context: []
})

function normalizeStage(stage) {
  return Array.isArray(stage) ? stage : []
}

export function normalizeTraceResponse(payload) {
  const trace = payload?.trace ?? {}

  return {
    session_id: payload?.session_id ?? null,
    answer: payload?.answer ?? '',
    latency_ms: payload?.latency_ms ?? 0,
    trace: {
      dense: normalizeStage(trace.dense),
      sparse: normalizeStage(trace.sparse),
      rrf: normalizeStage(trace.rrf),
      rerank: normalizeStage(trace.rerank),
      final_context: normalizeStage(trace.final_context)
    }
  }
}

function extractMessage(data) {
  const fromMessage = String(data?.message ?? '').trim()
  if (fromMessage) {
    return fromMessage
  }

  return String(data?.query ?? '').trim()
}

async function ensureSessionId(data) {
  const sessionId = String(data?.session_id ?? '').trim()
  if (sessionId) {
    return sessionId
  }

  const session = await request({ method: 'POST', url: '/api/v1/chat/sessions', data: {} })
  return session?.id
}

function isEndpointUnavailableError(error) {
  const status = error?.response?.status
  return status === 404 || status === 405
}

function normalizeRerankConfig(rerankConfig) {
  if (!rerankConfig || typeof rerankConfig !== 'object') {
    return {}
  }

  const provider = String(rerankConfig.provider ?? '').trim()
  const model = String(rerankConfig.model ?? '').trim()
  const topN = Number(rerankConfig.top_n)
  const timeoutMs = Number(rerankConfig.timeout_ms)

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
  if (Number.isFinite(timeoutMs) && timeoutMs > 0) {
    normalized.rerank_timeout_ms = Math.trunc(timeoutMs)
  }

  return normalized
}

export async function runRagExperiment(data) {
  const message = extractMessage(data)
  if (!message) {
    throw new Error('Message is required')
  }
  const session_id = await ensureSessionId(data)
  const rerankPayload = normalizeRerankConfig(data?.rerank_config)
  const payload = { session_id, message, ...rerankPayload }

  try {
    const responsePayload = await request({
      method: 'POST',
      url: '/api/v1/debug/ask-debug',
      data: payload,
      suppressErrorToast: true
    })
    return normalizeTraceResponse(responsePayload)
  } catch (error) {
    if (!isEndpointUnavailableError(error)) {
      throw error
    }

    const fallbackPayload = await request({ method: 'POST', url: '/api/v1/chat/ask', data: payload })
    return normalizeTraceResponse(fallbackPayload)
  }
}
