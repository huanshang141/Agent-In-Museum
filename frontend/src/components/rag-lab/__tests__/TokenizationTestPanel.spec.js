import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { ref, nextTick } from 'vue'
import TokenizationTestPanel from '../TokenizationTestPanel.vue'
import * as tokenizationApi from '../../../services/tokenizationApi.js'

// Mock the tokenization API
vi.mock('../../../services/tokenizationApi.js', () => ({
  tokenize: vi.fn(),
  TOKENIZATION_MODES: {
    PRECISE: 'precise',
    FULL: 'full'
  }
}))

describe('TokenizationTestPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('renders correctly with initial state', () => {
    const wrapper = mount(TokenizationTestPanel)

    // Check header
    expect(wrapper.find('.panel-header h3').text()).toBe('分词测试')
    expect(wrapper.find('.panel-header p').text()).toContain('jieba')

    // Check input exists
    expect(wrapper.find('[data-test="tokenization-input"]').exists()).toBe(true)

    // Check mode selector with radio buttons
    const modeSelector = wrapper.find('[data-test="mode-selector"]')
    expect(modeSelector.exists()).toBe(true)

    // Check tokenize button is disabled when no input
    const tokenizeBtn = wrapper.find('[data-test="tokenize-btn"]')
    expect(tokenizeBtn.exists()).toBe(true)
    expect(tokenizeBtn.attributes('disabled')).toBeDefined()
  })

  it('enables tokenize button when input is provided', async () => {
    const wrapper = mount(TokenizationTestPanel)

    const input = wrapper.find('[data-test="tokenization-input"]')
    await input.setValue('测试文本')

    const tokenizeBtn = wrapper.find('[data-test="tokenize-btn"]')
    expect(tokenizeBtn.attributes('disabled')).toBeUndefined()
  })

  it('calls tokenize API with correct parameters when button is clicked', async () => {
    const mockResult = {
      tokens: ['自然语言', '处理'],
      token_count: 2,
      mode: 'precise'
    }
    tokenizationApi.tokenize.mockResolvedValue(mockResult)

    const wrapper = mount(TokenizationTestPanel)

    // Enter text
    const input = wrapper.find('[data-test="tokenization-input"]')
    await input.setValue('自然语言处理')

    // Click tokenize button
    const tokenizeBtn = wrapper.find('[data-test="tokenize-btn"]')
    await tokenizeBtn.trigger('click')
    await nextTick()

    // Verify API was called
    expect(tokenizationApi.tokenize).toHaveBeenCalledWith('自然语言处理', 'precise')
  })

  it('displays tokenization results correctly', async () => {
    const mockResult = {
      tokens: ['自然语言', '处理', '是', '人工智能', '的', '重要', '分支'],
      token_count: 7,
      mode: 'precise'
    }
    tokenizationApi.tokenize.mockResolvedValue(mockResult)

    const wrapper = mount(TokenizationTestPanel)

    // Enter text and tokenize
    const input = wrapper.find('[data-test="tokenization-input"]')
    await input.setValue('自然语言处理是人工智能的重要分支')

    const tokenizeBtn = wrapper.find('[data-test="tokenize-btn"]')
    await tokenizeBtn.trigger('click')
    await nextTick()
    await nextTick() // Wait for result to render

    // Check token count display
    expect(wrapper.find('[data-test="token-count"]').text()).toContain('7')

    // Check word cloud displays tokens
    const wordCloud = wrapper.find('[data-test="word-cloud"]')
    expect(wordCloud.exists()).toBe(true)

    // Check token list displays tokens
    const tokenList = wrapper.find('[data-test="token-list"]')
    expect(tokenList.exists()).toBe(true)

    // Verify tokens are rendered
    mockResult.tokens.forEach((token, index) => {
      expect(wrapper.text()).toContain(token)
    })
  })

  it('allows switching between precise and full modes', async () => {
    const wrapper = mount(TokenizationTestPanel)

    // Check default mode is precise
    const modeSelector = wrapper.find('[data-test="mode-selector"]')
    expect(modeSelector.exists()).toBe(true)

    // Get radio labels - Element Plus renders them as labels with the value as text
    const radioLabels = modeSelector.findAll('.el-radio')
    expect(radioLabels.length).toBe(2)

    // Check the radio options exist with correct labels
    expect(wrapper.text()).toContain('精确模式')
    expect(wrapper.text()).toContain('全模式')
  })

  it('shows loading state during tokenization', async () => {
    // Create a promise that we can control
    let resolvePromise
    const promise = new Promise((resolve) => {
      resolvePromise = resolve
    })
    tokenizationApi.tokenize.mockReturnValue(promise)

    const wrapper = mount(TokenizationTestPanel)

    // Enter text
    const input = wrapper.find('[data-test="tokenization-input"]')
    await input.setValue('测试文本')

    // Click tokenize button
    const tokenizeBtn = wrapper.find('[data-test="tokenize-btn"]')
    await tokenizeBtn.trigger('click')
    await nextTick()

    // Check loading state - Element Plus adds is-loading class
    expect(tokenizeBtn.classes()).toContain('is-loading')

    // Resolve the promise
    resolvePromise({ tokens: ['测试', '文本'], token_count: 2, mode: 'precise' })
    await nextTick()
  })

  it('handles empty input gracefully', async () => {
    const wrapper = mount(TokenizationTestPanel)

    // Try to click with empty input
    const tokenizeBtn = wrapper.find('[data-test="tokenize-btn"]')
    await tokenizeBtn.trigger('click')

    // API should not be called
    expect(tokenizationApi.tokenize).not.toHaveBeenCalled()
  })

  it('handles whitespace-only input gracefully', async () => {
    const wrapper = mount(TokenizationTestPanel)

    // Enter only whitespace
    const input = wrapper.find('[data-test="tokenization-input"]')
    await input.setValue('   ')

    // Try to click
    const tokenizeBtn = wrapper.find('[data-test="tokenize-btn"]')
    await tokenizeBtn.trigger('click')

    // API should not be called
    expect(tokenizationApi.tokenize).not.toHaveBeenCalled()
  })

  it('handles API errors gracefully', async () => {
    const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {})
    tokenizationApi.tokenize.mockRejectedValue(new Error('Network error'))

    const wrapper = mount(TokenizationTestPanel)

    // Enter text and tokenize
    const input = wrapper.find('[data-test="tokenization-input"]')
    await input.setValue('测试文本')

    const tokenizeBtn = wrapper.find('[data-test="tokenize-btn"]')
    await tokenizeBtn.trigger('click')
    await nextTick()

    // Loading should stop even on error
    expect(wrapper.find('[data-test="tokenize-btn"]').attributes('loading')).toBeUndefined()

    consoleSpy.mockRestore()
  })
})
