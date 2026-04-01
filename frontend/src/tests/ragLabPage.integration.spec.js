import { mount } from '@vue/test-utils'
import { describe, expect, it, vi, beforeEach } from 'vitest'
import RagLabPage from '../pages/RagLabPage.vue'
import { runRagExperiment } from '../services/ragLabApi'

vi.mock('../services/ragLabApi', () => ({
  EMPTY_TRACE: {
    dense: [],
    sparse: [],
    rrf: [],
    rerank: [],
    final_context: []
  },
  runRagExperiment: vi.fn()
}))

describe('RagLabPage integration', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('runs experiment and renders answer/history after submit', async () => {
    runRagExperiment.mockResolvedValue({
      answer: '四羊方尊是商代晚期青铜礼器。',
      latency_ms: 320,
      trace: {
        dense: [{ document_id: 'dense-1', score: 0.92, content: 'dense hit' }],
        sparse: [],
        rrf: [],
        rerank: [],
        final_context: []
      }
    })

    const wrapper = mount(RagLabPage)
    await wrapper.get('textarea').setValue('四羊方尊有什么历史价值？')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')
    await Promise.resolve()
    await wrapper.vm.$nextTick()

    expect(runRagExperiment).toHaveBeenCalledWith({
      session_id: null,
      message: '四羊方尊有什么历史价值？',
      rerank_config: {
        provider: 'auto',
        model: null,
        top_n: null,
        timeout_ms: null
      }
    })
    expect(wrapper.get('[data-test="run-answer"]').text()).toContain('四羊方尊是商代晚期青铜礼器。')
    expect(wrapper.get('[data-test="run-history"]').text()).toContain('四羊方尊有什么历史价值？')
  })

  it('shows trace unavailable fallback when trace stages are missing', async () => {
    runRagExperiment.mockResolvedValue({
      answer: 'trace missing answer',
      latency_ms: 210,
      trace: {
        dense: [],
        sparse: [],
        rrf: [],
        rerank: [],
        final_context: []
      }
    })

    const wrapper = mount(RagLabPage)
    await wrapper.get('textarea').setValue('没有可追踪结果怎么办？')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')
    await Promise.resolve()
    await wrapper.vm.$nextTick()

    expect(wrapper.get('[data-test="trace-fallback"]').text()).toContain('Trace unavailable')
  })
})
