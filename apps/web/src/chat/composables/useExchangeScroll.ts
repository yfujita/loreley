// 会話の列のスクロール(CV 4.2・6 章)。送信した質問を上部バーの下へ寄せ、その後は追従しない。
import { nextTick, onScopeDispose, watch } from 'vue'

export const exchangeElementId = (id: number) => `exchange-${id}`

/** 固定した入力欄の高さを CSS に渡す(フォーカス先が隠れないための `scroll-padding-bottom` と、最後の項目の高さ)。 */
export function useDockHeight(dock: () => HTMLElement | null): void {
  const root = document.documentElement
  let frame = 0
  const observer = new ResizeObserver(([entry]) => {
    const height = entry?.borderBoxSize[0]?.blockSize
    if (height === undefined) return
    // この値はページの高さを変え、スクロールバーの出入りで入力欄の幅も変わりうる。通知の中で書くと
    // 「ResizeObserver loop」のエラーになるので、次の描画の前に反映する。
    frame = requestAnimationFrame(() => root.style.setProperty('--q-dock-h', `${height}px`))
  })
  watch(
    dock,
    (element) => {
      observer.disconnect()
      if (element !== null) observer.observe(element)
    },
    { immediate: true, flush: 'post' },
  )
  onScopeDispose(() => {
    observer.disconnect()
    cancelAnimationFrame(frame)
    root.style.removeProperty('--q-dock-h')
  })
}

export async function scrollToExchange(id: number): Promise<void> {
  await nextTick()
  // 上部バーの分は CSS の `scroll-padding-top` が空ける。
  document.getElementById(exchangeElementId(id))?.scrollIntoView({ block: 'start' })
}
