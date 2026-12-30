import { afterEach, describe, expect, it, vi } from 'vitest'

// `tests/support/setup.ts` の差し替えではなく、実物を確かめる。
const { discardPage, reloadWhenRestoredFromHistory } =
  await vi.importActual<typeof import('./pageNavigation')>('./pageNavigation')

/** 登録して、画面の離脱・表示のイベントを送れるようにする。 */
function register() {
  const reload = vi.fn()
  // jsdom の `location.reload` は差し替えられないので、`window` ごと置き換える。
  const fakeWindow = Object.assign(new EventTarget(), { location: { reload } })
  vi.stubGlobal('window', fakeWindow)
  reloadWhenRestoredFromHistory()
  const transition = (type: 'pagehide' | 'pageshow', persisted: boolean) =>
    fakeWindow.dispatchEvent(new PageTransitionEvent(type, { persisted }))
  return { reload, transition }
}

const isBodyHidden = () => document.body.style.display === 'none'

describe('reloadWhenRestoredFromHistory', () => {
  afterEach(() => document.body.removeAttribute('style'))

  it('メモリに残して離れるときに本文を隠し、復元されたら隠したまま読み直す', () => {
    const { reload, transition } = register()

    transition('pagehide', true)
    expect(isBodyHidden()).toBe(true)
    transition('pageshow', true)

    expect(reload).toHaveBeenCalledOnce()
    expect(isBodyHidden()).toBe(true)
  })

  it('メモリに残さない離脱と、通常の表示では、何もしない', () => {
    const { reload, transition } = register()

    transition('pagehide', false)
    transition('pageshow', false)

    expect(isBodyHidden()).toBe(false)
    expect(reload).not.toHaveBeenCalled()
  })
})

describe('discardPage', () => {
  afterEach(() => document.body.removeAttribute('style'))

  it('本文を隠してから、クエリを落とした同じパスに、履歴を置き換えて移る', () => {
    const isHiddenAtReplace: boolean[] = []
    const replace = vi.fn(() => isHiddenAtReplace.push(isBodyHidden()))
    vi.stubGlobal('window', {
      location: { pathname: '/search/', search: '?q=secret', hash: '#top', replace },
    })

    discardPage()

    expect(replace).toHaveBeenCalledExactlyOnceWith('/search/')
    expect(isHiddenAtReplace).toEqual([true])
  })

  it('移り先を指定すると、本文を隠してからそこへ移る', () => {
    const isHiddenAtReplace: boolean[] = []
    const replace = vi.fn(() => isHiddenAtReplace.push(isBodyHidden()))
    vi.stubGlobal('window', { location: { pathname: '/account/tokens', replace } })

    discardPage('/account/login?next=/account/tokens')

    expect(replace).toHaveBeenCalledExactlyOnceWith('/account/login?next=/account/tokens')
    expect(isHiddenAtReplace).toEqual([true])
  })
})
