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
      templateId: null,
      rerankConfig: {
        provider: 'auto',
        model: null,
        top_n: null,
        timeout_ms: null
      }
    })
  })

  it('emits submit with advanced rerank config', async () => {
    const wrapper = mount(QuestionWorkbench)

    await wrapper.get('textarea').setValue('青铜器纹饰分析')

    const selects = wrapper.findAllComponents({ name: 'ElSelect' })
    selects[1].vm.$emit('update:modelValue', 'vllm')
    await nextTick()

    await wrapper.get('[data-test="rerank-model"]').setValue('bge-reranker-v2')
    await wrapper.get('[data-test="rerank-top-n"] input').setValue('15')
    await wrapper.get('[data-test="rerank-timeout-ms"] input').setValue('2200')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')

    expect(wrapper.emitted('submit')).toBeTruthy()
    expect(wrapper.emitted('submit')[0][0]).toEqual({
      query: '青铜器纹饰分析',
      templateId: null,
      rerankConfig: {
        provider: 'vllm',
        model: 'bge-reranker-v2',
        top_n: 15,
        timeout_ms: 2200
      }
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

    const select = wrapper.findAllComponents({ name: 'ElSelect' })[0]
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
