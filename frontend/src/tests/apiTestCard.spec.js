import { describe, expect, it, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import ApiTestCard from '../components/ApiTestCard.vue'

vi.mock('../utils/request.js', () => ({
  default: vi.fn(),
  tokenManager: {
    getToken: vi.fn(() => 'test-token'),
    setToken: vi.fn()
  }
}))

import request from '../utils/request.js'

describe('ApiTestCard', () => {
  beforeEach(() => {
    vi.mocked(request).mockReset()
    vi.mocked(request).mockResolvedValue({})
  })

  it('initializes optional number fields as null and omits empty values in payload', async () => {
    const endpoint = {
      id: 'send_message',
      name: '发送聊天消息',
      method: 'POST',
      path: '/api/v1/chat/ask',
      requiresAuth: true,
      fields: [
        { name: 'session_id', label: '会话ID', type: 'text', required: true },
        { name: 'message', label: '消息内容', type: 'textarea', required: true },
        { name: 'rerank_provider', label: '重排服务商 (可选)', type: 'text', required: false },
        { name: 'rerank_model', label: '重排模型 (可选)', type: 'text', required: false },
        { name: 'rerank_top_n', label: '重排Top N (可选)', type: 'number', required: false },
        { name: 'rerank_timeout_ms', label: '重排超时毫秒 (可选)', type: 'number', required: false }
      ]
    }

    const wrapper = mount(ApiTestCard, {
      props: { endpoint }
    })

    const vm = wrapper.vm
    expect(vm.formData.rerank_top_n).toBeNull()
    expect(vm.formData.rerank_timeout_ms).toBeNull()

    vm.formData.session_id = 'test-session'
    vm.formData.message = 'test message'

    await wrapper.find('button.el-button--primary').trigger('click')
    await vi.waitFor(() => expect(request).toHaveBeenCalled())

    const callArgs = vi.mocked(request).mock.calls[0][0]
    expect(callArgs.data).not.toHaveProperty('rerank_top_n')
    expect(callArgs.data).not.toHaveProperty('rerank_timeout_ms')
  })
})
