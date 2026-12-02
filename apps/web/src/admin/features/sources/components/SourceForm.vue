<script setup lang="ts">
// S3 登録・S4 編集の共有フォーム(AF-1。sources 2 章・E 7 章)。1 本の `<form>` に 4 つのカード(基本・取得設定・実行周期・削除の判断)。
// 状態(値・検証・サーバーのエラー・送信中)は `useSourceForm` が持つ。ここは並べるだけ。S4 は取得した設定(`initial`)で始める。
// 入力欄は自前でヘルプ・エラーを出すので、すべて `hide-details` を付ける(Vuetify の詳細領域の空の `role="alert"` を出さない。0011)。
import { computed, nextTick, ref, useTemplateRef, watch } from 'vue'

import DetailCard from '@/admin/components/detail-card/DetailCard.vue'
import FormDisclosure from '@/admin/components/form-parts/FormDisclosure.vue'
import PatternListInput from '@/admin/components/form-parts/PatternListInput.vue'
import SettingSwitch from '@/admin/components/form-parts/SettingSwitch.vue'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { DESCRIPTION_MAX_CHARS, MAX_PATTERNS } from '@/admin/lib/validation/limits'
import { countDescriptionChars } from '@/admin/lib/validation/rules'
import { formatCount } from '@/shared/lib/number'
import { mdiAlertOutline } from '@/shared/theme/icons'
import ErrorSummary, { type ErrorSummaryItem } from '@/shared/ui/ErrorSummary.vue'
import FormField from '@/shared/ui/FormField.vue'

import SourceFormAlerts from '@/admin/features/sources/components/SourceFormAlerts.vue'
import { useSourceForm } from '@/admin/features/sources/composables/useSourceForm'
import {
  DEFAULT_EXTENSIONS,
  FILE_SYSTEM_FIELDS,
  FILE_SYSTEM_TYPE_LABEL,
  hasNonDefaultAdvancedConfig,
  PATTERN_SYNTAX_HELP,
  summarizeAdvancedConfig,
} from '@/admin/features/sources/form/connectors/fileSystem'
import { FORM_FIELD_IDS } from '@/admin/features/sources/form/fieldIds'
import {
  roundedNoticeText,
  type RoundedNotice,
  type UnreadableField,
} from '@/admin/features/sources/form/fromSettings'
import type {
  SourceFormMode,
  SourceFormValues,
} from '@/admin/features/sources/form/sourceFormModel'

const props = withDefaults(
  defineProps<{
    mode: SourceFormMode
    /** S3 は空欄の初期値、S4 は取得した設定。マウント時に 1 度だけ使う(以降は差し替えない。E 5.8) */
    initial: SourceFormValues
    /** S4: 取得した時点で削除中(編集不可) */
    initialDeleting?: boolean
    roundedNotice?: RoundedNotice | null
    unreadableFields?: readonly UnreadableField[]
    /** EP-14 の `cron_timezone`。null は取得できない */
    timezone: string | null
    /** EP-14 の応答待ち(「取得できません」とも出さない) */
    timezoneLoading?: boolean
  }>(),
  {
    initialDeleting: false,
    roundedNotice: null,
    unreadableFields: () => [],
    timezoneLoading: false,
  },
)

const form = useSourceForm({
  mode: props.mode,
  initial: props.initial,
  initialDeleting: props.initialDeleting,
  unreadableCron: props.unreadableFields.includes('scheduleCron'),
})
const { values } = form

const isCreate = props.mode === 'create'
const testidPrefix = isCreate ? 's3' : 's4'
const saveLabel = isCreate ? '登録' : '保存'

// ── 詳細な取得設定(折りたたみ): S3 は閉じて始める。S4 は既定と違う値があれば開く。エラーがあるときは開く(2.3.3)
const advancedOpen = ref(!isCreate && hasNonDefaultAdvancedConfig(props.initial.connectorConfig))
const advancedSummary = computed(() => summarizeAdvancedConfig(values.connectorConfig))

const includeDisplay = computed(() => form.patternDisplay('includePatterns'))
const excludeDisplay = computed(() => form.patternDisplay('excludePatterns'))
const hasAdvancedError = computed(() =>
  [includeDisplay.value, excludeDisplay.value].some(
    (display) =>
      display.list !== undefined ||
      Object.keys(display.serverRows).length > 0 ||
      (form.submitted.value && Object.keys(display.clientRows).length > 0),
  ),
)
watch(hasAdvancedError, (hasError) => {
  if (hasError) advancedOpen.value = true
})

// ── エラー要約: 送信のたびにフォーカスを移す。リンクは閉じている折りたたみを開いてから項目にフォーカスする
const summary = useTemplateRef<InstanceType<typeof ErrorSummary>>('summary')
const alerts = useTemplateRef<InstanceType<typeof SourceFormAlerts>>('alerts')

watch(form.summaryVersion, () => void nextTick(() => summary.value?.focus()))
watch(form.alertVersion, () => void nextTick(() => alerts.value?.focusAlert()))

const ADVANCED_FIELD_PREFIXES = [
  'source-form-include-patterns',
  'source-form-exclude-patterns',
] as const
function onSummarySelect(item: ErrorSummaryItem): void {
  if (ADVANCED_FIELD_PREFIXES.some((prefix) => item.fieldId.startsWith(prefix))) {
    advancedOpen.value = true
  }
}

// ── 値の組み立て(入力欄の下の補足)

const ttlUnit = computed(() => (values.ttlMode === 'days' ? '日' : '秒'))
const ttlHelp = computed(() =>
  values.ttlMode === 'days'
    ? '最後に見つかった日時(存在確認日時)からこの日数を過ぎた文書が、削除の対象になります。1 以上の整数。(単位: 日)'
    : '最後に見つかった日時(存在確認日時)からこの秒数を過ぎた文書が、削除の対象になります。1 以上の整数。(単位: 秒)',
)
const roundedNoticeMessage = computed(() =>
  roundedNoticeText(props.roundedNotice, values.ratioThresholdPercent),
)

// 説明: 数え方はサーバーと同じ(前後の空白を除いたコードポイント数)。Vuetify の `counter` は UTF-16 の長さで空白も数えるので使わない。
const descriptionCount = computed(() => countDescriptionChars(values.description))
const isDescriptionOverLimit = computed(() => descriptionCount.value > DESCRIPTION_MAX_CHARS)
const descriptionCounterText = computed(
  () =>
    `${formatCount(descriptionCount.value)} / ${formatCount(DESCRIPTION_MAX_CHARS)} 文字${isDescriptionOverLimit.value ? '(超過)' : ''}`,
)
const isDescriptionUnreadable = props.unreadableFields.includes('description')
const descriptionHelp = isCreate
  ? 'どんな文書が入っているか、何に使うかを書けます。空のままでも登録できます。改行できます。'
  : 'どんな文書が入っているか、何に使うかを書けます。空にして保存すると未設定になります。改行できます。'

const disabled = computed(() => form.isDeleting.value)
const submitDisabled = computed(() => form.isSubmitting.value || form.isDeleting.value)
const cancelTo = computed(() =>
  isCreate
    ? { name: ROUTE_NAMES.sources }
    : { name: ROUTE_NAMES.sourceDetail, params: { sourceId: values.sourceId } },
)
const submitReasonId = 'source-form-submit-reason'
const formLabel = isCreate ? 'データソースの登録' : 'データソースの編集'

function onSubmit(): void {
  void form.submit()
}

/** 「手動実行のみにする」。選んだあとは、cron 欄にフォーカスを戻す(押したボタンが消えるため)。 */
function onChooseManualCron(): void {
  form.chooseManualCron()
  void nextTick(() => document.getElementById(FORM_FIELD_IDS.scheduleCron)?.focus())
}

function onResend(): void {
  void form.resend()
}
</script>

<template>
  <form
    class="source-form"
    novalidate
    :aria-label="formLabel"
    :data-testid="`${testidPrefix}-form`"
    @submit.prevent="onSubmit"
  >
    <ErrorSummary
      ref="summary"
      :items="form.summaryItems.value"
      :data-testid="`${testidPrefix}-error-summary`"
      @select="onSummarySelect"
    />
    <SourceFormAlerts
      ref="alerts"
      :mode="mode"
      :source-id="form.sentSourceId.value"
      :is-deleting="form.isDeleting.value"
      :unreadable-fields="unreadableFields"
      :alert="form.alert.value"
      :is-submitting="form.isSubmitting.value"
      :resend-disabled="!form.canResend.value"
      @resend="onResend"
    />

    <DetailCard title="基本" testid="source-form-card-basic">
      <div class="source-form__fields">
        <FormField
          label="識別子(source_id)"
          :required="isCreate"
          :input-id="FORM_FIELD_IDS.sourceId"
          :error="form.fieldError('sourceId')"
        >
          <template #help>
            <template v-if="isCreate"
              >半角英数字で始まり、半角英数字と . _ - が使えます(256
              文字まで)。登録後は変更できません。</template
            >
            <template v-else>登録後は変更できません。</template>
          </template>
          <template #default="{ inputId, describedBy, invalid }">
            <v-text-field
              :id="inputId"
              v-model="values.sourceId"
              class="source-form__mono"
              :class="{ 'source-form__readonly': !isCreate }"
              autocomplete="off"
              spellcheck="false"
              placeholder="例: demo-handbook"
              hide-details
              :readonly="!isCreate"
              :disabled="disabled && isCreate"
              :error="invalid"
              :aria-invalid="invalid ? 'true' : undefined"
              :aria-describedby="describedBy"
              data-testid="source-form-source-id"
              @blur="form.touch('sourceId')"
            />
          </template>
        </FormField>

        <FormField
          label="種別"
          :required="isCreate"
          :input-id="FORM_FIELD_IDS.connectorType"
          :error="form.fieldError('connectorType')"
        >
          <template #help>
            登録後は変更できません。種別によって、「取得設定」の項目が変わります。
          </template>
          <template #default="{ inputId, describedBy, invalid }">
            <v-select
              v-if="isCreate"
              :id="inputId"
              v-model="values.connectorType"
              :items="[{ title: FILE_SYSTEM_TYPE_LABEL, value: 'file_system' }]"
              hide-details
              :disabled="disabled"
              :error="invalid"
              :aria-describedby="describedBy"
              data-testid="source-form-connector-type"
            />
            <v-text-field
              v-else
              :id="inputId"
              class="source-form__readonly"
              :model-value="FILE_SYSTEM_TYPE_LABEL"
              readonly
              hide-details
              :aria-describedby="describedBy"
              data-testid="source-form-connector-type"
            />
          </template>
        </FormField>

        <FormField
          label="説明"
          :input-id="FORM_FIELD_IDS.description"
          :error="form.fieldError('description')"
        >
          <!-- ヘルプの行にカウンタを並べる(FormField はヘルプを `aria-describedby` に結ぶので、欄にフォーカスしたとき文字数も読み上げられる) -->
          <template #help>
            <span
              v-if="isDescriptionUnreadable"
              class="source-form__notice source-form__notice--block"
              data-testid="source-form-description-unreadable"
              ><v-icon
                :icon="mdiAlertOutline"
                size="16"
              />保存されている説明を読めないため、空にしています。入力せずに保存すると未設定になります。</span
            >
            <span class="source-form__help-row">
              <span>{{ descriptionHelp }}</span>
              <span
                class="source-form__counter"
                :class="{ 'source-form__counter--over': isDescriptionOverLimit }"
                data-testid="source-form-description-counter"
                >{{ descriptionCounterText }}</span
              >
            </span>
          </template>
          <template #default="{ inputId, describedBy, invalid }">
            <!-- `maxlength` は付けない: 貼り付けた長文を黙って切り捨てず、超過をカウンタとエラーで示す -->
            <v-textarea
              :id="inputId"
              v-model="values.description"
              class="source-form__description"
              rows="3"
              max-rows="10"
              auto-grow
              autocomplete="off"
              placeholder="例: 全社員向けの社内規程集。人事・総務・経理の規程を収録"
              hide-details
              :disabled="disabled"
              :error="invalid"
              :aria-invalid="invalid ? 'true' : undefined"
              :aria-describedby="describedBy"
              :data-testid="FORM_FIELD_IDS.description"
              @blur="form.touch('description')"
            />
          </template>
        </FormField>
      </div>
    </DetailCard>

    <DetailCard title="取得設定" testid="source-form-card-config">
      <div class="source-form__fields">
        <FormField
          :label="FILE_SYSTEM_FIELDS.root.label"
          required
          :input-id="FORM_FIELD_IDS.root"
          :help="FILE_SYSTEM_FIELDS.root.help"
          :error="form.fieldError('root')"
        >
          <template #default="{ inputId, describedBy, invalid }">
            <v-text-field
              :id="inputId"
              v-model="values.connectorConfig.root"
              class="source-form__mono"
              autocomplete="off"
              spellcheck="false"
              :placeholder="FILE_SYSTEM_FIELDS.root.placeholder"
              hide-details
              :disabled="disabled"
              :error="invalid"
              :aria-invalid="invalid ? 'true' : undefined"
              :aria-describedby="describedBy"
              :data-testid="FILE_SYSTEM_FIELDS.root.testid"
              @blur="form.touch('root')"
            />
          </template>
        </FormField>

        <FormDisclosure
          v-model:open="advancedOpen"
          title="詳細な取得設定"
          :summary="advancedSummary"
          :testid="FORM_FIELD_IDS.configDetails"
        >
          <div class="source-form__extensions">
            <p class="text-body-strong">既定の拡張子(固定。ここでは変更できません)</p>
            <ul class="source-form__chips">
              <li v-for="extension in DEFAULT_EXTENSIONS" :key="extension" class="text-id">
                {{ extension }}
              </li>
            </ul>
            <p class="text-caption-sm text-on-surface-variant">
              ファイル名の最後の拡張子(大文字小文字は区別しません)で判定します。
            </p>
          </div>

          <PatternListInput
            v-model="values.connectorConfig.includePatterns"
            :label="FILE_SYSTEM_FIELDS.includePatterns.label"
            :help="FILE_SYSTEM_FIELDS.includePatterns.help"
            :emphasis="FILE_SYSTEM_FIELDS.includePatterns.emphasis"
            :testid="FILE_SYSTEM_FIELDS.includePatterns.testid"
            :max="MAX_PATTERNS"
            empty-text="パターンはありません(既定の拡張子だけが対象です)"
            :list-error="includeDisplay.list"
            :client-row-errors="includeDisplay.clientRows"
            :server-row-errors="includeDisplay.serverRows"
            :show-all-errors="form.submitted.value"
            :disabled="disabled"
          />
          <PatternListInput
            v-model="values.connectorConfig.excludePatterns"
            :label="FILE_SYSTEM_FIELDS.excludePatterns.label"
            :help="FILE_SYSTEM_FIELDS.excludePatterns.help"
            :emphasis="FILE_SYSTEM_FIELDS.excludePatterns.emphasis"
            :testid="FILE_SYSTEM_FIELDS.excludePatterns.testid"
            :max="MAX_PATTERNS"
            empty-text="除外するパターンはありません"
            :list-error="excludeDisplay.list"
            :client-row-errors="excludeDisplay.clientRows"
            :server-row-errors="excludeDisplay.serverRows"
            :show-all-errors="form.submitted.value"
            :disabled="disabled"
          />

          <details class="source-form__syntax">
            <summary>パターンの書き方と例</summary>
            <ul>
              <li v-for="rule in PATTERN_SYNTAX_HELP.rules" :key="rule">{{ rule }}</li>
              <li>
                例:
                <code
                  v-for="example in PATTERN_SYNTAX_HELP.examples"
                  :key="example"
                  class="text-id"
                  >{{ example }}</code
                >
              </li>
              <li>{{ PATTERN_SYNTAX_HELP.note }}</li>
            </ul>
          </details>

          <SettingSwitch
            v-model="values.connectorConfig.followSymlinks"
            :label="FILE_SYSTEM_FIELDS.followSymlinks.label"
            :help="FILE_SYSTEM_FIELDS.followSymlinks.help"
            :warning="FILE_SYSTEM_FIELDS.followSymlinks.warning"
            :default-value="false"
            :testid="FILE_SYSTEM_FIELDS.followSymlinks.testid"
            :disabled="disabled"
          />
          <SettingSwitch
            v-model="values.connectorConfig.includeHidden"
            :label="FILE_SYSTEM_FIELDS.includeHidden.label"
            :help="FILE_SYSTEM_FIELDS.includeHidden.help"
            :warning="FILE_SYSTEM_FIELDS.includeHidden.warning"
            :default-value="false"
            :testid="FILE_SYSTEM_FIELDS.includeHidden.testid"
            :disabled="disabled"
          />
        </FormDisclosure>
      </div>
    </DetailCard>

    <DetailCard title="実行周期" testid="source-form-card-schedule">
      <div class="source-form__fields">
        <FormField
          label="cron 式"
          :input-id="FORM_FIELD_IDS.scheduleCron"
          :error="form.fieldError('scheduleCron')"
        >
          <template #help>
            分 時 日 月 曜日の 5 項目を空白 1 つで区切ります(例: 0 3 * * * は毎日
            3:00)。空にすると手動のみで実行します。
            <template v-if="timezoneLoading" />
            <template v-else-if="timezone !== null">
              この cron は <strong>{{ timezone }}</strong>(Crawler の設定)で解釈されます。
            </template>
            <span v-else class="source-form__notice"
              ><v-icon
                :icon="mdiAlertOutline"
                size="16"
              />適用されるタイムゾーンを取得できません。Crawler
              の設定を確認してください。意図した時刻とずれる可能性があります。</span
            >
          </template>
          <template #default="{ inputId, describedBy, invalid }">
            <v-text-field
              :id="inputId"
              v-model="values.scheduleCron"
              class="source-form__mono"
              autocomplete="off"
              spellcheck="false"
              placeholder="例: 0 3 * * *"
              hide-details
              :disabled="disabled"
              :error="invalid"
              :aria-invalid="invalid ? 'true' : undefined"
              :aria-describedby="describedBy"
              data-testid="source-form-schedule-cron"
              @blur="form.touch('scheduleCron')"
            />
            <!-- 保存されている cron 式が読めないとき(S4): cron 式を入力するか、「手動実行のみにする」を選ぶまで保存できない(E 7.6) -->
            <div
              v-if="form.isCronUnreadable"
              class="source-form__cron-choice"
              data-testid="source-form-cron-choice"
            >
              <v-btn
                v-if="form.isCronChoiceRequired.value"
                type="button"
                variant="outlined"
                size="small"
                :disabled="disabled"
                data-testid="source-form-cron-manual"
                @click="onChooseManualCron"
                >手動実行のみにする</v-btn
              >
              <p
                v-else-if="values.scheduleCron.trim() === ''"
                class="text-caption-sm text-on-surface-variant"
                role="status"
                data-testid="source-form-cron-manual-chosen"
              >
                手動実行のみで保存します(cron 式は空のままです)。
              </p>
            </div>
          </template>
        </FormField>
      </div>
    </DetailCard>

    <DetailCard title="削除の判断" testid="source-form-card-deletion">
      <div class="source-form__fields">
        <FormField
          label="TTL"
          required
          :input-id="FORM_FIELD_IDS.ttl"
          :error="form.fieldError('ttl')"
        >
          <template #help>
            {{ ttlHelp }}
            <span
              v-if="values.ttlMode === 'seconds'"
              class="source-form__notice"
              data-testid="source-form-ttl-seconds-note"
              ><v-icon
                :icon="mdiAlertOutline"
                size="16"
              />保存されている値が日で割り切れないため、秒で表示しています。</span
            >
          </template>
          <template #default="{ inputId, describedBy, invalid }">
            <div class="source-form__affix">
              <v-text-field
                :id="inputId"
                v-model="values.ttlValue"
                inputmode="numeric"
                autocomplete="off"
                placeholder="例: 30"
                hide-details
                :disabled="disabled"
                :error="invalid"
                :aria-invalid="invalid ? 'true' : undefined"
                :aria-describedby="describedBy"
                data-testid="source-form-ttl"
                @blur="form.touch('ttl')"
              />
              <span class="source-form__suffix" aria-hidden="true">{{ ttlUnit }}</span>
            </div>
          </template>
        </FormField>
        <FormField
          label="削除の割合しきい値"
          required
          :input-id="FORM_FIELD_IDS.ratioThresholdPercent"
          :error="form.fieldError('ratioThresholdPercent')"
        >
          <template #help>
            削除対象が、削除前の登録文書数のこの割合を超えると、そのクロールでは削除しません。0 以上
            100 未満。(単位: %)
            <span
              v-if="roundedNoticeMessage !== null"
              class="source-form__notice"
              data-testid="source-form-rounded-notice"
              ><v-icon :icon="mdiAlertOutline" size="16" />{{ roundedNoticeMessage }}</span
            >
          </template>
          <template #default="{ inputId, describedBy, invalid }">
            <div class="source-form__affix">
              <v-text-field
                :id="inputId"
                v-model="values.ratioThresholdPercent"
                inputmode="decimal"
                autocomplete="off"
                placeholder="例: 20"
                hide-details
                :disabled="disabled"
                :error="invalid"
                :aria-invalid="invalid ? 'true' : undefined"
                :aria-describedby="describedBy"
                data-testid="source-form-ratio-threshold"
                @blur="form.touch('ratioThresholdPercent')"
              />
              <span class="source-form__suffix" aria-hidden="true">%</span>
            </div>
          </template>
        </FormField>

        <FormField
          label="最小件数"
          required
          :input-id="FORM_FIELD_IDS.minDeleteCount"
          help="削除対象がこの件数以下なら、割合に関わらず削除します。0 以上の整数。(単位: 件)"
          :error="form.fieldError('minDeleteCount')"
        >
          <template #default="{ inputId, describedBy, invalid }">
            <div class="source-form__affix">
              <v-text-field
                :id="inputId"
                v-model="values.minDeleteCount"
                inputmode="numeric"
                autocomplete="off"
                placeholder="例: 10"
                hide-details
                :disabled="disabled"
                :error="invalid"
                :aria-invalid="invalid ? 'true' : undefined"
                :aria-describedby="describedBy"
                data-testid="source-form-min-delete-count"
                @blur="form.touch('minDeleteCount')"
              />
              <span class="source-form__suffix" aria-hidden="true">件</span>
            </div>
          </template>
        </FormField>
      </div>
    </DetailCard>

    <div class="source-form__actions">
      <v-btn variant="text" :to="cancelTo" data-testid="source-form-cancel">{{
        form.isDeleting.value ? '詳細へ戻る' : 'キャンセル'
      }}</v-btn>
      <v-btn
        type="submit"
        :disabled="submitDisabled"
        :aria-describedby="submitDisabled ? submitReasonId : undefined"
        data-testid="source-form-submit"
      >
        {{ form.isSubmitting.value ? `${saveLabel}中…` : saveLabel }}
      </v-btn>
      <span
        v-if="form.isSubmitting.value"
        :id="submitReasonId"
        class="text-caption-sm text-on-surface-variant"
        role="status"
        data-testid="source-form-submit-reason"
      >
        {{
          isCreate
            ? '登録しています。完了すると詳細画面に移動します。'
            : '保存しています。完了すると詳細画面に移動します。'
        }}
      </span>
      <span
        v-else-if="form.isDeleting.value"
        :id="submitReasonId"
        class="text-caption-sm text-on-surface-variant"
      >
        削除中のため保存できません。
      </span>
    </div>
  </form>
</template>

<style scoped>
.source-form {
  display: grid;
  gap: 16px;
  max-width: 720px;
}
.source-form__fields {
  display: grid;
  gap: 20px;
  padding: 16px;
}
.source-form__mono :deep(input) {
  font-family: var(--font-mono);
  font-size: 0.8125rem;
}
/* 説明は散文なので、等幅にしない(本文のフォント)。3 行分の高さを確保し、縦方向のリサイズを許す */
.source-form__description :deep(.v-field) {
  min-height: 88px;
}
.source-form__description :deep(textarea) {
  resize: vertical;
}
.source-form__help-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0 12px;
  justify-content: space-between;
}
/* 幅が足りないときはヘルプの下の行に回り、右寄せのまま */
.source-form__counter {
  margin-left: auto;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
.source-form__counter--over {
  font-weight: 600;
  color: rgb(var(--v-theme-error));
}
/* 読み取り専用(登録後に変えられない項目): surface-variant の面+破線の枠(DS 4.6)。フォーカスはできる(値を読み上げるため) */
.source-form__readonly :deep(.v-field) {
  background: rgb(var(--v-theme-surface-variant));
}
.source-form__readonly :deep(.v-field__outline) {
  --v-field-border-opacity: 1;
  border-style: dashed;
}
.source-form__readonly :deep(.v-field__outline *) {
  border-style: dashed;
}
/* 単位つきの入力は最大 280px。狭い幅では幅いっぱい(DS 4.6) */
.source-form__affix {
  display: flex;
  align-items: stretch;
  max-width: 280px;
}
.source-form__affix :deep(.v-input) {
  flex: 1 1 auto;
  min-width: 0;
}
.source-form__affix :deep(.v-field) {
  border-top-right-radius: 0;
  border-bottom-right-radius: 0;
}
.source-form__suffix {
  display: flex;
  align-items: center;
  padding: 0 12px;
  border: 1px solid rgb(var(--v-theme-line-strong));
  border-left: 0;
  border-radius: 0 4px 4px 0;
  background: rgb(var(--v-theme-surface-variant));
  color: rgb(var(--v-theme-on-surface-variant));
}
.source-form__extensions {
  display: grid;
  gap: 4px;
}
.source-form__extensions p {
  margin: 0;
}
.source-form__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin: 0;
  padding: 0;
  list-style: none;
}
.source-form__chips li {
  padding: 0 8px;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 4px;
  background: rgb(var(--v-theme-surface-variant));
}
.source-form__syntax summary {
  cursor: pointer;
  font-weight: 600;
  padding: 4px 0;
}
.source-form__syntax ul {
  margin: 4px 0 0;
  padding-left: 20px;
}
.source-form__syntax code {
  margin-right: 8px;
}
.source-form__notice {
  display: inline-flex;
  gap: 6px;
  align-items: flex-start;
  font-weight: 600;
  color: rgb(var(--v-theme-on-warning-container));
}
.source-form__notice--block {
  display: flex;
  margin-bottom: 4px;
}
.source-form__cron-choice {
  margin-top: 8px;
}
.source-form__cron-choice p {
  margin: 0;
}
.source-form__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 12px;
  align-items: center;
  justify-content: flex-end;
}
@media (max-width: 599px) {
  /* 幅 600px 未満は、入力欄の高さを 44px にする(DS 4.6)。単位つきの入力は幅いっぱい */
  .source-form :deep(.v-input) {
    --v-input-control-height: 44px;
  }
  .source-form__description :deep(.v-field) {
    min-height: 96px;
  }
  .source-form__affix {
    max-width: none;
  }
}
</style>
