<script setup lang="ts">
// DLG-1 クロール起動(AF-3・AF-6。admin-view 7.6・7.7)。S1 の行と S2 の見出しから開く(`open(sourceId)`)。
// 水準は起動オプションで変わる(なし=要確認・標準 / 強制削除・再書き込み=要確認・警告つき。色は最も重い指定に合わせる)。
// 受付(202): 閉じて、スナックバー+「ジョブを表示」(J2)。拒否・失敗は開いたまま内側のアラート(`refusal.ts`)。
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'

import type { JobAccepted } from '@/admin/api'
import ConfirmDialog from '@/admin/components/confirm-dialog/ConfirmDialog.vue'
import OperationFailureAlert from '@/admin/dialogs/OperationFailureAlert.vue'
import { executeLabelFor, isRefusedFailure } from '@/admin/dialogs/operationFailure'
import { useOperationDialog } from '@/admin/dialogs/useOperationDialog'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { useStartCrawlMutation } from '@/admin/queries/mutations/startCrawl'
import IdText from '@/shared/ui/IdText.vue'

import CrawlOption from './CrawlOption.vue'
import { CRAWL_OPTION_TEXTS, crawlStartAppearance, type CrawlStartOptions } from './crawlOptions'
import { crawlStartFailure } from './refusal'

const emit = defineEmits<{ reload: [] }>()

type StartInput = { sourceId: string; options: CrawlStartOptions }

const router = useRouter()
const startCrawl = useStartCrawlMutation()

const sourceId = ref('')
const options = ref<CrawlStartOptions>({ forceDelete: false, rewriteMode: false })
const confirmations = ref({ forceDelete: false, rewriteMode: false })
// 拒否の注記(「指定した…は反映されていません」)には、送ったときの指定を使う(拒否の後に変えても注記は変わらない)。
const submitted = ref<CrawlStartOptions>({ forceDelete: false, rewriteMode: false })

const dialog = useOperationDialog<StartInput, JobAccepted>({
  operation: 'startCrawl',
  // 本文は常に両方を明示する(E 7.5)。
  execute: ({ sourceId: id, options: chosen }) =>
    startCrawl.mutateAsync({
      path: { source_id: id },
      body: { force_delete: chosen.forceDelete, rewrite_mode: chosen.rewriteMode },
    }),
  successNotice: (accepted) => ({
    text: `クロールを受け付けました(ジョブ ID: ${accepted.job_id})`,
    action: {
      label: 'ジョブを表示',
      onClick: () =>
        void router.push({ name: ROUTE_NAMES.jobDetail, params: { jobId: accepted.job_id } }),
    },
  }),
})
const { isOpen, isPending, error } = dialog

const appearance = computed(() => crawlStartAppearance(options.value, confirmations.value))
const failure = computed(() =>
  error.value === null
    ? null
    : crawlStartFailure(error.value, { sourceId: sourceId.value, options: submitted.value }),
)
// 拒否(再試行できない)の後は、実行ボタンを「閉じる」に置き換え、指定を変えられないようにする(再試行は開き直してから)。
const isRefused = computed(() => isRefusedFailure(failure.value))

function open(targetSourceId: string): void {
  sourceId.value = targetSourceId
  options.value = { forceDelete: false, rewriteMode: false }
  confirmations.value = { forceDelete: false, rewriteMode: false }
  dialog.open()
}

function execute(): void {
  // ボタンの無効化に頼らない(確認前・実行中・拒否の後は実行しない)。
  if (appearance.value.disabledReason !== null || isPending.value || isRefused.value) return
  submitted.value = { ...options.value }
  void dialog.run({ sourceId: sourceId.value, options: submitted.value })
}

defineExpose({ open })
</script>

<template>
  <ConfirmDialog
    :model-value="isOpen"
    :level="appearance.level"
    :severities="appearance.severities"
    title="クロールを起動"
    :execute-label="executeLabelFor(failure, appearance.executeLabel)"
    :cancel-label="isRefused ? '閉じる' : 'キャンセル'"
    :disabled-reason="appearance.disabledReason"
    :pending="isPending"
    :hide-execute="isRefused"
    testid="dlg-crawl-start"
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
      <IdText :value="sourceId" />
      のクロールを起動します。起動後はジョブとして実行され、状態は「ジョブ」で確認できます。
    </p>
    <fieldset class="crawl-start__options">
      <legend class="text-body-strong">起動オプション(手動起動のみ)</legend>
      <CrawlOption
        v-model:enabled="options.forceDelete"
        v-model:confirmed="confirmations.forceDelete"
        :title="CRAWL_OPTION_TEXTS.forceDelete.title"
        :description="CRAWL_OPTION_TEXTS.forceDelete.description"
        :tone="CRAWL_OPTION_TEXTS.forceDelete.tone"
        :consequence-title="CRAWL_OPTION_TEXTS.forceDelete.consequenceTitle"
        :consequences="CRAWL_OPTION_TEXTS.forceDelete.consequences"
        :confirm-label="CRAWL_OPTION_TEXTS.forceDelete.confirmLabel"
        :disabled="isPending || isRefused"
      />
      <CrawlOption
        v-model:enabled="options.rewriteMode"
        v-model:confirmed="confirmations.rewriteMode"
        :title="CRAWL_OPTION_TEXTS.rewriteMode.title"
        :description="CRAWL_OPTION_TEXTS.rewriteMode.description"
        :tone="CRAWL_OPTION_TEXTS.rewriteMode.tone"
        :consequence-title="CRAWL_OPTION_TEXTS.rewriteMode.consequenceTitle"
        :consequences="CRAWL_OPTION_TEXTS.rewriteMode.consequences"
        :confirm-label="CRAWL_OPTION_TEXTS.rewriteMode.confirmLabel"
        :disabled="isPending || isRefused"
      />
    </fieldset>
  </ConfirmDialog>
</template>

<style scoped>
.crawl-start__options {
  display: grid;
  gap: 8px;
  min-width: 0;
  margin: 0;
  padding: 0;
  border: 0;
}
.crawl-start__options legend {
  padding: 0;
  margin-bottom: 4px;
}
</style>
