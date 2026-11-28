<script setup lang="ts">
// DLG-5 ロック解放(AF-7。sources 1.5・jobs 2.10)。水準は要確認・警告つき(琥珀)。S2 の孤児ロック版(`orphan`)と
// リース切れのジョブ版(`lease-expired`。S2・J2)を `variant` で切り替える(`open({ sourceId, variant, job })`)。
// 解放しても、ジョブは再起動されない。リース切れのジョブは「失敗(ロック解放済み)」になる。
// 200 `released=true`: 閉じてスナックバー。200 `released=false`(解放するものがなかった): 成功の文言にせず、閉じずに info のアラート(E 6.3)。
import { computed, ref } from 'vue'

import type { ReleaseLockResponse } from '@/admin/api'
import ConfirmCheck from '@/admin/components/confirm-dialog/ConfirmCheck.vue'
import ConfirmDialog from '@/admin/components/confirm-dialog/ConfirmDialog.vue'
import ConsequenceBox from '@/admin/components/confirm-dialog/ConsequenceBox.vue'
import OperationFailureAlert from '@/admin/dialogs/OperationFailureAlert.vue'
import { executeLabelFor } from '@/admin/dialogs/operationFailure'
import { useOperationDialog } from '@/admin/dialogs/useOperationDialog'
import { formatLeaseExpiry } from '@/admin/lib/leaseExpiry'
import { useReleaseLockMutation } from '@/admin/queries/mutations/releaseLock'
import IdText from '@/shared/ui/IdText.vue'

import { lockReleaseFailure, nothingToReleaseNotice } from './refusal'

export type LockReleaseTarget = {
  sourceId: string
  /** `orphan`=動いているジョブのないロック(S2)、`lease-expired`=リース切れのジョブが保持(S2・J2) */
  variant: 'orphan' | 'lease-expired'
  /** リース切れのジョブ(`variant=lease-expired` のとき。ジョブ ID と、`formatLeaseExpiry` に渡すリース期限) */
  job?: { jobId: string; leaseExpiresAt: string | null }
}

const emit = defineEmits<{ reload: [] }>()

const releaseLock = useReleaseLockMutation()
const target = ref<LockReleaseTarget>({ sourceId: '', variant: 'orphan' })
const confirmed = ref(false)

const dialog = useOperationDialog<string, ReleaseLockResponse>({
  operation: 'releaseLock',
  execute: (id) => releaseLock.mutateAsync({ path: { source_id: id } }),
  holdOpen: (response) => !response.released,
  successNotice: () => ({ text: 'ロックを解放しました' }),
})
const { isOpen, isPending, error, heldResult } = dialog

const failure = computed(() => {
  if (error.value !== null)
    return lockReleaseFailure(error.value, { sourceId: target.value.sourceId })
  return heldResult.value === null ? null : nothingToReleaseNotice(target.value.sourceId)
})
// 拒否・解放するものがなかったときは、実行ボタンを「閉じる」に置き換える(状況が変わってから開き直す)。
const isRefused = computed(() => failure.value !== null && !failure.value.canRetry)

// リース期限が日時として読めない(番兵・null)ときは、日時を書かず「リース期限を過ぎて」とだけ書く(`formatLeaseExpiry`)。
const staleSentence = computed(() => {
  const expiry =
    target.value.job === undefined
      ? null
      : formatLeaseExpiry(target.value.job.leaseExpiresAt, { expired: true })
  return expiry?.kind === 'datetime'
    ? `は、リース期限(${expiry.text})を過ぎて止まっています。`
    : 'は、リース期限を過ぎて止まっています。'
})
const consequences = computed(() =>
  target.value.variant === 'orphan'
    ? [
        'ロックだけが消えます。対応するジョブはないため、ジョブの状態は変わりません。',
        'ジョブは起動されません。解放後にクロールを起動してください。',
      ]
    : [
        'ジョブは「失敗(ロック解放済み)」になります。',
        'ジョブは再起動されません。解放後にクロールを起動し直してください。',
      ],
)

function open(next: LockReleaseTarget): void {
  target.value = next
  confirmed.value = false
  dialog.open()
}

function execute(): void {
  // ボタンの無効化に頼らない(確認前・実行中・拒否の後は実行しない)。
  if (!confirmed.value || isPending.value || isRefused.value) return
  void dialog.run(target.value.sourceId)
}

function onUpdate(open: boolean): void {
  if (!open) dialog.close()
}

defineExpose({ open })
</script>

<template>
  <ConfirmDialog
    :model-value="isOpen"
    level="confirm-warning"
    :severities="['warning']"
    title="ロックを解放しますか"
    :execute-label="executeLabelFor(failure, 'ロックを解放')"
    :cancel-label="isRefused ? '閉じる' : 'キャンセル'"
    :disabled-reason="confirmed ? null : '確認にチェックすると解放できます。'"
    :pending="isPending"
    :hide-execute="isRefused"
    testid="dlg-lock-release"
    @update:model-value="onUpdate"
    @execute="execute"
  >
    <OperationFailureAlert
      v-if="failure !== null"
      :failure="failure"
      @navigate="dialog.close()"
      @reload="emit('reload')"
    />
    <p v-if="target.variant === 'orphan'">
      データソース
      <IdText :value="target.sourceId" /> に、動いているジョブのないロックが残っています。
    </p>
    <p v-else>
      データソース <IdText :value="target.sourceId" /> のジョブ
      <IdText v-if="target.job" :value="target.job.jobId" />
      {{ staleSentence }}
    </p>
    <ConsequenceBox tone="warning" title="解放すると次のようになります" :items="consequences" />
    <ConfirmCheck
      v-model="confirmed"
      label="ジョブが動いていないことを確認しました"
      :disabled="isPending || isRefused"
    />
  </ConfirmDialog>
</template>
