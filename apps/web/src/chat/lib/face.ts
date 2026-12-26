// やり取りの状態と、話者の顔の対応(CV 4.7.3)。
import type { Exchange } from './conversation'

/** 会話で使う顔(`MascotImage` の種類)。 */
export const CHAT_FACES = {
  thinking: 'face-chat-think',
  smile: 'face-smile',
  surprised: 'face-surprised',
} as const

export type ChatFace = (typeof CHAT_FACES)[keyof typeof CHAT_FACES]

export function exchangeFace(exchange: Exchange): ChatFace {
  switch (exchange.state) {
    // 生成中の段階は何度も切り替わるので、顔はまとめて 1 つにする(ちらつきを防ぐ)。
    case 'generating':
      return CHAT_FACES.thinking
    case 'completed':
      return exchange.result.outcome === 'not_found' ? CHAT_FACES.surprised : CHAT_FACES.smile
    // 中止は利用者の操作で、問題ではないので、既定の顔にする。
    case 'cancelled':
      return CHAT_FACES.smile
    case 'failed':
      return CHAT_FACES.surprised
  }
}
