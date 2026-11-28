<script setup lang="ts">
// 削除の再実行(AF-16。jobs 2.10・admin-view 6 章): 削除ジョブが失敗したデータソースの削除を、最初から再開する。
// 水準は要確認・標準(同じ操作の再開)。S1・S2・J2 から開く(`open(sourceId)`)。EP-05 は DLG-2 と同じ。
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'

import type { JobAccepted } from '@/admin/api'
import ConfirmDialog from '@/admin/components/confirm-dialog/ConfirmDialog.vue'
import OperationFailureAlert from '@/admin/dialogs/OperationFailureAlert.vue'
import { executeLabelFor } from '@/admin/dialogs/operationFailure'
import { useOperationDialog } from '@/admin/dialogs/useOperationDialog'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { useDeleteSourceMutation } from '@/admin/queries/mutations/deleteSource'
import IdText from '@/shared/ui/IdText.vue'

import { sourceDeleteFailure } from './refusal'

const emit = defineEmits<{ reload: [] }>()

const router = useRouter()
const deleteSource = useDeleteSourceMutation()
const sourceId = ref('')

const dialog = useOperationDialog<string, JobAccepted>({
  operation: 'startSourceDelete',
  execute: (id) => deleteSource.mutateAsync({ path: { source_id: id } }),
  successNotice: (accepted, id) => ({
    text: `データソース「${id}」の削除の再実行を受け付けました。完了まで「削除中」と表示されます。`,
    action: {
      label: 'ジョブを表示',
      onClick: () =>
        void router.push({ name: ROUTE_NAMES.jobDetail, params: { jobId: accepted.job_id } }),
    },
  }),
})
const { isOpen, isPending, error } = dialog

const failure = computed(() =>
  error.value === null ? null : sourceDeleteFailure(error.value, { sourceId: sourceId.value }),
)
const isRefused = computed(() => failure.value !== null && !failure.value.canRetry)

function open(targetSourceId: string): void {
  sourceId.value = targetSourceId
  dialog.open()
}

function execute(): void {
  // ボタンの無効化に頼らない(実行中・拒否の後は実行しない)。
  if (isPending.value || isRefused.value) return
  void dialog.run(sourceId.value)
}

function onUpdate(open: boolean): void {
  if (!open) dialog.close()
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
    @update:model-value="onUpdate"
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
