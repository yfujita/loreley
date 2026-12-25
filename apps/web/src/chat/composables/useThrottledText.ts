// 生成中の文を、一定の間隔でしか反映しない。`delta` のたびに Markdown 全体を解析し直すと、長い回答で重くなる。
import { onScopeDispose, shallowRef, watch } from 'vue'

export const RENDER_INTERVAL_MS = 100

export function useThrottledText(text: () => string, isStreaming: () => boolean) {
  const throttled = shallowRef(text())
  let timer: number | null = null

  function clearTimer(): void {
    if (timer !== null) window.clearTimeout(timer)
    timer = null
  }

  watch([text, isStreaming], ([latest, streaming]) => {
    // 生成が終わったときと、文が消えたとき(段階の切り替え)は、待たずに反映する。
    if (!streaming || latest === '') {
      clearTimer()
      throttled.value = latest
      return
    }
    timer ??= window.setTimeout(() => {
      timer = null
      throttled.value = text()
    }, RENDER_INTERVAL_MS)
  })
  onScopeDispose(clearTimer)

  return throttled
}
