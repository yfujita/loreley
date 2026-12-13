// ページングの定数と判定(SF 3.3・4.1・SFE 5.6)。

export const PAGE_SIZE = 10
/** 取得できるのは先頭の 10,000 件まで(SAPI-K-21。`offset + limit` が超えると API は 400)。 */
export const MAX_RESULT_WINDOW = 10_000
export const MAX_PAGE = MAX_RESULT_WINDOW / PAGE_SIZE

export function pageOffset(page: number): number {
  return (page - 1) * PAGE_SIZE
}

/**
 * 最後のページの番号(0 件は 0)。「次のページがある」(`offset + limit < min(total, 10,000)`。S 3.4)は
 * `page < lastPageOf(total)` と同じになる。ページ内の行の数では判定しない(SAPI-P-45)。
 */
export function lastPageOf(total: number): number {
  return Math.ceil(Math.min(total, MAX_RESULT_WINDOW) / PAGE_SIZE)
}

/**
 * ページに出ている結果が何件目から何件目か。ページ内の行の数ではなく、件数とページの位置から数える(SAPI-P-45)。
 */
export function resultRange({
  offset,
  limit,
  total,
}: {
  offset: number
  limit: number
  total: number
}): { first: number; last: number } {
  return { first: offset + 1, last: Math.min(offset + limit, total) }
}

export type PageCorrection = {
  page: number
  /** 「指定のページはないため…」の案内を出すか(UI 5.8) */
  isNoticeNeeded: boolean
}

/**
 * 範囲外のページの置き換え先。置き換えないときは null。
 * `total` は、今の条件の最新の取得が成功して完了したものだけを渡す(SFE 5.6)。
 */
export function correctOutOfRangePage(page: number, total: number): PageCorrection | null {
  if (total === 0) return page === 1 ? null : { page: 1, isNoticeNeeded: false }
  if (pageOffset(page) < total) return null
  return { page: lastPageOf(total), isNoticeNeeded: true }
}
