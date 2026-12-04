// S2 の設定値カード: 説明は改行を保って、HTML として解釈せずに表示する(sources v0.2 1.1・1.2)。
import { describe, expect, it } from 'vitest'

import { sourceDetail, sourceDetails } from '../../../../../tests/support/admin/fixtures/sources'
import { mountInLayout } from '../../../../../tests/support/admin/mount'
import { ROUTE_STUBS } from '../../../../../tests/support/admin/routeStubs'
import { buildSourceSettingsRows } from '../models/settingsView'
import SourceSettingsCard from './SourceSettingsCard.vue'

async function mountCard(detail: ReturnType<typeof sourceDetail>) {
  const { wrapper } = await mountInLayout(SourceSettingsCard, {
    props: { rows: buildSourceSettingsRows(detail, 'Asia/Tokyo') },
    routes: ROUTE_STUBS,
  })
  return wrapper
}

/** 「説明」の行の値(`dd`)。 */
function descriptionValue(wrapper: Awaited<ReturnType<typeof mountCard>>) {
  const term = wrapper.findAll('dt').find((dt) => dt.text().startsWith('説明'))
  if (term === undefined) throw new Error('「説明」の行がありません')
  return term.element.nextElementSibling as HTMLElement
}

describe('SourceSettingsCard の説明の行', () => {
  it('種別の次(取得元のパスの前)に「説明」が並ぶ', async () => {
    const wrapper = await mountCard(sourceDetails.withDescription())

    const labels = wrapper.findAll('dt').map((dt) => dt.text())
    expect(labels.slice(0, 4)).toEqual(['識別子', '種別', '説明', '取得元のパス'])
  })

  it('改行・空行を保って表示する(textContent は改行のまま。CSS の pre-wrap で見せる)', async () => {
    const wrapper = await mountCard(sourceDetails.withDescription())

    const description = wrapper.get('[data-testid="s2-description"]')
    expect(description.element.textContent).toBe(
      '全社員向けの社内規程集。\n\n人事・総務・経理の規程を収録',
    )
    // 値の要素に付ける CSS(`pre-wrap`・`overflow-wrap: anywhere`)は、単体テストでは計算されないので、クラスで確かめる(見た目は E2E)
    expect(description.classes()).toContain('source-settings__description')
  })

  it('HTML に見える文字は、タグとして解釈せず文字のまま出す(要素を作らない)', async () => {
    const wrapper = await mountCard(
      sourceDetail({
        description: '<b>太字</b>\n<img src=x onerror=alert(1)>\n<script>x</script>',
      }),
    )

    const description = wrapper.get('[data-testid="s2-description"]')
    expect(description.element.textContent).toBe(
      '<b>太字</b>\n<img src=x onerror=alert(1)>\n<script>x</script>',
    )
    expect(description.element.children).toHaveLength(0)
    expect(wrapper.find('[data-testid="s2-settings-card"] b').exists()).toBe(false)
    expect(wrapper.find('[data-testid="s2-settings-card"] img').exists()).toBe(false)
    expect(wrapper.find('[data-testid="s2-settings-card"] script').exists()).toBe(false)
  })

  it('未設定は、補助色の「未設定」', async () => {
    const wrapper = await mountCard(sourceDetail({ description: null }))

    const value = descriptionValue(wrapper)
    expect(value.textContent).toContain('未設定')
    expect(value.querySelector('.text-on-surface-variant')?.textContent).toBe('未設定')
    expect(wrapper.find('[data-testid="s2-description"]').exists()).toBe(false)
  })

  it('読めないときは「—」と補足(未設定とは違う)', async () => {
    const wrapper = await mountCard(sourceDetails.malformedDescription())

    const value = descriptionValue(wrapper)
    expect(value.textContent).toContain('—')
    expect(value.textContent).not.toContain('未設定')
    expect(wrapper.text()).toContain('保存されている値を読めません')
    expect(wrapper.find('[data-testid="s2-description"]').exists()).toBe(false)
  })
})
