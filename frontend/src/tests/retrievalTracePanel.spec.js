import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import RetrievalTracePanel from '../components/rag-lab/RetrievalTracePanel.vue'

describe('RetrievalTracePanel', () => {
  it('shows stage titles and renders selected stage rows', async () => {
    const wrapper = mount(RetrievalTracePanel, {
      props: {
        trace: {
          dense: [{ document_id: 'd1', score: 0.91 }],
          sparse: [],
          rrf: [{ document_id: 'r1', score: 0.67 }],
          rerank: [{ document_id: 're1', score: 0.98 }],
          final_context: [{ document_id: 'f1', score: 1 }]
        }
      }
    })

    expect(wrapper.text()).toContain('Dense')
    expect(wrapper.text()).toContain('Sparse')
    expect(wrapper.text()).toContain('RRF')
    expect(wrapper.text()).toContain('Rerank')
    expect(wrapper.text()).toContain('Final')

    expect(wrapper.text()).toContain('d1')

    await wrapper.get('[data-test="stage-btn-rerank"]').trigger('click')
    expect(wrapper.text()).toContain('re1')
  })
})
