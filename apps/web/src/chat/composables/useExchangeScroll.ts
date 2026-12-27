// 会話の列のスクロール(CV 4.2・6 章)。送信した質問を上部バーの下へ寄せ、その後は追従しない。
import { nextTick, onScopeDispose, watch } from 'vue'

export const exchangeElementId = (id: number) => `exchange-${id}`
export const DOCK_ELEMENT_ID = 'chat-dock'

function setDockHeight(height: number): void {
  document.documentElement.style.setProperty('--q-dock-h', `${height}px`)
}

/** 固定した入力欄の高さを CSS に渡す(フォーカス先が隠れないための `scroll-padding-bottom` と、最後の項目の高さ、固定する帯の枠の高さ)。 */
export function useDockHeight(dock: () => HTMLElement | null): void {
  const root = document.documentElement
  let frame = 0
  const observer = new ResizeObserver(([entry]) => {
    const height = entry?.borderBoxSize[0]?.blockSize
    if (height === undefined) return
    // この値はページの高さを変え、スクロールバーの出入りで入力欄の幅も変わりうる。通知の中で書くと
    // 「ResizeObserver loop」のエラーになるので、次の描画の前に反映する。
    frame = requestAnimationFrame(() => setDockHeight(height))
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
  // 送信で入力欄が空になると、固定した入力欄は低くなる。`--q-dock-h` が高いままだと、最後の項目の
  // `min-height` が足りず、長い質問は上部バーの下まで寄らない。`ResizeObserver` の反映はこの後になるので、
  // 入力欄の高さが決まる次の描画の前に、ここで測って反映してから寄せる。
  await new Promise((resolve) => requestAnimationFrame(resolve))
  const dock = document.getElementById(DOCK_ELEMENT_ID)
  if (dock !== null) setDockHeight(dock.offsetHeight)
  // 上部バーの分は CSS の `scroll-padding-top` が空ける。
  document.getElementById(exchangeElementId(id))?.scrollIntoView({ block: 'start' })
}
