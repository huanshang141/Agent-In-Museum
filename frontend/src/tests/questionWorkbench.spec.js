import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { describe, expect, it } from 'vitest'
import QuestionWorkbench from '../components/rag-lab/QuestionWorkbench.vue'

describe('QuestionWorkbench', () => {
  it('emits submit with trimmed query payload', async () => {
    const wrapper = mount(QuestionWorkbench, {
      props: {
        templates: [
          { id: 't1', label: '模板1', query: '模板问题' }
        ]
      }
    })

    await wrapper.get('textarea').setValue('  四羊方尊有什么历史价值？  ')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')

    expect(wrapper.emitted('submit')).toBeTruthy()
    expect(wrapper.emitted('submit')[0][0]).toEqual({
      query: '四羊方尊有什么历史价值？',
      templateId: null
    })
  })

  it('fills query when selecting a template', async () => {
    const wrapper = mount(QuestionWorkbench, {
      props: {
        templates: [
          { id: 'artifact-history', label: '文物历史背景', query: '请介绍四羊方尊的历史背景与文化意义。' }
        ]
      }
    })

    const select = wrapper.getComponent({ name: 'ElSelect' })
    select.vm.$emit('update:modelValue', 'artifact-history')
    select.vm.$emit('change', 'artifact-history')
    await nextTick()

    expect(wrapper.get('textarea').element.value).toBe('请介绍四羊方尊的历史背景与文化意义。')
  })

  it('does not emit submit for empty query', async () => {
    const wrapper = mount(QuestionWorkbench)

    await wrapper.get('textarea').setValue('   ')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')

    expect(wrapper.emitted('submit')).toBeFalsy()
  })
})
