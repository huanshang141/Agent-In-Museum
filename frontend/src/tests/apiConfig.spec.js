import { describe, expect, it } from 'vitest'
import { apiEndpoints } from '../config/api'

describe('API config', () => {
  it('exposes advanced optional rerank fields for chat send_message', () => {
    const sendMessageEndpoint = apiEndpoints.chat.find((endpoint) => endpoint.id === 'send_message')

    expect(sendMessageEndpoint).toBeDefined()

    const rerankFields = sendMessageEndpoint.fields.filter((field) =>
      ['rerank_provider', 'rerank_model', 'rerank_top_n', 'rerank_timeout_ms'].includes(field.name)
    )

    expect(rerankFields).toHaveLength(4)
    expect(rerankFields.every((field) => field.required === false)).toBe(true)
  })
})
