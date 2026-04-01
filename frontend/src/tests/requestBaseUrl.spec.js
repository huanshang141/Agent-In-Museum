import { afterEach, describe, expect, it, vi } from 'vitest'

vi.mock('axios', () => {
  const requestUse = vi.fn()
  const responseUse = vi.fn()
  const instance = {
    interceptors: {
      request: { use: requestUse },
      response: { use: responseUse }
    }
  }

  return {
    default: {
      create: vi.fn(() => instance)
    }
  }
})

describe('request base URL strategy', () => {
  afterEach(() => {
    localStorage.clear()
    vi.resetModules()
    vi.clearAllMocks()
  })

  it('uses same-origin relative base URL by default', async () => {
    const module = await import('../utils/request.js')

    expect(module.tokenManager.getBaseURL()).toBe('')
  })

  it('stores and returns custom base URL when explicitly configured', async () => {
    const module = await import('../utils/request.js')

    module.tokenManager.setBaseURL('http://localhost:8000')

    expect(module.tokenManager.getBaseURL()).toBe('http://localhost:8000')
  })
})
