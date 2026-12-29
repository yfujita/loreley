// 会話の状態と、生成中の要求の番号・通信の管理(CF 3.3・3.4、CFE 5 章)。
import { computed, shallowRef } from 'vue'

import { streamAnswer } from '@/chat/api'
import {
  appendDelta,
  applyStatus,
  cancelExchange,
  completeExchange,
  failExchange,
  startExchange,
  type Conversation,
  type Exchange,
} from '@/chat/lib/conversation'
import {
  DESTINATION_CHANGED_CODE,
  shouldReloadDestination,
  toFailureKind,
  type FailureKind,
} from '@/chat/lib/failure'
import { toHistory } from '@/chat/lib/history'
import type { ChatDestination } from '@/shared/api/chatStatus'

import type { ReloadResult } from './useChatStatus'

type ConversationOptions = {
  /** 画面に表示している送り先 */
  destination: () => ChatDestination | null
  /** 選んでいるデータソース。絞り込みなしは空 */
  sourceIds: () => readonly string[]
  reloadStatus: () => Promise<ReloadResult>
  /** ログイン中の利用者が、この会話の利用者のままか。違うときは、画面を捨てる側で処理が済んでいる */
  confirmUser: () => Promise<boolean>
  markDisabled: () => void
  /** 送信の失敗(409)以外の後の読み直しで、送り先が変わった */
  onDestinationChanged: () => void
  /** 生成中のやり取りが、完了・中止・失敗になった */
  onSettled: (exchange: Exchange) => void
}

const DESTINATION_FAILURES: Record<ReloadResult['outcome'], FailureKind> = {
  enabled: 'destination_changed',
  disabled: 'chat_disabled',
  failed: 'destination_unreadable',
}

export function useConversation(options: ConversationOptions) {
  const exchanges = shallowRef<Conversation>([])
  const isGenerating = computed(() => exchanges.value.at(-1)?.state === 'generating')
  // 中止・新しい会話の後に届く、前の質問の応答を捨てるための番号。
  let currentRequest = 0
  let connection = new AbortController()

  /** 通信の側の処理は、状態を変える直前に必ずここを通して番号を照合する(CF 3.4)。 */
  function ifCurrent(request: number, apply: () => void): void {
    if (request === currentRequest) apply()
  }

  function notifySettled(): void {
    const exchange = exchanges.value.at(-1)
    if (exchange !== undefined) options.onSettled(exchange)
  }

  function settle(next: Conversation): void {
    exchanges.value = next
    notifySettled()
  }

  // 別のタブの利用者の切り替えを通知で捉えそこねても、前の利用者の履歴を送らないための、送信直前の確認。
  // true なら送ってよい。
  async function confirmSender(request: number): Promise<boolean> {
    try {
      const isSameUser = await options.confirmUser()
      return isSameUser && request === currentRequest
    } catch {
      ifCurrent(request, () => {
        settle(failExchange(exchanges.value, toFailureKind({ type: 'server' })))
      })
      return false
    }
  }

  async function send(question: string): Promise<void> {
    // 送信の時点の値を 1 回だけ読む(生成中に読み直しが届いても、送った要求は変わらない)。
    const destination = options.destination()
    if (destination === null || isGenerating.value) return

    const sourceIds = [...options.sourceIds()]

    const request = ++currentRequest
    connection = new AbortController()
    const history = toHistory(exchanges.value)
    exchanges.value = startExchange(exchanges.value, request, question, sourceIds)
    if (history.length > 0 && !(await confirmSender(request))) return

    const result = await streamAnswer(
      {
        question,
        history,
        llm_host: destination.llmHost,
        llm_model: destination.llmModel,
        ...(sourceIds.length > 0 && { source_ids: sourceIds }),
      },
      {
        signal: connection.signal,
        onStatus: (phase) =>
          ifCurrent(request, () => (exchanges.value = applyStatus(exchanges.value, phase))),
        onDelta: (text) =>
          ifCurrent(request, () => (exchanges.value = appendDelta(exchanges.value, text))),
      },
    )

    if (result.type === 'aborted') return
    if (result.type === 'done') {
      ifCurrent(request, () => settle(completeExchange(exchanges.value, result.data)))
      return
    }
    if (result.type === 'rejected' && result.code === DESTINATION_CHANGED_CODE) {
      // 読み直しの結果に合った文言を 1 回で出すので、待つ間は「生成中」のままにする。
      const { outcome } = await options.reloadStatus()
      ifCurrent(request, () => settle(failExchange(exchanges.value, DESTINATION_FAILURES[outcome])))
      return
    }
    ifCurrent(request, () => {
      const failure = toFailureKind(result)
      settle(failExchange(exchanges.value, failure))
      if (failure === 'chat_disabled') options.markDisabled()
      if (shouldReloadDestination(result)) {
        void options.reloadStatus().then(({ isDestinationChanged }) => {
          if (isDestinationChanged) options.onDestinationChanged()
        })
      }
    })
  }

  // 以下の 2 つは操作の側。通信の終了を待たず、番号を進める → 状態を変える → 通信を閉じる、を続けて行う。
  function cancel(): void {
    if (!isGenerating.value) return
    currentRequest++
    exchanges.value = cancelExchange(exchanges.value)
    connection.abort()
    notifySettled()
  }

  function reset(): void {
    currentRequest++
    exchanges.value = []
    connection.abort()
  }

  return { exchanges, isGenerating, send, cancel, reset }
}
