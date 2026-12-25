import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { effectScope, nextTick, ref } from 'vue'

import { RENDER_INTERVAL_MS, useThrottledText } from './useThrottledText'

beforeEach(() => {
  vi.useFakeTimers()
})
afterEach(() => {
  vi.useRealTimers()
})

function setup() {
  const text = ref('a')
  const isStreaming = ref(true)
  const scope = effectScope()
  const shown = scope.run(() =>
    useThrottledText(
      () => text.value,
      () => isStreaming.value,
    ),
  )!
  const update = async (next: string) => {
    text.value = next
    await nextTick()
  }
  return { shown, isStreaming, update, scope }
}

describe('useThrottledText', () => {
  it('生成中は、間隔が経つまで反映せず、経ったときの最新の文にする', async () => {
    const { shown, update } = setup()
    await update('ab')
    vi.advanceTimersByTime(RENDER_INTERVAL_MS - 1)
    await update('abc')
    expect(shown.value).toBe('a')

    vi.advanceTimersByTime(1)

    expect(shown.value).toBe('abc')
    expect(vi.getTimerCount()).toBe(0)
  })

  it('生成が終わったら、待たずに反映する', async () => {
    const { shown, isStreaming, update } = setup()
    await update('ab')

    isStreaming.value = false
    await nextTick()

    expect(shown.value).toBe('ab')
    expect(vi.getTimerCount()).toBe(0)
  })

  it('文が消えたら、待たずに反映する', async () => {
    const { shown, update } = setup()

    await update('')

    expect(shown.value).toBe('')
  })

  it('使う側がなくなったら、タイマーを残さない', async () => {
    const { scope, update } = setup()
    await update('ab')

    scope.stop()

    expect(vi.getTimerCount()).toBe(0)
  })
})
