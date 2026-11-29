<script setup lang="ts">
// DLG-3 ジョブの取消(AF-4。jobs 2.10)。水準は要確認・標準。J1 の行・J2 の見出しから開く(`open({ jobId, sourceId, status })`)。
// 実行待ちはすぐに取消される。実行中は「取消要求の受付」までで、取消が完了するのは次の確認点(結果はジョブの状態で確認する)。
// 202(要求を受け付けた)・200(取り消した)は閉じてスナックバー。409 `job_already_finished`(すでに終端)は成功として扱う(AF-P-2)。
// 拒否・失敗は開いたまま内側のアラート(`refusal.ts`)。結果不明は再試行を出さず、状態を確認する導線を出す。
import { computed, ref } from 'vue'

import type { CancelJobResponse } from '@/admin/api'
import ConfirmDialog from '@/admin/components/confirm-dialog/ConfirmDialog.vue'
import OperationFailureAlert from '@/admin/dialogs/OperationFailureAlert.vue'
import { executeLabelFor, isRefusedFailure } from '@/admin/dialogs/operationFailure'
import { useOperationDialog } from '@/admin/dialogs/useOperationDialog'
import { useCancelJobMutation } from '@/admin/queries/mutations/cancelJob'
import IdText from '@/shared/ui/IdText.vue'
import { useSnackbar } from '@/shared/ui/useSnackbar'

import { alreadyFinishedNotice, jobCancelFailure } from './refusal'

export type JobCancelTarget = {
  jobId: string
  sourceId: string
  /** ジョブの状態。実行待ち(`queued`)と実行中(`running`)で、取消の説明が違う */
  status: string | null
}

const emit = defineEmits<{ reload: [] }>()

const cancelJob = useCancelJobMutation()
const { show } = useSnackbar()
const target = ref<JobCancelTarget>({ jobId: '', sourceId: '', status: null })

const dialog = useOperationDialog<string, CancelJobResponse>({
  operation: 'cancelJob',
  execute: (jobId) => cancelJob.mutateAsync({ path: { job_id: jobId } }),
  // 200(取り消した)と 202(要求を受け付けた。完了は次の確認点)を文言で分ける。
  successNotice: (response) => ({
    text:
      response.status === 'cancelled'
        ? '取消しました'
        : '取消を要求しました。完了はこの画面の状態で確認してください',
  }),
  onAlreadyDone: (description) => show(alreadyFinishedNotice(description.finishedJobStatus)),
})
const { isOpen, isPending, error } = dialog

const failure = computed(() =>
  error.value === null ? null : jobCancelFailure(error.value, { sourceId: target.value.sourceId }),
)
const isRefused = computed(() => isRefusedFailure(failure.value))
const isQueued = computed(() => target.value.status === 'queued')

function open(next: JobCancelTarget): void {
  target.value = next
  dialog.open()
}

function execute(): void {
  // ボタンの無効化に頼らない(実行中・拒否の後は実行しない)。
  if (isPending.value || isRefused.value) return
  void dialog.run(target.value.jobId)
}

defineExpose({ open })
</script>

<template>
  <ConfirmDialog
    :model-value="isOpen"
    level="confirm"
    title="ジョブを取消しますか"
    :execute-label="executeLabelFor(failure, '取消を要求')"
    :cancel-label="isRefused ? '閉じる' : 'キャンセル'"
    :pending="isPending"
    :hide-execute="isRefused"
    testid="dlg-job-cancel"
    @update:model-value="dialog.onUpdateOpen"
    @execute="execute"
  >
    <OperationFailureAlert
      v-if="failure !== null"
      :failure="failure"
      @navigate="dialog.close()"
      @reload="emit('reload')"
    />
    <p>
      {{ isQueued ? '実行待ち' : '実行中' }}のジョブ <IdText :value="target.jobId" />(データソース
      <IdText :value="target.sourceId" />)の取消を要求します。
    </p>
    <p class="text-on-surface-variant">
      <template v-if="isQueued">実行待ちのジョブは、すぐに取消されます。</template>
      <template v-else>
        実行中のジョブは、取消要求が受け付けられた後、次の確認点で止まります。完了は、ジョブの状態で確認してください。
      </template>
    </p>
  </ConfirmDialog>
</template>
