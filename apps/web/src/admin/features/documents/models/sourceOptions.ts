// X1 のデータソースの選択肢(EP-01 → セレクトの選択肢と、未選択の状態の一覧)。
// 削除中のデータソースは選べない(「(削除中)」を添える。documents 2 章)。`status=null`(保存値が読めない)は削除中と判定せず、選べる(S1 と同じ)。
import type { SourceListItem } from '@/admin/api'
import { rowCell, UNAVAILABLE_PATH, type CellState } from '@/admin/lib/unavailable'

export type SourceOption = {
  sourceId: string
  deleting: boolean
  /** 登録文書数(未選択の状態の一覧に添える。EP-01 の行の `unavailable` で、取得失敗を区別する) */
  documentCount: CellState<number>
}

export function toSourceOption(item: SourceListItem): SourceOption {
  return {
    sourceId: item.source_id,
    deleting: item.status === 'deleting',
    documentCount: rowCell(item, UNAVAILABLE_PATH.sourceRow.documentCount, item.document_count, {
      expected: false,
    }),
  }
}

/**
 * セレクトに並べる選択肢。URL で指定されたデータソースが一覧にないとき(一覧の取得前・失敗時、EP-01 の反映遅れ)も、
 * 選択中の値が表示できるよう先頭に足す(選択肢の内容は識別子だけ。削除中ではない扱い)。
 */
export function withSelectedSource(
  options: readonly SourceOption[],
  selected: string | null,
): SourceOption[] {
  if (selected === null || options.some((option) => option.sourceId === selected)) {
    return [...options]
  }
  return [{ sourceId: selected, deleting: false, documentCount: { kind: 'none' } }, ...options]
}

/** 「(削除中)」を添えた表示名。 */
export function sourceOptionTitle(option: SourceOption): string {
  return option.deleting ? `${option.sourceId}(削除中)` : option.sourceId
}

/** 登録が 1 件だけで、選べるとき、そのデータソース(自動で選ぶ)。 */
export function onlySelectableSource(options: readonly SourceOption[]): SourceOption | null {
  const [only] = options
  return options.length === 1 && only !== undefined && !only.deleting ? only : null
}
