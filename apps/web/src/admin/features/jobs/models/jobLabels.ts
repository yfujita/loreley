// ジョブの種別・起動の日本語表記(J1 の列・J2 の概要)。未知の値・null は null(画面が「—」にする)。
import type { JobTrigger, JobType } from '@/admin/api'

const JOB_TYPE_LABELS: Readonly<Record<JobType, string>> = {
  crawl: 'クロール',
  source_delete: 'ソース削除',
}

const TRIGGER_LABELS: Readonly<Record<JobTrigger, string>> = {
  manual: '手動',
  schedule: '定期',
}

export function jobTypeLabel(jobType: string | null): string | null {
  return jobType !== null && Object.hasOwn(JOB_TYPE_LABELS, jobType)
    ? (JOB_TYPE_LABELS[jobType as JobType] ?? null)
    : null
}

export function triggerLabel(trigger: string | null): string | null {
  return trigger !== null && Object.hasOwn(TRIGGER_LABELS, trigger)
    ? (TRIGGER_LABELS[trigger as JobTrigger] ?? null)
    : null
}
