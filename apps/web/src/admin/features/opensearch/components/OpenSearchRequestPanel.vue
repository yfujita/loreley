<script setup lang="ts">
// O1 リクエスト送信タブ(opensearch 2 章): 「リクエスト」(入力)と「結果」(出力)の 2 カード。
// 状態と操作は `useOpenSearchRequest`(ページ単位)が持つ。ここは props・emits で受けて並べるだけ。
// タブを切り替えるとこのコンポーネントは描画から外れるが、入力・結果はページの composable にあるので消えない。
// 応答の本文は `<pre>` へのテキスト補間だけで描く(`v-html` は使わない。応答は OpenSearch の任意の文字列で、HTML を含みうる)。
import { computed, nextTick, useId, useTemplateRef, watch } from 'vue'

import DetailCard from '@/admin/components/detail-card/DetailCard.vue'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { formatDate } from '@/shared/lib/datetime'
import { mdiSendOutline } from '@/shared/theme/icons'
import ErrorSummary, { type ErrorSummaryItem } from '@/shared/ui/ErrorSummary.vue'
import FormField from '@/shared/ui/FormField.vue'
import PageAlert from '@/shared/ui/PageAlert.vue'
import StateBlock from '@/shared/ui/StateBlock.vue'
import TopProgress from '@/shared/ui/TopProgress.vue'

import ResponseStatusTag from '@/admin/features/opensearch/components/ResponseStatusTag.vue'
import type {
  RequestFailure,
  ResponseSnapshot,
  ResultView,
} from '@/admin/features/opensearch/composables/useOpenSearchRequest'
import {
  REQUEST_METHODS,
  type RequestErrorSummaryItem,
  type RequestFormErrors,
  type RequestMethod,
} from '@/admin/features/opensearch/models/requestForm'
import { NO_CONTENT_MESSAGES } from '@/admin/features/opensearch/models/responseBody'
import { isErrorStatus } from '@/admin/features/opensearch/models/responseStatus'

const props = defineProps<{
  errors: RequestFormErrors
  summaryItems: readonly RequestErrorSummaryItem[]
  /** エラー要約を新しく出すたびに増える。変わったら、フォーカスを要約に移す */
  summaryVersion: number
  isSending: boolean
  resultView: ResultView
  /** 結果の通知文(常駐の `role="status"`) */
  announcement: string
}>()

const emit = defineEmits<{ submit: [] }>()

const method = defineModel<RequestMethod>('method', { required: true })
const path = defineModel<string>('path', { required: true })
const body = defineModel<string>('body', { required: true })

const TEXTS = {
  intro:
    'メソッドは GET と HEAD だけを選べます。リクエストは、Loreley が接続している OpenSearch に送られます。',
  pathHelp:
    '「/」から始めます(「//」で始まるパスと改行は使えません)。クエリ文字列も指定できます。例: /_cat/indices?v',
  bodyHelpGet:
    '入力した文字列をそのまま送ります。GET のときだけ指定できます。リクエスト全体(JSON に包んだ大きさ)が 1 MiB までです。',
  bodyHelpHead:
    'HEAD ではリクエスト本文を送れないため、入力できません。メソッドを GET にすると入力できます。',
  sendingHint: 'OpenSearch に送信しています。完了するまで、もう一度実行することはできません。',
  pathPlaceholder: '/_cluster/health',
  bodyPlaceholder: '{\n  "query": { "match_all": {} }\n}',
  emptyTitle: 'まだリクエストを送信していません',
  emptyMessage:
    'メソッドとパスを入力して「実行」を押すと、OpenSearch の応答(ステータスと本文)がここに表示されます。',
  errorTitle: 'リクエストを送信できません',
  errorMessage:
    'OpenSearch に接続できなかったか、応答が返りませんでした。入力内容は残っています。しばらくしてから、もう一度「実行」を押してください。解消しない場合は、ダッシュボードで opensearch と api の状態を確認してください。',
  osResponseNote: 'OpenSearch が返した応答です。内容は下の本文で確認できます。',
  truncated: '先頭 1 MiB だけを表示しています。切り詰めたため、整形せずそのまま表示しています。',
} as const

const idBase = useId()
const fieldIds = {
  method: `${idBase}-method`,
  path: `${idBase}-path`,
  body: `${idBase}-body`,
} as const
const sendingHintId = `${idBase}-sending-hint`

const isHead = computed(() => method.value === 'HEAD')
const bodyHelp = computed(() => (isHead.value ? TEXTS.bodyHelpHead : TEXTS.bodyHelpGet))

// 項目に紐づかないエラー(リクエスト全体が 1 MiB 超など)は、リンク先を先頭の入力欄(パス)にする
const errorSummaryEntries = computed<ErrorSummaryItem[]>(() =>
  props.summaryItems.map((item) => ({
    fieldId: fieldIds[item.field ?? 'path'],
    message: item.message,
  })),
)

const summary = useTemplateRef<InstanceType<typeof ErrorSummary>>('summary')
watch(
  () => props.summaryVersion,
  () => void nextTick(() => summary.value?.focus()),
)

function onSubmit(): void {
  // 実行中は何もしない(`aria-disabled` は押せてしまう。パスの Enter も同じ)
  if (props.isSending) return
  emit('submit')
}

const shownSnapshot = computed<ResponseSnapshot | null>(() => {
  const view = props.resultView
  if (view.kind === 'result') return view.snapshot
  return view.kind === 'pending' ? view.previous : null
})

function describeAttempt(failure: RequestFailure): string {
  const attempted = `試行時刻 ${formatDate(failure.attemptedAt, { withSeconds: true })}`
  const { diagnostic } = failure
  if (diagnostic === null) return attempted
  return `${attempted} · code: ${diagnostic.code ?? '—'} / HTTP ${diagnostic.status ?? '—'}`
}
</script>

<template>
  <!-- 通知用の要素は最初から DOM に置く(後から挿入すると読み上げられない)。実行中も完了も、この 1 つの要素の文を書き換える -->
  <p
    class="sr-only"
    role="status"
    aria-live="polite"
    aria-atomic="true"
    data-testid="o1-request-live"
  >
    {{ announcement }}
  </p>

  <DetailCard title="リクエスト">
    <p class="text-caption-sm text-on-surface-variant o1-request__intro">{{ TEXTS.intro }}</p>
    <form
      class="o1-request__form"
      aria-label="リクエストの送信"
      novalidate
      @submit.prevent="onSubmit"
    >
      <ErrorSummary ref="summary" :items="errorSummaryEntries" data-testid="o1-request-errors" />

      <div class="o1-request__row">
        <FormField label="メソッド" :input-id="fieldIds.method" :error="errors.method ?? null">
          <template #default="{ inputId, describedBy, invalid }">
            <v-select
              :id="inputId"
              v-model="method"
              :items="REQUEST_METHODS"
              hide-details
              :error="invalid"
              :aria-describedby="describedBy"
            />
          </template>
        </FormField>
        <FormField
          label="パス"
          required
          :input-id="fieldIds.path"
          :help="TEXTS.pathHelp"
          :error="errors.path ?? null"
        >
          <template #default="{ inputId, describedBy, invalid }">
            <v-text-field
              :id="inputId"
              v-model="path"
              class="o1-request__mono"
              autocomplete="off"
              autocapitalize="off"
              spellcheck="false"
              :placeholder="TEXTS.pathPlaceholder"
              hide-details
              :error="invalid"
              :aria-invalid="invalid ? 'true' : undefined"
              :aria-describedby="describedBy"
            />
          </template>
        </FormField>
      </div>

      <FormField
        label="リクエスト本文"
        :input-id="fieldIds.body"
        :help="bodyHelp"
        :error="errors.body ?? null"
      >
        <template #default="{ inputId, describedBy, invalid }">
          <!-- HEAD では無効にするが、入力済みの値は消さない(GET に戻すとそのまま使える。送るときだけ除く) -->
          <v-textarea
            :id="inputId"
            v-model="body"
            class="o1-request__mono o1-request__body"
            rows="8"
            autocomplete="off"
            autocapitalize="off"
            spellcheck="false"
            :placeholder="TEXTS.bodyPlaceholder"
            hide-details
            :disabled="isHead"
            :error="invalid"
            :aria-invalid="invalid ? 'true' : undefined"
            :aria-describedby="describedBy"
          />
        </template>
      </FormField>

      <div class="o1-request__foot">
        <p
          v-if="isSending"
          :id="sendingHintId"
          class="text-caption-sm text-on-surface-variant o1-request__sending-hint"
        >
          {{ TEXTS.sendingHint }}
        </p>
        <!-- `disabled` にしない: 押した直後にフォーカスを失わないため(押しても何も起きない。ハンドラでもガードする) -->
        <v-btn
          type="submit"
          :aria-disabled="isSending ? 'true' : undefined"
          :aria-describedby="isSending ? sendingHintId : undefined"
        >
          {{ isSending ? '実行中…' : '実行' }}
        </v-btn>
      </div>
    </form>
  </DetailCard>

  <DetailCard
    title="結果"
    class="o1-request__result"
    :aria-busy="isSending ? 'true' : undefined"
    testid="o1-request-result"
  >
    <TopProgress :active="isSending" />

    <!-- 初回の実行中(前回の結果なし): 本文の位置にスケルトン -->
    <div
      v-if="resultView.kind === 'pending' && shownSnapshot === null"
      class="o1-request__skeleton"
    >
      <span class="skeleton-line" style="width: 30%" />
      <span class="skeleton-line" style="width: 60%" />
      <span class="skeleton-line" style="width: 45%" />
    </div>

    <StateBlock
      v-else-if="resultView.kind === 'empty'"
      kind="empty"
      :icon="mdiSendOutline"
      :title="TEXTS.emptyTitle"
      :message="TEXTS.emptyMessage"
      :heading-level="3"
      data-testid="o1-request-state-empty"
    />

    <StateBlock
      v-else-if="resultView.kind === 'error'"
      kind="error"
      :title="resultView.failure.failureText?.title ?? TEXTS.errorTitle"
      :message="resultView.failure.failureText?.message ?? TEXTS.errorMessage"
      :note="describeAttempt(resultView.failure)"
      :heading-level="3"
      data-testid="o1-request-state-error"
    >
      <!-- 「再試行」は置かない(上の「実行」と同じ操作になるため) -->
      <v-btn variant="text" :to="{ name: ROUTE_NAMES.dashboard }">ダッシュボードを開く</v-btn>
    </StateBlock>

    <div v-else-if="shownSnapshot !== null" class="o1-request__result-body">
      <dl class="o1-request__meta">
        <div>
          <dt class="text-caption-sm text-on-surface-variant">ステータス</dt>
          <dd>
            <ResponseStatusTag :status="shownSnapshot.status" data-testid="o1-request-status" />
          </dd>
        </div>
        <div>
          <dt class="text-caption-sm text-on-surface-variant">リクエスト</dt>
          <dd class="text-id">
            {{ shownSnapshot.request.method }} {{ shownSnapshot.request.path }}
          </dd>
        </div>
      </dl>
      <p v-if="isErrorStatus(shownSnapshot.status)" class="text-caption-sm text-on-surface-variant">
        {{ TEXTS.osResponseNote }}
      </p>
      <PageAlert v-if="shownSnapshot.truncated" type="warning" data-testid="o1-request-truncated">
        <p>{{ TEXTS.truncated }}</p>
      </PageAlert>
      <div
        class="o1-request__output"
        role="region"
        aria-label="応答の本文"
        tabindex="0"
        data-testid="o1-request-output"
      >
        <pre v-if="shownSnapshot.content.kind === 'text'">{{ shownSnapshot.content.text }}</pre>
        <span v-else class="o1-request__output-none text-on-surface-variant">{{
          NO_CONTENT_MESSAGES[shownSnapshot.content.reason]
        }}</span>
      </div>
    </div>
  </DetailCard>
</template>

<style scoped>
.o1-request__intro {
  margin: 0;
  padding: 12px 16px 0;
}
.o1-request__form {
  display: grid;
  gap: 16px;
  padding: 16px;
}
/* メソッド(128px)+パス(残り)で 1 行。幅 600px 未満は縦に積む(DS 4.6) */
.o1-request__row {
  display: grid;
  grid-template-columns: 128px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}
@media (max-width: 599px) {
  .o1-request__row {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
  /* 狭い幅の余白は 12px(UI 仕様 4 章・モックの 600px 未満) */
  .o1-request__intro {
    padding: 12px 12px 0;
  }
  .o1-request__form {
    gap: 12px;
    padding: 12px;
  }
}
.o1-request__mono :deep(input),
.o1-request__mono :deep(textarea) {
  font-family: var(--font-mono);
  font-size: 0.8125rem;
}
.o1-request__body :deep(textarea) {
  line-height: 20px;
  resize: vertical;
}
/* 無効(HEAD): 面 surface-variant・文字は on-surface の 46%・枠は border の 28%・カーソル not-allowed(DS 4.6)。
   Vuetify 既定の全体の薄まり(opacity)は、色を個別に指定するので外す */
.o1-request__body.v-input--disabled {
  opacity: 1;
}
.o1-request__body.v-input--disabled :deep(.v-field) {
  opacity: 1;
  background: rgb(var(--v-theme-surface-variant));
  cursor: not-allowed;
}
.o1-request__body.v-input--disabled :deep(.v-field__outline) {
  color: rgba(var(--v-border-color), 0.28);
  --v-field-border-opacity: 1;
}
.o1-request__body.v-input--disabled :deep(textarea) {
  color: rgba(var(--v-theme-on-surface), 0.46);
  cursor: not-allowed;
}
.o1-request__foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 8px 16px;
}
.o1-request__sending-hint {
  flex: 1 1 auto;
  min-width: 0;
  margin: 0;
}
@media (max-width: 599px) {
  .o1-request__foot .v-btn {
    flex: 1 1 100%;
  }
}

/* 結果のカード: 進行バー(上端)を置くため、基準にする */
.o1-request__result {
  position: relative;
}
.o1-request__skeleton {
  display: grid;
  gap: 12px;
  padding: 16px;
}
.o1-request__result-body {
  display: grid;
  gap: 12px;
  padding: 16px;
}
@media (max-width: 599px) {
  .o1-request__skeleton,
  .o1-request__result-body {
    padding: 12px;
  }
}
.o1-request__result-body p {
  margin: 0;
}
.o1-request__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 32px;
  align-items: flex-start;
  margin: 0;
}
.o1-request__meta > div {
  display: grid;
  gap: 4px;
  min-width: 0;
}
.o1-request__meta dd {
  margin: 0;
  overflow-wrap: anywhere;
}
/* 本文: 折り返さない(桁と字下げを保つ)。領域の中で縦・横にスクロールし、ページ全体は横にスクロールさせない */
.o1-request__output {
  max-height: min(480px, 70vh);
  overflow: auto;
  border: 1px solid rgba(var(--v-border-color), 0.28);
  border-radius: 4px;
  background: rgb(var(--v-theme-background));
}
.o1-request__output pre {
  margin: 0;
  padding: 12px 16px;
  width: max-content;
  min-width: 100%;
  font-family: var(--font-mono);
  font-size: 0.8125rem;
  line-height: 20px;
  white-space: pre;
  tab-size: 2;
  color: rgb(var(--v-theme-on-surface));
}
.o1-request__output-none {
  display: block;
  padding: 12px 16px;
}
</style>
