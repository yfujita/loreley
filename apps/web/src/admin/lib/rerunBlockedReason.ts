// クロールの再実行ができない理由(`rerun_blocked_reason`)の日本語表記。J2 の見出しの操作(`jobActions`)と、
// DLG-4 の実行直前の再確認(`JobRerunDialog`)が同じ文言を使う(画面とダイアログで言うことが食い違わないように)。
import type { RerunBlockedReason } from '@/admin/api'

export const RERUN_SUPERSEDED_REASON =
  '新しいジョブがあるため再実行できません。データソースからクロールを起動してください。'
export const RERUN_STALLED_REASON = 'ロックを解放すると再実行できます。'
const RERUN_SOURCE_DELETING_REASON = 'データソースは削除中のため、再実行できません。'
const RERUN_SOURCE_MISSING_REASON = 'データソースが登録されていないため、再実行できません。'
const RERUN_UNKNOWN_REASON = '再実行できない状態になっています。最新の状態を確認してください。'

/** 再実行できない理由。`superseded`・`stalled`・`source_deleting`・`source_missing` 以外(`null` を含む)は一般的な文。 */
export function rerunBlockedText(reason: RerunBlockedReason | null): string {
  switch (reason) {
    case 'superseded':
      return RERUN_SUPERSEDED_REASON
    case 'stalled':
      return RERUN_STALLED_REASON
    case 'source_deleting':
      return RERUN_SOURCE_DELETING_REASON
    case 'source_missing':
      return RERUN_SOURCE_MISSING_REASON
    default:
      return RERUN_UNKNOWN_REASON
  }
}
