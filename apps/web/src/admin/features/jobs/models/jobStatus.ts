// ジョブの状態の表示モデル(J1 の状態列・J2 の見出しのタグ。jobs 1.3・2.6)。
// 入力は API の `status`・`stalled`・`failure_reason`。リース切れの判定は API の `stalled` に従い、画面で再計算しない。
import type { JobStatus } from '@/admin/api'

export const LOCK_NOT_RELEASED_NOTE = 'ロック未解放'

export type JobStatusView =
  // ジョブ記録の `status` が読めない(タグを出さず「—」。読み上げは「読み取れません」。E 5.9)
  | { kind: 'unreadable' }
  | {
      kind: 'tag'
      /** `StatusTag kind="job"` の値。リース切れ・ロック解放済みは、保存上の状態ではなく画面が導く表示用の値 */
      tag: string
      /** タグの下の補足(「ロック未解放」)。なければ null */
      note: string | null
    }

export type JobStatusInput = {
  status: JobStatus | null
  stalled: boolean | null
  failureReason: string | null
}

export function jobStatusView({ status, stalled, failureReason }: JobStatusInput): JobStatusView {
  if (status === null) return { kind: 'unreadable' }
  // 保存上は実行中のまま、ロックが残っている(リース切れ)。
  if (status === 'running' && stalled === true) {
    return { kind: 'tag', tag: 'failed_lease_expired', note: LOCK_NOT_RELEASED_NOTE }
  }
  // ロック解放後は保存上も失敗(`lock_released`)。枠線のみのタグで、解放済みを区別する。
  if (status === 'failed' && failureReason === 'lock_released') {
    return { kind: 'tag', tag: 'failed_lock_released', note: null }
  }
  return { kind: 'tag', tag: status, note: null }
}
