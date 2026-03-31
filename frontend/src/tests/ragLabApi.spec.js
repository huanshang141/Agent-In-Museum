import { describe, expect, it, vi, beforeEach } from 'vitest'

vi.mock('../utils/request', () => ({
  default: vi.fn()
}))

import request from '../utils/request'
import { normalizeTraceResponse, runRagExperiment, EMPTY_TRACE } from '../services/ragLabApi'
import { RAG_LAB_TEMPLATES } from '../config/ragLabTemplates'

describe('normalizeTraceResponse', () => {
  it('returns empty stages when trace is missing', () => {
    const result = normalizeTraceResponse({ answer: 'ok' })

    expect(result.answer).toBe('ok')
    expect(result.latency_ms).toBe(0)
    expect(result.trace).toEqual(EMPTY_TRACE)
  })

  it('keeps existing trace stages', () => {
    const result = normalizeTraceResponse({
      answer: 'ok',
      latency_ms: 42,
      trace: {
        dense: [{ document_id: 'd1' }],
        sparse: [{ document_id: 's1' }],
        rrf: [{ document_id: 'r1' }],
        rerank: [{ document_id: 're1' }],
        final_context: [{ document_id: 'f1' }]
      }
    })

    expect(result.latency_ms).toBe(42)
    expect(result.trace.dense).toHaveLength(1)
    expect(result.trace.final_context).toHaveLength(1)
  })
})

describe('runRagExperiment', () => {
  beforeEach(() => {
    vi.mocked(request).mockReset()
  })

  it('uses debug endpoint when available', async () => {
    vi.mocked(request).mockResolvedValueOnce({
      answer: 'debug answer',
      latency_ms: 15,
      trace: {
        dense: [],
        sparse: [],
        rrf: [],
        rerank: [],
        final_context: []
      }
    })

    const payload = { session_id: 's1', message: 'hello' }
    const result = await runRagExperiment(payload)

    expect(request).toHaveBeenCalledWith({
      method: 'POST',
      url: '/api/v1/chat/ask-debug',
      data: payload,
      suppressErrorToast: true
    })
    expect(result.answer).toBe('debug answer')
  })

  it('falls back to ask endpoint on 404 and normalizes missing trace', async () => {
    vi.mocked(request)
      .mockRejectedValueOnce({ response: { status: 404 } })
      .mockResolvedValueOnce({ answer: 'fallback answer' })

    const payload = { session_id: 's1', message: 'hello' }
    const result = await runRagExperiment(payload)

    expect(request).toHaveBeenNthCalledWith(1, {
      method: 'POST',
      url: '/api/v1/chat/ask-debug',
      data: payload,
      suppressErrorToast: true
    })
    expect(request).toHaveBeenNthCalledWith(2, { method: 'POST', url: '/api/v1/chat/ask', data: payload })
    expect(result.trace).toEqual(EMPTY_TRACE)
  })

  it('falls back to ask endpoint on 405', async () => {
    vi.mocked(request)
      .mockRejectedValueOnce({ response: { status: 405 } })
      .mockResolvedValueOnce({ answer: 'fallback answer' })

    const payload = { session_id: 's1', message: 'hello' }
    const result = await runRagExperiment(payload)

    expect(request).toHaveBeenCalledTimes(2)
    expect(request).toHaveBeenNthCalledWith(2, { method: 'POST', url: '/api/v1/chat/ask', data: payload })
    expect(result.answer).toBe('fallback answer')
  })

  it('rethrows non-fallback errors from debug endpoint', async () => {
    const error = { response: { status: 500 } }
    vi.mocked(request).mockRejectedValueOnce(error)

    const payload = { session_id: 's1', message: 'hello' }

    await expect(runRagExperiment(payload)).rejects.toBe(error)
    expect(request).toHaveBeenCalledTimes(1)
    expect(request).toHaveBeenCalledWith({
      method: 'POST',
      url: '/api/v1/chat/ask-debug',
      data: payload,
      suppressErrorToast: true
    })
  })
})

describe('rag lab templates', () => {
  it('exports a non-empty template list', () => {
    expect(Array.isArray(RAG_LAB_TEMPLATES)).toBe(true)
    expect(RAG_LAB_TEMPLATES.length).toBeGreaterThan(0)
    expect(RAG_LAB_TEMPLATES[0]).toHaveProperty('query')
  })
})
