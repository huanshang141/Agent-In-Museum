import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import RagLabPage from '../pages/RagLabPage.vue'

describe('RagLabPage', () => {
  it('captures and renders latest submitted payload from workbench', async () => {
    const wrapper = mount(RagLabPage)

    await wrapper.get('textarea').setValue('  四羊方尊有什么历史价值？  ')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')

    expect(wrapper.get('[data-test="latest-submission"]').text()).toContain('四羊方尊有什么历史价值？')
    expect(wrapper.get('[data-test="latest-submission"]').text()).toContain('templateId')
  })
})
