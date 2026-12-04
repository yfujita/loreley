<script setup lang="ts">
// 削除の再実行(AF-16。jobs 2.10・admin-view 6 章): 削除ジョブが失敗したデータソースの削除を、最初から再開する。
// 水準は要確認・標準(同じ操作の再開)。S1・S2・J2 から開く(`open({ sourceId, jobId })`)。
// EP-05 は DLG-2 と同じだが、再実行する削除ジョブの ID を `rerun_of` で送る。Admin API が、データソースが削除中で、
// その削除ジョブが最新かつ失敗であることを確かめ、成り立たなければ 409 `delete_rerun_not_allowed` で拒否する(B 3.5)。
// J2 から開くときだけ `fetchLatestSource` を渡す。実行ボタンを押した時点で現在のデータソース(EP-02)をキャッシュを使わず
// 取り直し、同じ条件を満たすことを確かめてから送る(サーバーの検証に加えた二重の防御。送る前に状態の変化を知らせる)。
// S1・S2 は現在の状態を表示している画面なので、確認を足さない(状態が変わっていればサーバーが 409 で拒否する)。
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'

import type { JobAccepted, SourceDetailResponse } from '@/admin/api'
import ConfirmDialog from '@/admin/components/confirm-dialog/ConfirmDialog.vue'
import OperationFailureAlert from '@/admin/dialogs/OperationFailureAlert.vue'
import { executeLabelFor, isRefusedFailure } from '@/admin/dialogs/operationFailure'
import { useOperationDialog } from '@/admin/dialogs/useOperationDialog'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { useDeleteSourceMutation } from '@/admin/queries/mutations/deleteSource'
import IdText from '@/shared/ui/IdText.vue'

import {
  deleteRerunFailure,
  deleteRerunPrecheckFailure,
  deleteRerunPrecheckFetchFailure,
} from './refusal'

/** 再実行する削除ジョブ。 */
export type DeleteRerunTarget = {
  sourceId: string
  /** 再実行しようとしている、失敗した削除ジョブ(`rerun_of` で送る) */
  jobId: string
}

/** 現在のデータソース(EP-02)をキャッシュを使わず取り直す(`useFetchLatestSource`)。J2 の実行直前の確認に使う。 */
export type FetchLatestSource = (sourceId: string) => Promise<SourceDetailResponse>

const emit = defineEmits<{ reload: [] }>()

const router = useRouter()
const deleteSource = useDeleteSourceMutation()
const target = ref<DeleteRerunTarget>({ sourceId: '', jobId: '' })
let fetchLatestSource: FetchLatestSource | null = null

const dialog = useOperationDialog<DeleteRerunTarget, JobAccepted>({
  operation: 'startSourceDelete',
  execute: (rerun) =>
    deleteSource.mutateAsync({
      path: { source_id: rerun.sourceId },
      query: { rerun_of: rerun.jobId },
    }),
  precheck: async (rerun) => {
    if (fetchLatestSource === null) return null
    try {
      const latest = await fetchLatestSource(rerun.sourceId)
      return deleteRerunPrecheckFailure(latest, rerun)
    } catch (thrown) {
      return deleteRerunPrecheckFetchFailure(thrown)
    }
  },
  successNotice: (accepted, rerun) => ({
    text: `データソース「${rerun.sourceId}」の削除の再実行を受け付けました。完了まで「削除中」と表示されます。`,
    action: {
      label: 'ジョブを表示',
      onClick: () =>
        void router.push({ name: ROUTE_NAMES.jobDetail, params: { jobId: accepted.job_id } }),
    },
  }),
})
const { isOpen, isPending, error, blocked } = dialog

const failure = computed(() => {
  if (blocked.value !== null) return blocked.value
  if (error.value === null) return null
  return deleteRerunFailure(error.value, { sourceId: target.value.sourceId })
})
const isRefused = computed(() => isRefusedFailure(failure.value))

function open(
  nextTarget: DeleteRerunTarget,
  nextFetchLatestSource: FetchLatestSource | null = null,
): void {
  target.value = nextTarget
  fetchLatestSource = nextFetchLatestSource
  dialog.open()
}

function execute(): void {
  // ボタンの無効化に頼らない(実行中・拒否の後は実行しない)。
  if (isPending.value || isRefused.value) return
  void dialog.run(target.value)
}

defineExpose({ open })
</script>

<template>
  <ConfirmDialog
    :model-value="isOpen"
    level="confirm"
    title="データソースの削除を再実行しますか"
    :execute-label="executeLabelFor(failure, '削除を再実行')"
    :cancel-label="isRefused ? '閉じる' : 'キャンセル'"
    :pending="isPending"
    :hide-execute="isRefused"
    testid="dlg-source-delete-rerun"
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
      データソース
      <IdText :value="target.sourceId" /> の削除ジョブが失敗しました。削除を最初から再開します。
    </p>
    <p class="text-on-surface-variant">
      削除は取り消せません。完了すると、データソースは一覧から消えます。
    </p>
  </ConfirmDialog>
</template>
