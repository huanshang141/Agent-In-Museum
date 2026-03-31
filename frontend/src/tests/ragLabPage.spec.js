import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import RagLabPage from '../pages/RagLabPage.vue'
import QuestionWorkbench from '../components/rag-lab/QuestionWorkbench.vue'

describe('RagLabPage', () => {
  it('captures and renders latest submitted payload from workbench', async () => {
    const wrapper = mount(RagLabPage)

    await wrapper.get('textarea').setValue('  四羊方尊有什么历史价值？  ')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')

    expect(wrapper.get('[data-test="latest-submission"]').text()).toContain('四羊方尊有什么历史价值？')
    expect(wrapper.get('[data-test="latest-submission"]').text()).toContain('templateId')
  })

  it('shows preview trace stage data after normal submit flow', async () => {
    const wrapper = mount(RagLabPage)

    await wrapper.get('textarea').setValue('青铜器纹饰有哪些象征意义？')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')

    expect(wrapper.get('[data-test="active-stage-meta"]').text()).toContain('preview-dense-1')
  })

  it('prefers provided trace over preview trace', async () => {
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

    expect(wrapper.get('[data-test="active-stage-meta"]').text()).toContain('real-dense-1')
    expect(wrapper.text()).not.toContain('preview-dense-1')
  })
})
