import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import RagLabPage from '../pages/RagLabPage.vue'
import QuestionWorkbench from '../components/rag-lab/QuestionWorkbench.vue'
import TokenizationTestPanel from '../components/rag-lab/TokenizationTestPanel.vue'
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

function deferred() {
  let resolve
  let reject
  const promise = new Promise((res, rej) => {
    resolve = res
    reject = rej
  })

  return {
    promise,
    resolve,
    reject
  }
}

async function flushUi(wrapper) {
  await Promise.resolve()
  await wrapper.vm.$nextTick()
}

describe('RagLabPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('captures and renders latest submitted payload from workbench', async () => {
    runRagExperiment.mockResolvedValue({
      session_id: 'session-ui-1',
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

    await wrapper.get('textarea').setValue('  四羊方尊有什么历史价值？  ')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')
    await flushUi(wrapper)

    expect(wrapper.get('[data-test="latest-submission"]').text()).toContain('四羊方尊有什么历史价值？')
    expect(wrapper.get('[data-test="latest-submission"]').text()).toContain('templateId')
  })

  it('forwards rerank config to experiment call and persists it in UI', async () => {
    runRagExperiment.mockResolvedValue({
      session_id: 'session-rerank-1',
      answer: '重排配置已生效',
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

    const rerankConfig = {
      provider: 'vllm',
      model: 'bge-reranker-v2-m3',
      top_n: 6,
      timeout_ms: 1200
    }

    wrapper.findComponent(QuestionWorkbench).vm.$emit('submit', {
      query: '兵马俑的考古价值是什么？',
      templateId: 'museum-default',
      rerankConfig
    })

    await flushUi(wrapper)

    expect(runRagExperiment).toHaveBeenCalledWith({
      session_id: null,
      message: '兵马俑的考古价值是什么？',
      rerank_config: rerankConfig
    })
    expect(wrapper.get('[data-test="latest-submission"]').text()).toContain('rerankConfig')
    expect(wrapper.get('[data-test="run-answer"]').text()).toContain('vllm')
    expect(wrapper.get('[data-test="run-answer"]').text()).toContain('top_n=6')
    expect(wrapper.get('[data-test="run-answer"]').text()).toContain('timeout_ms=1200')
    expect(wrapper.get('[data-test="run-history"]').text()).toContain('vllm')
    expect(wrapper.get('[data-test="run-history"]').text()).toContain('top_n=6')
    expect(wrapper.get('[data-test="run-history"]').text()).toContain('timeout_ms=1200')
  })

  it('shows preview trace stage data after normal submit flow', async () => {
    runRagExperiment.mockResolvedValue({
      session_id: 'session-ui-2',
      answer: '青铜器纹饰兼具礼制与图腾象征。',
      latency_ms: 280,
      trace: {
        dense: [{ document_id: 'dense-2', score: 0.91, content: 'dense hit 2' }],
        sparse: [],
        rrf: [],
        rerank: [],
        final_context: []
      }
    })

    const wrapper = mount(RagLabPage)

    await wrapper.get('textarea').setValue('青铜器纹饰有哪些象征意义？')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')
    await flushUi(wrapper)

    expect(wrapper.get('[data-test="active-stage-meta"]').text()).toContain('dense-2')
  })

  it('prefers provided trace over preview trace', async () => {
    runRagExperiment.mockResolvedValue({
      session_id: 'session-ui-3',
      answer: '使用了服务端结果',
      latency_ms: 240,
      trace: {
        dense: [{ document_id: 'real-dense-service', score: 0.95, content: 'real dense' }],
        sparse: [],
        rrf: [],
        rerank: [],
        final_context: []
      }
    })

    const wrapper = mount(RagLabPage)

    wrapper.findComponent(QuestionWorkbench).vm.$emit('submit', {
      query: '任意问题',
      templateId: null,
      trace: {
        dense: [{ document_id: 'real-dense-1', score: 0.99 }],
        sparse: [],
        rrf: [],
        rerank: [],
        final_context: []
      }
    })

    await wrapper.vm.$nextTick()
    await flushUi(wrapper)

    expect(wrapper.get('[data-test="active-stage-meta"]').text()).toContain('real-dense-service')
    expect(wrapper.text()).not.toContain('preview-dense-1')
  })

  it('does not allow stale success response to overwrite newer submission', async () => {
    const first = deferred()
    const second = deferred()
    runRagExperiment.mockImplementationOnce(() => first.promise).mockImplementationOnce(() => second.promise)

    const wrapper = mount(RagLabPage)

    await wrapper.get('textarea').setValue('第一个问题')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')

    await wrapper.get('textarea').setValue('第二个问题')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')

    second.resolve({
      session_id: 'session-ui-4',
      answer: '第二次回答',
      latency_ms: 150,
      trace: {
        dense: [{ document_id: 'second-dense', score: 0.89, content: 'second hit' }],
        sparse: [],
        rrf: [],
        rerank: [],
        final_context: []
      }
    })
    await flushUi(wrapper)

    first.resolve({
      session_id: 'session-ui-4',
      answer: '第一次回答（过期）',
      latency_ms: 500,
      trace: {
        dense: [{ document_id: 'first-dense', score: 0.77, content: 'first hit' }],
        sparse: [],
        rrf: [],
        rerank: [],
        final_context: []
      }
    })
    await flushUi(wrapper)

    expect(wrapper.get('[data-test="run-answer"]').text()).toContain('第二次回答')
    expect(wrapper.get('[data-test="run-answer"]').text()).not.toContain('第一次回答（过期）')

    const staleRun = wrapper.vm.runHistory.find((run) => run.query === '第一个问题')
    expect(staleRun.status).toBe('success')
    expect(staleRun.answer).toBe('第一次回答（过期）')
    expect(staleRun.latency_ms).toBe(500)

    const activeRun = wrapper.vm.runHistory.find((run) => run.query === '第二个问题')
    expect(activeRun.status).toBe('success')
    expect(activeRun.answer).toBe('第二次回答')
  })

  it('does not apply stale failure status to active run', async () => {
    const first = deferred()
    const second = deferred()
    runRagExperiment.mockImplementationOnce(() => first.promise).mockImplementationOnce(() => second.promise)

    const wrapper = mount(RagLabPage)

    await wrapper.get('textarea').setValue('先发请求')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')

    await wrapper.get('textarea').setValue('后发请求')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')

    second.resolve({
      session_id: 'session-ui-5',
      answer: '后发请求成功',
      latency_ms: 120,
      trace: {
        dense: [{ document_id: 'latest-dense', score: 0.95, content: 'latest hit' }],
        sparse: [],
        rrf: [],
        rerank: [],
        final_context: []
      }
    })
    await flushUi(wrapper)

    first.reject(new Error('stale failure'))
    await flushUi(wrapper)

    expect(wrapper.get('[data-test="run-answer"]').text()).toContain('后发请求成功')
    expect(wrapper.get('[data-test="run-answer"]').text()).toContain('完成')
    expect(wrapper.get('[data-test="run-answer"]').text()).not.toContain('请求失败')

    const staleRun = wrapper.vm.runHistory.find((run) => run.query === '先发请求')
    expect(staleRun.status).toBe('failed')
    expect(staleRun.trace_available).toBe(false)

    const activeRun = wrapper.vm.runHistory.find((run) => run.query === '后发请求')
    expect(activeRun.status).toBe('success')
    expect(activeRun.answer).toBe('后发请求成功')
  })

  it('reuses chat session id after first successful submission', async () => {
    runRagExperiment
      .mockResolvedValueOnce({
        session_id: 'session-reuse-1',
        answer: 'first',
        latency_ms: 100,
        trace: {
          dense: [],
          sparse: [],
          rrf: [],
          rerank: [],
          final_context: []
        }
      })
      .mockResolvedValueOnce({
        session_id: 'session-reuse-1',
        answer: 'second',
        latency_ms: 120,
        trace: {
          dense: [],
          sparse: [],
          rrf: [],
          rerank: [],
          final_context: []
        }
      })

    const wrapper = mount(RagLabPage)

    await wrapper.get('textarea').setValue('第一次提问')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')
    await flushUi(wrapper)

    await wrapper.get('textarea').setValue('第二次提问')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')
    await flushUi(wrapper)

    expect(runRagExperiment).toHaveBeenNthCalledWith(
      1,
      expect.objectContaining({
        session_id: null,
        message: '第一次提问'
      })
    )
    expect(runRagExperiment).toHaveBeenNthCalledWith(
      2,
      expect.objectContaining({
        session_id: 'session-reuse-1',
        message: '第二次提问'
      })
    )
  })

  it('does not let stale response override active chat session id', async () => {
    const first = deferred()
    const second = deferred()
    runRagExperiment.mockImplementationOnce(() => first.promise).mockImplementationOnce(() => second.promise)

    const wrapper = mount(RagLabPage)

    await wrapper.get('textarea').setValue('第一次提问')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')

    await wrapper.get('textarea').setValue('第二次提问')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')

    second.resolve({
      session_id: 'session-new',
      answer: '第二次回答',
      latency_ms: 120,
      trace: {
        dense: [],
        sparse: [],
        rrf: [],
        rerank: [],
        final_context: []
      }
    })
    await flushUi(wrapper)

    first.resolve({
      session_id: 'session-old',
      answer: '第一次回答（过期）',
      latency_ms: 520,
      trace: {
        dense: [],
        sparse: [],
        rrf: [],
        rerank: [],
        final_context: []
      }
    })
    await flushUi(wrapper)

    await wrapper.get('textarea').setValue('第三次提问')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')
    await flushUi(wrapper)

    expect(runRagExperiment).toHaveBeenNthCalledWith(
      3,
      expect.objectContaining({
        session_id: 'session-new',
        message: '第三次提问'
      })
    )
  })

  it('renders tabs with 问题工作台 and 分词测试 panels', async () => {
    const wrapper = mount(RagLabPage)

    // Check that both tab panes exist
    const tabPanes = wrapper.findAllComponents({ name: 'ElTabPane' })
    expect(tabPanes.length).toBe(2)
    expect(tabPanes[0].props('label')).toBe('问题工作台')
    expect(tabPanes[1].props('label')).toBe('分词测试')
  })

  it('renders QuestionWorkbench and RetrievalTracePanel in 问题工作台 tab', async () => {
    const wrapper = mount(RagLabPage)

    // Check that QuestionWorkbench is rendered
    expect(wrapper.findComponent(QuestionWorkbench).exists()).toBe(true)
    // Check that RetrievalTracePanel is rendered
    expect(wrapper.findComponent({ name: 'RetrievalTracePanel' }).exists()).toBe(true)
  })

  it('renders TokenizationTestPanel in 分词测试 tab', async () => {
    const wrapper = mount(RagLabPage)

    // Check that TokenizationTestPanel is rendered
    expect(wrapper.findComponent(TokenizationTestPanel).exists()).toBe(true)
  })

  it('defaults to workbench tab', async () => {
    const wrapper = mount(RagLabPage)

    // Check that activeTab is set to 'workbench'
    expect(wrapper.vm.activeTab).toBe('workbench')
  })
})
