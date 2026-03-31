import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { describe, expect, it } from 'vitest'
import App from '../App.vue'

describe('App navigation', () => {
  it('switches between API page and RAG lab in both directions', async () => {
    const wrapper = mount(App)

    expect(wrapper.find('.page-switch.el-radio-group').exists()).toBe(true)
    expect(wrapper.text()).toContain('认证')
    expect(wrapper.find('h2').exists()).toBe(false)

    const controls = wrapper.findAll('.page-switch input[type="radio"]')
    expect(controls).toHaveLength(2)

    await controls[1].setValue(true)
    await nextTick()
    expect(wrapper.find('.rag-lab-page h2').exists()).toBe(true)
    expect(wrapper.find('.rag-lab-page h2').text()).toBe('RAG实验台')
    expect(wrapper.text()).not.toContain('认证')

    await controls[0].setValue(true)
    await nextTick()
    expect(wrapper.text()).toContain('认证')
    expect(wrapper.find('.rag-lab-page h2').exists()).toBe(false)
  })
})
