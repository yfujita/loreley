// 本文プレビューのダイアログ(UI 6 章、UI v0.2 6.7)。開閉・取得とのつなぎはページのテスト。
import { DOMWrapper, flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import type { DocumentContentResponse } from '@/search/api'
import { toLinkHref } from '@/shared/lib/externalLink'
import type { PreviewState } from '@/search/lib/previewState'

import { documentContent } from '../../../tests/support/search/fixtures/documentContent'
import { searchResults } from '../../../tests/support/search/fixtures/searchResults'
import { mountSearch } from '../../../tests/support/search/mount'
import PreviewDialog from './PreviewDialog.vue'

const [row] = searchResults.mixed().items
const dialog = () => new DOMWrapper(document.body).get('[data-testid="dlg-preview"]')

async function mountDialog(preview: PreviewState, item = row!) {
  const { wrapper } = await mountSearch(PreviewDialog, {
    props: { isOpen: true, item, preview },
  })
  await flushPromises()
  return wrapper
}

const ready = (page: DocumentContentResponse = documentContent.firstPage()): PreviewState => ({
  status: 'ready',
  pages: [page],
  moreError: null,
  isLoadingMore: false,
})

describe('見出しと出典', () => {
  it('リンクにできる `url` でも、見出しに a がない', async () => {
    expect(toLinkHref(row!.url)).not.toBeNull()

    await mountDialog(ready())

    expect(dialog().get('h2').text()).toBe(row!.title)
    expect(dialog().find('h2 a').exists()).toBe(false)
    expect(dialog().find('a').exists()).toBe(false)
  })

  it('見出しがダイアログの名前になる', async () => {
    await mountDialog(ready())

    const heading = dialog().get('h2')
    expect(dialog().attributes('role')).toBe('dialog')
    expect(dialog().attributes('aria-modal')).toBe('true')
    expect(dialog().attributes('aria-labelledby')).toBe(heading.attributes('id'))
    expect(heading.attributes('tabindex')).toBe('-1')
  })

  it('取得前は結果の行の値を出し、本文の領域に読み込み中を出す', async () => {
    await mountDialog({ status: 'loading' })

    expect(dialog().get('h2').text()).toBe(row!.title)
    expect(dialog().text()).toContain(row!.url)
    expect(dialog().find('time').exists()).toBe(true)
    const skeleton = dialog().get('[data-testid="q2-state-loading"]')
    expect(skeleton.attributes('aria-busy')).toBe('true')
    expect(skeleton.find('[role="status"]').exists()).toBe(false)
    expect(dialog().get('[role="status"]').text()).toBe('本文を読み込んでいます')
  })

  it('取得後は SEP-02 の値にする。更新日は結果の行の値のまま', async () => {
    await mountDialog(
      ready({ ...documentContent.firstPage(), title: '改訂後の題', url: null, path: '/new/path' }),
    )

    expect(dialog().get('h2').text()).toBe('改訂後の題')
    expect(dialog().text()).toContain('/new/path')
    expect(dialog().text()).not.toContain(row!.url)
    expect(dialog().get('time').attributes('datetime')).toBe(row!.source_updated_at)
  })

  it('タイトルが空なら「(タイトルなし)」', async () => {
    await mountDialog({ status: 'loading' }, { ...row!, title: '' })

    expect(dialog().get('h2').text()).toBe('(タイトルなし)')
  })
})

describe('最初の読み込みの失敗', () => {
  it('404 は再試行のない専用の表示', async () => {
    await mountDialog({
      status: 'error',
      isRetrying: false,
      error: { kind: 'document_not_found', isRetryable: false, note: 'HTTP 404' },
    })

    const block = dialog().get('[data-testid="q2-state-notfound"]')
    expect(block.attributes('role')).toBe('alert')
    expect(block.get('h3').text()).toBe('この文書は削除されたか、見つかりません')
    expect(block.find('button').exists()).toBe(false)
    expect(block.find('img').attributes('src')).toContain('mascot-face-pout')
  })

  it('想定外の 4xx は、開き直しを案内し、再試行を出さない', async () => {
    await mountDialog({
      status: 'error',
      isRetrying: false,
      error: { kind: 'unexpected_rejection', isRetryable: false, note: 'HTTP 405' },
    })

    const block = dialog().get('[data-testid="q2-state-error"]')
    expect(block.get('h3').text()).toBe('予期しないエラーが発生しました')
    expect(block.get('.state-block__message').text()).toBe(
      'ダイアログを閉じて、開き直してください。',
    )
    expect(block.find('button').exists()).toBe(false)
  })

  it('再試行できる失敗は「再試行」を出し、送信中は押しても送らない', async () => {
    const error = { kind: 'network', isRetryable: true, note: null } as const
    const wrapper = await mountDialog({ status: 'error', isRetrying: false, error })
    const block = dialog().get('[data-testid="q2-state-error"]')
    expect(block.find('img').attributes('src')).toContain('mascot-face-surprised')

    await block.get('button').trigger('click')
    expect(wrapper.emitted('retry')).toHaveLength(1)

    await wrapper.setProps({ preview: { status: 'error', isRetrying: true, error } })
    expect(block.get('button').text()).toBe('再試行しています')
    expect(block.get('button').attributes('aria-disabled')).toBe('true')
    await block.get('button').trigger('click')
    expect(wrapper.emitted('retry')).toHaveLength(1)
  })
})

describe('閉じる操作', () => {
  it('× と Esc で close を頼む', async () => {
    const wrapper = await mountDialog(ready())

    await dialog().get('button[aria-label="閉じる"]').trigger('click')
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()

    expect(wrapper.emitted('close')).toHaveLength(2)
  })
})
