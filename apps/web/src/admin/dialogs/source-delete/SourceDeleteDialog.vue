<script setup lang="ts">
// DLG-2 データソース削除(AF-16。admin-view 7.8)。水準は要入力確認: 識別子が完全一致するまで実行できない。
// S1 の行メニュー・S2 から開く(`open({ sourceId, documentCount })`)。受付(202)は閉じてスナックバー。
// 削除の完了(設定が消える)は S1・S2 の再取得で分かる。受付直後の S1 は「削除中」にならないことがある(E 5.8)。
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'

import type { JobAccepted } from '@/admin/api'
import ConfirmDialog from '@/admin/components/confirm-dialog/ConfirmDialog.vue'
import ConsequenceBox from '@/admin/components/confirm-dialog/ConsequenceBox.vue'
import TypeToConfirm from '@/admin/components/confirm-dialog/TypeToConfirm.vue'
import OperationFailureAlert from '@/admin/dialogs/OperationFailureAlert.vue'
import { executeLabelFor } from '@/admin/dialogs/operationFailure'
import { useOperationDialog } from '@/admin/dialogs/useOperationDialog'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { useDeleteSourceMutation } from '@/admin/queries/mutations/deleteSource'
import { formatCount } from '@/shared/lib/number'

import { sourceDeleteFailure } from './refusal'

const emit = defineEmits<{ reload: [] }>()

const router = useRouter()
const deleteSource = useDeleteSourceMutation()

const sourceId = ref('')
/** 検索から消える文書数(一覧・詳細の登録文書数)。取得できないときは null(件数を書かない) */
const documentCount = ref<number | null>(null)
const typed = ref('')
const matched = ref(false)

const dialog = useOperationDialog<string, JobAccepted>({
  operation: 'startSourceDelete',
  execute: (id) => deleteSource.mutateAsync({ path: { source_id: id } }),
  successNotice: (accepted, id) => ({
    text: `データソース「${id}」の削除を受け付けました。完了まで「削除中」と表示されます。`,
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
const consequences = computed(() => [
  documentCount.value === null
    ? '索引済みの文書が検索から消えます。'
    : `索引済みの文書(${formatCount(documentCount.value)} 件)が検索から消えます。`,
  'スキップ・原本サイズ超過の記録、削除の記録、設定が消えます。',
  '削除は進行中に取り消せません。途中で失敗した場合は、同じ操作をやり直します。',
])

function open(target: { sourceId: string; documentCount: number | null }): void {
  sourceId.value = target.sourceId
  documentCount.value = target.documentCount
  typed.value = ''
  matched.value = false
  dialog.open()
}

function execute(): void {
  // 一致するまで実行しない(Enter での送信も同じ。ボタンの無効化に頼らない)。
  if (!matched.value || isPending.value || isRefused.value) return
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
    level="confirm-typed"
    :title="`データソース「${sourceId}」を削除`"
    :execute-label="executeLabelFor(failure, 'データソースを削除')"
    :cancel-label="isRefused ? '閉じる' : 'キャンセル'"
    :disabled-reason="matched ? null : '識別子を入力すると削除できます。'"
    :pending="isPending"
    :hide-execute="isRefused"
    testid="dlg-source-delete"
    @update:model-value="onUpdate"
    @execute="execute"
  >
    <OperationFailureAlert
      v-if="failure !== null"
      :failure="failure"
      @navigate="dialog.close()"
      @reload="emit('reload')"
    />
    <ConsequenceBox tone="error" title="取り消せません" :items="consequences" />
    <!-- 単一の入力欄の form。Enter での送信(一致したときだけ実行)を、キーボード操作に使えるようにする -->
    <form @submit.prevent="execute">
      <TypeToConfirm
        v-model="typed"
        :expected="sourceId"
        :disabled="isPending || isRefused"
        @update:matched="matched = $event"
      />
    </form>
  </ConfirmDialog>
</template>
