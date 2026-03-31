import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'

describe('frontend test harness', () => {
  it('mounts a Vue component with @vue/test-utils', () => {
    const wrapper = mount({
      template: '<section data-testid="smoke">Smoke Ready</section>'
    })

    expect(wrapper.get('[data-testid="smoke"]').text()).toBe('Smoke Ready')
  })
})
