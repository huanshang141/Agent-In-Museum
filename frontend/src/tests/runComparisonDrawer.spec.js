import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import RunComparisonDrawer from '../components/rag-lab/RunComparisonDrawer.vue'
import RagLabPage from '../pages/RagLabPage.vue'

describe('RunComparisonDrawer', () => {
  it('renders two run columns with answer and metadata', () => {
    const wrapper = mount(RunComparisonDrawer, {
      global: {
        stubs: {
          ElDrawer: {
            template: '<section><slot /></section>'
          }
        }
      },
      props: {
        visible: true,
        leftRun: {
          query: '问题A',
          answer: '回答A',
          templateId: 't-a',
          latency_ms: 120,
          submitted_at: '2026-03-31 09:00:00'
        },
        rightRun: {
          query: '问题B',
          answer: '回答B',
          templateId: null,
          latency_ms: 180,
          submitted_at: '2026-03-31 09:01:00'
        }
      }
    })

    expect(wrapper.text()).toContain('回答A')
    expect(wrapper.text()).toContain('回答B')
    expect(wrapper.text()).toContain('延迟')
  })
})

describe('RagLabPage run comparison flow', () => {
  it('adds history and opens comparison drawer for latest two runs', async () => {
    const wrapper = mount(RagLabPage)

    await wrapper.get('textarea').setValue('第一个问题')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')
    await wrapper.get('textarea').setValue('第二个问题')
    await wrapper.get('[data-test="submit-btn"]').trigger('click')

    expect(wrapper.get('[data-test="run-history"]').text()).toContain('第二个问题')
    expect(wrapper.get('[data-test="run-history"]').text()).toContain('第一个问题')

    await wrapper.get('[data-test="open-comparison-btn"]').trigger('click')

    expect(wrapper.text()).toContain('运行结果对比')
    expect(wrapper.text()).toContain('回答预览：第二个问题')
    expect(wrapper.text()).toContain('回答预览：第一个问题')
  })
})
