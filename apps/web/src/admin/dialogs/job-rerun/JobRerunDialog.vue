<script setup lang="ts">
// DLG-4 ジョブの再実行(AF-5。jobs 2.10・E 7.5)。J2 の見出しの「再実行」から開く(`open({ jobId, sourceId, forceDelete, rewriteMode })`)。
// 失敗したジョブを、同じ指定で新しいジョブとして起動する(専用の EP はなく、EP-06 `startCrawl` を呼ぶ。DLG-1 と mutation を共有)。
// 引き継ぐ指定は読み取り専用で提示し(ダイアログ内で外せない。変えたいときはデータソースの「クロール起動」)、確認チェックのあとで実行する。
// 水準は指定による: どちらも「なし」= 要確認・標準 / あり = 要確認・警告つき(強制削除=赤、再書き込みのみ=琥珀)。
// 受付(202)は閉じて、新しいジョブの J2 へ移動する(#32)。拒否・失敗は開いたまま内側のアラート(`refusal.ts`)。
// 実行ボタンを押した時点で、最新のジョブ(EP-10)をキャッシュを使わず取り直し、再実行できる状態(`rerunnable=true`)で、
// 表示している指定と一致することを確かめてから送る(開いてから別のクロールが起動・成功していても、古い指定で起動しない)。
// 確認と送信の間の競合は、サーバー側でしか防げない(ここでは防がない)。取り直せないときも送らない(再試行できる)。
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'

import type { JobAccepted, JobDetailResponse } from '@/admin/api'
import ConfirmCheck from '@/admin/components/confirm-dialog/ConfirmCheck.vue'
import ConfirmDialog from '@/shared/ui/confirm-dialog/ConfirmDialog.vue'
import ConsequenceBox from '@/shared/ui/confirm-dialog/ConsequenceBox.vue'
import {
  CRAWL_OPTION_TEXTS,
  type CrawlStartOptions,
} from '@/admin/dialogs/crawl-start/crawlOptions'
import OperationFailureAlert from '@/admin/dialogs/OperationFailureAlert.vue'
import { executeLabelFor, isRefusedFailure } from '@/admin/dialogs/operationFailure'
import { useOperationDialog } from '@/admin/dialogs/useOperationDialog'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { useStartCrawlMutation } from '@/admin/queries/mutations/startCrawl'
import IdText from '@/shared/ui/IdText.vue'

import { jobRerunFailure, rerunPrecheckFailure, rerunPrecheckFetchFailure } from './refusal'
import { inheritedOption, rerunAppearance, toStartOptions, type RerunFlags } from './rerunOptions'

export type JobRerunTarget = RerunFlags & {
  /** 失敗したジョブ */
  jobId: string
  sourceId: string
}

const props = defineProps<{
  /** 最新のジョブ(EP-10)をキャッシュを使わず取り直す。結果は J2 の表示にも反映される(`useFetchLatestJob`) */
  fetchLatestJob: (jobId: string) => Promise<JobDetailResponse>
}>()
const emit = defineEmits<{ reload: [] }>()

type StartInput = { sourceId: string; options: CrawlStartOptions }

const router = useRouter()
const startCrawl = useStartCrawlMutation()

const target = ref<JobRerunTarget>({
  jobId: '',
  sourceId: '',
  forceDelete: null,
  rewriteMode: null,
})
const confirmed = ref(false)

const dialog = useOperationDialog<StartInput, JobAccepted>({
  operation: 'startCrawl',
  // 本文は常に全項目を明示する(E 7.5)。null は false で送る(`toStartOptions`)。
  execute: ({ sourceId, options }) =>
    startCrawl.mutateAsync({
      path: { source_id: sourceId },
      body: {
        force_delete: options.forceDelete,
        rewrite_mode: options.rewriteMode,
        resume_if_available: options.resumeIfAvailable,
      },
    }),
  precheck: async () => {
    try {
      return rerunPrecheckFailure(await props.fetchLatestJob(target.value.jobId), target.value)
    } catch (thrown) {
      return rerunPrecheckFetchFailure(thrown)
    }
  },
  // 成功は新しいジョブの J2 へ移動する(結果の確認が次の行動。J1 には戻らない。#32)。
  onSuccess: (accepted) =>
    void router.push({ name: ROUTE_NAMES.jobDetail, params: { jobId: accepted.job_id } }),
})
const { isOpen, isPending, error, blocked } = dialog

const options = computed(() => toStartOptions(target.value))
const appearance = computed(() => rerunAppearance(target.value, confirmed.value))
const failure = computed(() => {
  if (blocked.value !== null) return blocked.value
  if (error.value === null) return null
  return jobRerunFailure(error.value, { sourceId: target.value.sourceId, options: options.value })
})
const isRefused = computed(() => isRefusedFailure(failure.value))
const hasOptions = computed(() => options.value.forceDelete || options.value.rewriteMode)

const INHERITED_TEXT = { on: 'あり', off: 'なし', unrecorded: '記録なし(なしとして実行)' } as const
const inheritedRows = computed(() => [
  {
    key: 'force',
    label: CRAWL_OPTION_TEXTS.forceDelete.title,
    state: inheritedOption(target.value.forceDelete),
    tone: 'on-error-container',
  },
  {
    key: 'rewrite',
    label: CRAWL_OPTION_TEXTS.rewriteMode.title,
    state: inheritedOption(target.value.rewriteMode),
    tone: 'on-warning-container',
  },
])

function open(next: JobRerunTarget): void {
  target.value = next
  confirmed.value = false
  dialog.open()
}

function execute(): void {
  // ボタンの無効化に頼らない(確認前・実行中・拒否の後は実行しない)。
  if (appearance.value.disabledReason !== null || isPending.value || isRefused.value) return
  void dialog.run({ sourceId: target.value.sourceId, options: options.value })
}

defineExpose({ open })
</script>

<template>
  <ConfirmDialog
    :model-value="isOpen"
    :level="appearance.level"
    :severities="appearance.severities"
    title="ジョブを再実行しますか"
    :execute-label="executeLabelFor(failure, appearance.executeLabel)"
    :cancel-label="isRefused ? '閉じる' : 'キャンセル'"
    :disabled-reason="appearance.disabledReason"
    :pending="isPending"
    :hide-execute="isRefused"
    testid="dlg-job-rerun"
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
      データソース <IdText :value="target.sourceId" /> の失敗したジョブ
      <IdText :value="target.jobId" /> を、同じ指定で新しいジョブとして起動します。
    </p>

    <!-- 引き継ぐ指定は読み取り専用(ダイアログ内で外せない。変えたいときはデータソースの「クロール起動」から指定する) -->
    <dl class="job-rerun__inherited">
      <dt class="text-body-strong">引き継ぐ指定</dt>
      <dd v-for="row in inheritedRows" :key="row.key" class="job-rerun__row">
        <span>{{ row.label }}:</span>
        <v-chip
          v-if="row.state === 'on'"
          variant="outlined"
          :color="row.tone"
          class="job-rerun__chip"
          >あり</v-chip
        >
        <span v-else :class="{ 'text-on-surface-variant': row.state === 'unrecorded' }">{{
          INHERITED_TEXT[row.state]
        }}</span>
      </dd>
    </dl>
    <p class="job-rerun__from-start text-caption-sm text-on-surface-variant">
      最初から実行します。中断したクロールの途中の状態は破棄されます。途中から再開するには、データソースの「クロール起動」を使ってください。
    </p>

    <ConsequenceBox
      v-if="options.forceDelete"
      :tone="CRAWL_OPTION_TEXTS.forceDelete.tone"
      :title="`${CRAWL_OPTION_TEXTS.forceDelete.title}(${CRAWL_OPTION_TEXTS.forceDelete.consequenceTitle})`"
      :items="CRAWL_OPTION_TEXTS.forceDelete.consequences"
    />
    <ConsequenceBox
      v-if="options.rewriteMode"
      :tone="CRAWL_OPTION_TEXTS.rewriteMode.tone"
      :title="`${CRAWL_OPTION_TEXTS.rewriteMode.title}(${CRAWL_OPTION_TEXTS.rewriteMode.consequenceTitle})`"
      :items="CRAWL_OPTION_TEXTS.rewriteMode.consequences"
    />
    <ConfirmCheck
      v-if="hasOptions"
      v-model="confirmed"
      label="引き継がれる指定とその影響を確認しました"
      :disabled="isPending || isRefused"
    />
  </ConfirmDialog>
</template>

<style scoped>
.job-rerun__from-start {
  margin: 0;
}
.job-rerun__inherited {
  display: grid;
  gap: 4px;
  margin: 0;
}
.job-rerun__inherited dt,
.job-rerun__inherited dd {
  margin: 0;
}
.job-rerun__row {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 8px;
  align-items: center;
}
.job-rerun__chip {
  height: 20px;
  padding: 0 6px;
  font-size: 0.75rem;
  font-weight: 600;
}
</style>
