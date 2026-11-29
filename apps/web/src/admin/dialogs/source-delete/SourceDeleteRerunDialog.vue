<script setup lang="ts">
// 削除の再実行(AF-16。jobs 2.10・admin-view 6 章): 削除ジョブが失敗したデータソースの削除を、最初から再開する。
// 水準は要確認・標準(同じ操作の再開)。S1・S2・J2 から開く(`open(sourceId)`)。EP-05 は DLG-2 と同じ。
// J2 から開くときだけ `verify` を渡す。実行ボタンを押した時点で現在のデータソース(EP-02)をキャッシュを使わず取り直し、
// 削除中でその削除ジョブがこのジョブ・失敗であることを確かめてから送る(削除が終わって再登録されたデータソースを、
// 古いジョブの J2 から削除しない)。S1・S2 は現在の状態を表示している画面なので、確認を足さない。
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
  deleteRerunPrecheckFailure,
  deleteRerunPrecheckFetchFailure,
  sourceDeleteFailure,
} from './refusal'

/** J2 から開くときの、実行直前の確認に必要なもの。 */
export type DeleteRerunVerify = {
  /** 再実行しようとしている、失敗した削除ジョブ */
  jobId: string
  /** 現在のデータソース(EP-02)をキャッシュを使わず取り直す(`useFetchLatestSource`) */
  fetchLatestSource: (sourceId: string) => Promise<SourceDetailResponse>
}

const emit = defineEmits<{ reload: [] }>()

const router = useRouter()
const deleteSource = useDeleteSourceMutation()
const sourceId = ref('')
let verify: DeleteRerunVerify | null = null

const dialog = useOperationDialog<string, JobAccepted>({
  operation: 'startSourceDelete',
  execute: (id) => deleteSource.mutateAsync({ path: { source_id: id } }),
  precheck: async (id) => {
    const current = verify
    if (current === null) return null
    try {
      const latest = await current.fetchLatestSource(id)
      return deleteRerunPrecheckFailure(latest, { sourceId: id, jobId: current.jobId })
    } catch (thrown) {
      return deleteRerunPrecheckFetchFailure(thrown)
    }
  },
  successNotice: (accepted, id) => ({
    text: `データソース「${id}」の削除の再実行を受け付けました。完了まで「削除中」と表示されます。`,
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
  return sourceDeleteFailure(error.value, { sourceId: sourceId.value })
})
const isRefused = computed(() => isRefusedFailure(failure.value))

function open(targetSourceId: string, nextVerify: DeleteRerunVerify | null = null): void {
  sourceId.value = targetSourceId
  verify = nextVerify
  dialog.open()
}

function execute(): void {
  // ボタンの無効化に頼らない(実行中・拒否の後は実行しない)。
  if (isPending.value || isRefused.value) return
  void dialog.run(sourceId.value)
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
      <IdText :value="sourceId" /> の削除ジョブが失敗しました。削除を最初から再開します。
    </p>
    <p class="text-on-surface-variant">
      削除は取り消せません。完了すると、データソースは一覧から消えます。
    </p>
  </ConfirmDialog>
</template>
