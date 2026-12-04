// J2 のソース削除ジョブから「削除を再実行」を出してよいかの判定(jobs 2.3・sources 1.8)。
// 削除が完了したあと同じ ID で再登録されたデータソースを、古い削除ジョブから削除してしまわないための判定。
// EP-05 は `rerun_of` を受け取ると、Admin API が同じ条件(削除中・最新の削除ジョブが一致・失敗)を検証して 409 で拒否する。
// 画面は、その前に現在のデータソース(EP-02)の状態で、操作を出すか(J2 の出し分け)と、送る前に確かめるか(J2 の実行直前の再確認)を決める。
// J2 の出し分け(composable)と、実行直前の再確認(ダイアログ)が同じ判定を使う。
import type { SourceDetailResponse } from '@/admin/api'

/**
 * データソースが削除中で、その削除ジョブがこのジョブ(`jobId`)かつ失敗しているとき true。
 * S2 の「削除を再実行」の条件(`deleting` かつ削除ジョブが失敗)に、「このジョブである」を足したもの。
 */
export function isFailedDeleteJobOfSource(
  source: Pick<SourceDetailResponse, 'status' | 'delete_job'>,
  jobId: string,
): boolean {
  return (
    source.status === 'deleting' &&
    source.delete_job?.job_id === jobId &&
    source.delete_job.status === 'failed'
  )
}
