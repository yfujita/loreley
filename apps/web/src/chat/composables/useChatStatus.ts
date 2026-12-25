// Chat が使えるかと、表示する送り先(CF 3.1・4.1・4.4)。
import { ref, shallowRef } from 'vue'

import { fetchChatStatus, type ChatDestination, type ChatStatus } from '@/shared/api/chatStatus'

export type Availability = 'loading' | 'unavailable' | 'enabled' | 'disabled'

export type ReloadResult = {
  outcome: 'enabled' | 'disabled' | 'failed'
  /** 会話がある間に、表示する送り先が変わった */
  isDestinationChanged: boolean
}

export function useChatStatus(hasExchanges: () => boolean) {
  const availability = ref<Availability>('loading')
  /** 最後に読めた送り先。無効になっても、生成中の表示のために残す。 */
  const destination = shallowRef<ChatDestination | null>(null)
  const isDestinationChanged = ref(false)
  // 後から始めた読み込みの結果を、前の読み込みの遅れた応答で上書きしないための番号。
  let latestRequest = 0

  /** 反映して、送り先が変わったかを返す。 */
  function apply(status: ChatStatus): boolean {
    if (!status.enabled) {
      availability.value = 'disabled'
      return false
    }
    const { llmHost, llmModel } = status
    const shown = destination.value
    const isChanged =
      shown !== null && (shown.llmHost !== llmHost || shown.llmModel !== llmModel) && hasExchanges()
    if (isChanged) isDestinationChanged.value = true
    destination.value = { llmHost, llmModel }
    availability.value = 'enabled'
    return isChanged
  }

  /** 画面を開いたときと、「再試行」。失敗したら「利用不可」にする。 */
  async function load(): Promise<void> {
    availability.value = 'loading'
    const request = ++latestRequest
    try {
      const status = await fetchChatStatus()
      if (request === latestRequest) apply(status)
    } catch {
      if (request === latestRequest) availability.value = 'unavailable'
    }
  }

  /** 読み直し。失敗しても、画面の状態と表示中の送り先を変えない(会話を使えるまま残す)。 */
  async function reload(): Promise<ReloadResult> {
    const request = ++latestRequest
    let status: ChatStatus
    try {
      status = await fetchChatStatus()
    } catch {
      return { outcome: 'failed', isDestinationChanged: false }
    }
    const isChanged = request === latestRequest && apply(status)
    return { outcome: status.enabled ? 'enabled' : 'disabled', isDestinationChanged: isChanged }
  }

  /** 送信が「無効」で失敗した。先に始めた読み込みの応答は捨てる。 */
  function markDisabled(): void {
    latestRequest++
    availability.value = 'disabled'
  }

  function acknowledgeDestination(): void {
    isDestinationChanged.value = false
  }

  return {
    availability,
    destination,
    isDestinationChanged,
    load,
    reload,
    markDisabled,
    acknowledgeDestination,
  }
}
