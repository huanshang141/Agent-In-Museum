import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import StageResultTable from '../components/rag-lab/StageResultTable.vue'

describe('StageResultTable', () => {
  function mountTable(rows) {
    return mount(StageResultTable, {
      props: { rows },
      global: {
        stubs: {
          ElTable: {
            props: ['data'],
            template: '<div data-test="table-data">{{ JSON.stringify(data) }}</div>'
          },
          ElTableColumn: true
        }
      }
    })
  }

  it('maps rank id score and content with expected formatting', () => {
    const wrapper = mountTable([{ rank: 4, document_id: 'doc-4', score: 0.12345, content: 'dense hit snippet' }])

    const tableData = wrapper.get('[data-test="table-data"]').text()
    expect(tableData).toContain('doc-4')
    expect(tableData).toContain('0.123')
    expect(tableData).toContain('dense hit snippet')
    expect(tableData).toContain('"rank":4')
  })

  it('falls back to id text chunk and generated rank', () => {
    const wrapper = mountTable([{ id: 'chunk-9', text: 'text fallback' }, { id: 'chunk-10', chunk: 'chunk fallback' }])

    const tableData = wrapper.get('[data-test="table-data"]').text()
    expect(tableData).toContain('chunk-9')
    expect(tableData).toContain('chunk-10')
    expect(tableData).toContain('text fallback')
    expect(tableData).toContain('chunk fallback')
    expect(tableData).toContain('"rank":1')
    expect(tableData).toContain('"rank":2')
    expect(tableData).toContain('"score":"-"')
  })
})
