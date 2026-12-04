// データソースを選んでいないときの表示: 未選択(選択肢のリスト)と登録 0 件。
import { describe, expect, it } from 'vitest'

import { mountInLayout } from '../../../../../tests/support/admin/mount'
import { ROUTE_STUBS } from '../../../../../tests/support/admin/routeStubs'
import type { SourceOption } from '../models/sourceOptions'
import NoSourceState from './NoSourceState.vue'

const options: SourceOption[] = [
  { sourceId: 'demo-a', deleting: false, documentCount: { kind: 'value', value: 1284 } },
  {
    sourceId: 'demo-b',
    deleting: false,
    documentCount: { kind: 'unavailable', reason: 'timeout' },
  },
  { sourceId: 'demo-c', deleting: false, documentCount: { kind: 'none' } },
  { sourceId: 'old', deleting: true, documentCount: { kind: 'value', value: 3 } },
]

async function mountState(kind: 'no-source' | 'no-sources', list: SourceOption[] = options) {
  return mountInLayout(NoSourceState, { routes: ROUTE_STUBS, props: { kind, options: list } })
}

describe('NoSourceState', () => {
  it('未選択: 見出し・説明と、データソースのリスト(識別子のリンク+登録文書数)', async () => {
    const { wrapper } = await mountState('no-source')

    const state = wrapper.find('[data-testid="x1-state-no-source"]')
    expect(state.find('h2').text()).toBe('データソースを選んでください')
    const list = wrapper.find('ul[aria-label="データソースの選択"]')
    const items = list.findAll('li')
    expect(items).toHaveLength(4)
    expect(items[0]?.text()).toBe('demo-a1,284 件')
    expect(items[0]?.find('a').attributes('href')).toBe('/documents?source=demo-a')
  })

  it('登録文書数: 取得できない行は「—」+取得できません。値がない行は「—」+読み取れません', async () => {
    const { wrapper } = await mountState('no-source')
    const items = wrapper.findAll('li')

    expect(items[1]?.text()).toBe('demo-b—取得できません')
    expect(items[2]?.text()).toBe('demo-c—読み取れません')
  })

  it('削除中のデータソースは「(削除中)」を添え、リンクにしない', async () => {
    const { wrapper } = await mountState('no-source')
    const deleting = wrapper.findAll('li')[3]

    expect(deleting?.text()).toContain('old(削除中)')
    expect(deleting?.find('a').exists()).toBe(false)
  })

  it('登録が 0 件: 見出しと「データソースを登録」(S3 へ)', async () => {
    const { wrapper } = await mountState('no-sources', [])

    const state = wrapper.find('[data-testid="x1-state-no-sources"]')
    expect(state.find('h2').text()).toBe('データソースがまだ登録されていません')
    const link = state.find('a')
    expect(link.text()).toBe('データソースを登録')
    expect(link.attributes('href')).toBe('/sources/new')
    expect(wrapper.find('ul').exists()).toBe(false)
  })
})
