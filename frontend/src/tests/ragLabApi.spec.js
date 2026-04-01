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
    vi.mocked(request)
      .mockResolvedValueOnce({ id: 'session-1' })
      .mockResolvedValueOnce({
        session_id: 'session-1',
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
    const payload = { message: 'hello' }
    const result = await runRagExperiment(payload)

    expect(request).toHaveBeenNthCalledWith(1, {
      method: 'POST',
      url: '/api/v1/chat/sessions',
      data: {}
    })
    expect(request).toHaveBeenNthCalledWith(2, {
      method: 'POST',
      url: '/api/v1/debug/ask-debug',
      data: { session_id: 'session-1', message: 'hello' },
      suppressErrorToast: true
    })
    expect(result.answer).toBe('debug answer')
    expect(result.session_id).toBe('session-1')
  })

  it('falls back to ask endpoint on 404 and normalizes missing trace', async () => {
    vi.mocked(request)
      .mockResolvedValueOnce({ id: 'session-2' })
      .mockRejectedValueOnce({ response: { status: 404 } })
      .mockResolvedValueOnce({ answer: 'fallback answer' })

    const payload = {
      message: 'hello',
      rerank_config: {
        provider: 'cohere',
        model: 'rerank-v3.5',
        top_n: 5,
        timeout_ms: 1200
      }
    }
    const result = await runRagExperiment(payload)

    expect(request).toHaveBeenNthCalledWith(2, {
      method: 'POST',
      url: '/api/v1/debug/ask-debug',
      data: {
        session_id: 'session-2',
        message: 'hello',
        rerank_provider: 'cohere',
        rerank_model: 'rerank-v3.5',
        rerank_top_n: 5,
        rerank_timeout_ms: 1200
      },
      suppressErrorToast: true
    })
    expect(request).toHaveBeenNthCalledWith(3, {
      method: 'POST',
      url: '/api/v1/chat/ask',
      data: {
        session_id: 'session-2',
        message: 'hello',
        rerank_provider: 'cohere',
        rerank_model: 'rerank-v3.5',
        rerank_top_n: 5,
        rerank_timeout_ms: 1200
      }
    })
    expect(result.trace).toEqual(EMPTY_TRACE)
  })

  it('omits rerank_provider when provider is auto', async () => {
    vi.mocked(request)
      .mockResolvedValueOnce({ id: 'session-6' })
      .mockResolvedValueOnce({ session_id: 'session-6', answer: 'debug answer', trace: EMPTY_TRACE })

    await runRagExperiment({
      message: 'hello',
      rerank_config: {
        provider: 'auto',
        model: 'rerank-v3.5',
        top_n: 3,
        timeout_ms: 800
      }
    })

    expect(request).toHaveBeenNthCalledWith(2, {
      method: 'POST',
      url: '/api/v1/debug/ask-debug',
      data: {
        session_id: 'session-6',
        message: 'hello',
        rerank_model: 'rerank-v3.5',
        rerank_top_n: 3,
        rerank_timeout_ms: 800
      },
      suppressErrorToast: true
    })
  })

  it('normalizes numeric string rerank values to positive integers', async () => {
    vi.mocked(request)
      .mockResolvedValueOnce({ id: 'session-7' })
      .mockResolvedValueOnce({ session_id: 'session-7', answer: 'debug answer', trace: EMPTY_TRACE })

    await runRagExperiment({
      message: 'hello',
      rerank_config: {
        provider: 'cohere',
        model: 'rerank-v3.5',
        top_n: '5.9',
        timeout_ms: '1200.8'
      }
    })

    expect(request).toHaveBeenNthCalledWith(2, {
      method: 'POST',
      url: '/api/v1/debug/ask-debug',
      data: {
        session_id: 'session-7',
        message: 'hello',
        rerank_provider: 'cohere',
        rerank_model: 'rerank-v3.5',
        rerank_top_n: 5,
        rerank_timeout_ms: 1200
      },
      suppressErrorToast: true
    })
  })

  it('omits non-positive numeric rerank values', async () => {
    vi.mocked(request)
      .mockResolvedValueOnce({ id: 'session-8' })
      .mockResolvedValueOnce({ session_id: 'session-8', answer: 'debug answer', trace: EMPTY_TRACE })

    await runRagExperiment({
      message: 'hello',
      rerank_config: {
        provider: 'cohere',
        model: 'rerank-v3.5',
        top_n: '0',
        timeout_ms: -50
      }
    })

    expect(request).toHaveBeenNthCalledWith(2, {
      method: 'POST',
      url: '/api/v1/debug/ask-debug',
      data: {
        session_id: 'session-8',
        message: 'hello',
        rerank_provider: 'cohere',
        rerank_model: 'rerank-v3.5'
      },
      suppressErrorToast: true
    })
  })

  it('falls back to ask endpoint on 405', async () => {
    vi.mocked(request)
      .mockResolvedValueOnce({ id: 'session-3' })
      .mockRejectedValueOnce({ response: { status: 405 } })
      .mockResolvedValueOnce({ answer: 'fallback answer' })

    const payload = { message: 'hello' }
    const result = await runRagExperiment(payload)

    expect(request).toHaveBeenCalledTimes(3)
    expect(request).toHaveBeenNthCalledWith(3, {
      method: 'POST',
      url: '/api/v1/chat/ask',
      data: { session_id: 'session-3', message: 'hello' }
    })
    expect(result.answer).toBe('fallback answer')
  })

  it('reuses provided session_id when available', async () => {
    vi.mocked(request).mockResolvedValueOnce({ session_id: 'existing-session', answer: 'debug answer', trace: EMPTY_TRACE })

    await runRagExperiment({ session_id: 'existing-session', message: 'hello' })

    expect(request).toHaveBeenCalledTimes(1)
    expect(request).toHaveBeenCalledWith({
      method: 'POST',
      url: '/api/v1/debug/ask-debug',
      data: { session_id: 'existing-session', message: 'hello' },
      suppressErrorToast: true
    })
  })

  it('maps query field into message and keeps session payload contract', async () => {
    vi.mocked(request)
      .mockResolvedValueOnce({ id: 'session-4' })
      .mockResolvedValueOnce({ session_id: 'session-4', answer: 'ok', trace: EMPTY_TRACE })

    await runRagExperiment({ query: '来自工作台的问题', templateId: 'artifact-history' })

    expect(request).toHaveBeenNthCalledWith(2, {
      method: 'POST',
      url: '/api/v1/debug/ask-debug',
      data: { session_id: 'session-4', message: '来自工作台的问题' },
      suppressErrorToast: true
    })
  })

  it('rethrows non-fallback errors from debug endpoint', async () => {
    const error = { response: { status: 500 } }
    vi.mocked(request).mockResolvedValueOnce({ id: 'session-5' }).mockRejectedValueOnce(error)

    const payload = { message: 'hello' }

    await expect(runRagExperiment(payload)).rejects.toBe(error)
    expect(request).toHaveBeenCalledTimes(2)
    expect(request).toHaveBeenNthCalledWith(2, {
      method: 'POST',
      url: '/api/v1/debug/ask-debug',
      data: { session_id: 'session-5', message: 'hello' },
      suppressErrorToast: true
    })
  })

  it('throws when message payload is empty after normalization', async () => {
    await expect(runRagExperiment({ templateId: 'x' })).rejects.toThrow('Message is required')
    expect(request).toHaveBeenCalledTimes(0)
  })
})

describe('rag lab templates', () => {
  it('exports a non-empty template list', () => {
    expect(Array.isArray(RAG_LAB_TEMPLATES)).toBe(true)
    expect(RAG_LAB_TEMPLATES.length).toBeGreaterThan(0)
    expect(RAG_LAB_TEMPLATES[0]).toHaveProperty('query')
  })
})
