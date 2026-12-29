import { describe, expect, it, vi } from 'vitest'

// `tests/support/setup.ts` の差し替えではなく、実物を確かめる。
const { reloadWhenRestoredFromHistory } =
  await vi.importActual<typeof import('./pageNavigation')>('./pageNavigation')

/** 登録して `pageshow` を送り、読み直しの呼び出しを返す。 */
function showPageAfterRegistration(persisted: boolean) {
  const reload = vi.fn()
  // jsdom の `location.reload` は差し替えられないので、`window` ごと置き換える。
  const fakeWindow = Object.assign(new EventTarget(), { location: { reload } })
  vi.stubGlobal('window', fakeWindow)
  reloadWhenRestoredFromHistory()
  fakeWindow.dispatchEvent(new PageTransitionEvent('pageshow', { persisted }))
  return reload
}

describe('reloadWhenRestoredFromHistory', () => {
  it('画面がメモリごと復元されたら読み直す', () => {
    expect(showPageAfterRegistration(true)).toHaveBeenCalledOnce()
  })

  it('通常の表示では読み直さない', () => {
    expect(showPageAfterRegistration(false)).not.toHaveBeenCalled()
  })
})
