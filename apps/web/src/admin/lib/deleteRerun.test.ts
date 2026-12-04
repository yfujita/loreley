import { describe, expect, it } from 'vitest'

import { jobBrief } from '../../../tests/support/admin/fixtures/jobs'
import { isFailedDeleteJobOfSource } from './deleteRerun'

const failedDelete = (jobId: string) =>
  jobBrief({ job_id: jobId, job_type: 'source_delete', status: 'failed' })

describe('isFailedDeleteJobOfSource', () => {
  it('削除中で、削除ジョブがこのジョブかつ失敗: true', () => {
    expect(
      isFailedDeleteJobOfSource(
        { status: 'deleting', delete_job: failedDelete('job-del') },
        'job-del',
      ),
    ).toBe(true)
  })

  it('別の削除ジョブが delete_job: false(古い削除ジョブの J2)', () => {
    expect(
      isFailedDeleteJobOfSource(
        { status: 'deleting', delete_job: failedDelete('job-new') },
        'job-del',
      ),
    ).toBe(false)
  })

  it('再登録されて active: false(削除ジョブの記録が残っていても)', () => {
    expect(
      isFailedDeleteJobOfSource(
        { status: 'active', delete_job: failedDelete('job-del') },
        'job-del',
      ),
    ).toBe(false)
  })

  it('status が読めない(null): false', () => {
    expect(
      isFailedDeleteJobOfSource({ status: null, delete_job: failedDelete('job-del') }, 'job-del'),
    ).toBe(false)
  })

  it('このジョブでも、失敗していない(実行中)なら false', () => {
    expect(
      isFailedDeleteJobOfSource(
        {
          status: 'deleting',
          delete_job: jobBrief({ job_id: 'job-del', job_type: 'source_delete', status: 'running' }),
        },
        'job-del',
      ),
    ).toBe(false)
  })

  it('delete_job がない(null): false', () => {
    expect(isFailedDeleteJobOfSource({ status: 'deleting', delete_job: null }, 'job-del')).toBe(
      false,
    )
  })
})
