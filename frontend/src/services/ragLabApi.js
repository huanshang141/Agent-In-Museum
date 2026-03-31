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

export async function runRagExperiment(data) {
  try {
    const payload = await request({ method: 'POST', url: '/api/v1/chat/ask-debug', data })
    return normalizeTraceResponse(payload)
  } catch {
    const fallbackPayload = await request({ method: 'POST', url: '/api/v1/chat/ask', data })
    return normalizeTraceResponse(fallbackPayload)
  }
}
