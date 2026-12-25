// 結果の注意の見出し(CV 4.5)と、読み上げる文(CV 6 章)。画面と読み上げで同じ見出しを使う。
import type { DoneData } from '@/chat/api'

import type { Exchange } from './conversation'
import { FAILURE_TEXTS } from './failure'

export const NO_CITATION_TITLE = '根拠になる文書を示せませんでした'
export const INCOMPLETE_TITLE = '見落としがあるかもしれません'
export const NOT_FOUND_TITLE = '回答に使える文書が見つかりませんでした'
export const CANCELLED_TITLE = '中止しました。出典は確認できていません'

function completionAnnouncement({ outcome, incomplete, citations }: DoneData): string {
  const sentences =
    outcome === 'not_found'
      ? [NOT_FOUND_TITLE]
      : ['回答が完了しました', `出典 ${citations.length} 件`]
  if (outcome === 'no_citation') sentences.push(NO_CITATION_TITLE)
  if (incomplete) sentences.push(INCOMPLETE_TITLE)
  return sentences.join('。')
}

/** 生成が終わったやり取りを知らせる文。 */
export function settledAnnouncement(exchange: Exchange): string {
  switch (exchange.state) {
    case 'generating':
      return ''
    case 'completed':
      return completionAnnouncement(exchange.result)
    case 'cancelled':
      return '中止しました'
    case 'failed':
      return `回答に失敗しました。${FAILURE_TEXTS[exchange.failure].title}`
  }
}
