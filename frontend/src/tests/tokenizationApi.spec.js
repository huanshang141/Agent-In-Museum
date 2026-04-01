import { describe, expect, it, vi, beforeEach } from 'vitest'

vi.mock('../utils/request', () => ({
  default: vi.fn()
}))

import request from '../utils/request'
import { tokenize, TOKENIZATION_MODES } from '../services/tokenizationApi'

describe('tokenize', () => {
  beforeEach(() => {
    vi.mocked(request).mockReset()
  })

  it('tokenizes text with precise mode by default', async () => {
    const mockResponse = {
      tokens: ['自然语言', '处理'],
      token_count: 2,
      mode: 'precise'
    }
    vi.mocked(request).mockResolvedValueOnce(mockResponse)

    const result = await tokenize('自然语言处理')

    expect(request).toHaveBeenCalledWith({
      method: 'POST',
      url: '/api/v1/debug/tokenize',
      data: { text: '自然语言处理', mode: 'precise' }
    })
    expect(result.tokens).toEqual(['自然语言', '处理'])
    expect(result.token_count).toBe(2)
    expect(result.mode).toBe('precise')
  })

  it('tokenizes text with full mode', async () => {
    const mockResponse = {
      tokens: ['自然', '自然语言', '语言', '处理'],
      token_count: 4,
      mode: 'full'
    }
    vi.mocked(request).mockResolvedValueOnce(mockResponse)

    const result = await tokenize('自然语言处理', 'full')

    expect(request).toHaveBeenCalledWith({
      method: 'POST',
      url: '/api/v1/debug/tokenize',
      data: { text: '自然语言处理', mode: 'full' }
    })
    expect(result.tokens).toEqual(['自然', '自然语言', '语言', '处理'])
    expect(result.token_count).toBe(4)
    expect(result.mode).toBe('full')
  })

  it('tokenizes mixed Chinese and English text', async () => {
    const mockResponse = {
      tokens: ['Python', '编程', '语言'],
      token_count: 3,
      mode: 'precise'
    }
    vi.mocked(request).mockResolvedValueOnce(mockResponse)

    const result = await tokenize('Python编程语言', TOKENIZATION_MODES.PRECISE)

    expect(result.tokens).toEqual(['Python', '编程', '语言'])
    expect(result.token_count).toBe(3)
  })

  it('handles empty text response', async () => {
    const mockResponse = {
      tokens: [],
      token_count: 0,
      mode: 'precise'
    }
    vi.mocked(request).mockResolvedValueOnce(mockResponse)

    const result = await tokenize('', 'precise')

    expect(result.tokens).toEqual([])
    expect(result.token_count).toBe(0)
  })

  it('handles whitespace-only text response', async () => {
    const mockResponse = {
      tokens: [],
      token_count: 0,
      mode: 'precise'
    }
    vi.mocked(request).mockResolvedValueOnce(mockResponse)

    const result = await tokenize('   ', 'precise')

    expect(result.tokens).toEqual([])
    expect(result.token_count).toBe(0)
  })

  it('rethrows request errors', async () => {
    const error = new Error('Network error')
    vi.mocked(request).mockRejectedValueOnce(error)

    await expect(tokenize('测试文本')).rejects.toBe(error)
  })

  it('handles validation error (422)', async () => {
    const error = { response: { status: 422, data: { detail: 'Invalid mode' } } }
    vi.mocked(request).mockRejectedValueOnce(error)

    await expect(tokenize('测试文本', 'invalid_mode')).rejects.toBe(error)
  })

  it('normalizes missing response fields', async () => {
    vi.mocked(request).mockResolvedValueOnce({})

    const result = await tokenize('测试')

    expect(result.tokens).toEqual([])
    expect(result.token_count).toBe(0)
    expect(result.mode).toBe('precise')
  })
})

describe('TOKENIZATION_MODES', () => {
  it('exports frozen mode constants', () => {
    expect(TOKENIZATION_MODES).toEqual({
      PRECISE: 'precise',
      FULL: 'full'
    })
    expect(Object.isFrozen(TOKENIZATION_MODES)).toBe(true)
  })

  it('mode values match expected strings', () => {
    expect(TOKENIZATION_MODES.PRECISE).toBe('precise')
    expect(TOKENIZATION_MODES.FULL).toBe('full')
  })
})
