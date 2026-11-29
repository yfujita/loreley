// J2 のソース削除ジョブから「削除を再実行」を出してよいかの判定(jobs 2.3・sources 1.8)。
// EP-05 は ID だけで削除を受け付け、サーバーは「このジョブの再実行か」を確かめない。削除が完了したあと同じ ID で再登録された
// データソースを、古い削除ジョブの J2 から削除してしまわないよう、現在のデータソース(EP-02)の状態で画面が確認する。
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
