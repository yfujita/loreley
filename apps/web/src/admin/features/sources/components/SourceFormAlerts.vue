<script setup lang="ts">
// S3・S4 のフォーム上部のアラート(sources 2.4・2.5・2.6・E 6.3・6.5・7.6)。
// - S4: 反映の注意(情報。次に開始するジョブから使われる)/ 起点・範囲・上限の変更の注意(`web`)/ 削除中(編集不可)/ 保存値が読めない項目(警告。説明は別の段落。sources v0.2 2.5)
// - 保存の失敗: 想定外の応答・Crawler の固定文・接続エラー・結果不明(「確認」と「もう一度保存」)。入力内容は残し、消えない
// 項目別のエラーはここに出さない(入力欄の下とエラー要約)。丸めの注意はしきい値の欄の下に出す(E 7.7)。
import { computed, useTemplateRef } from 'vue'

import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import PageAlert from '@/shared/ui/PageAlert.vue'

import type { FormAlert } from '@/admin/features/sources/form/serverErrors'
import {
  UNREADABLE_FIELD_LABELS,
  type RequiredUnreadableField,
  type UnreadableField,
} from '@/admin/features/sources/form/fromSettings'
import type { SourceFormMode } from '@/admin/features/sources/form/sourceFormModel'

const props = defineProps<{
  mode: SourceFormMode
  sourceId: string
  isDeleting: boolean
  unreadableFields: readonly UnreadableField[]
  alert: FormAlert | null
  /** 保存されている値から、登録済みの文書に影響する変更をしている(S4 の `web`) */
  showsScopeChangeWarning: boolean
  /** 保存中(「もう一度保存」を押せない) */
  isSubmitting: boolean
  /**
   * 「もう一度保存」を押せない: 入力内容が直前に送った内容と違う(画面と違う内容を再送しない)。
   * 通常の保存ボタンで、画面の内容を送る。
   */
  resendDisabled: boolean
}>()

const emit = defineEmits<{ resend: [] }>()

const alertElement = useTemplateRef<HTMLElement>('alertElement')
const deletingElement = useTemplateRef<HTMLElement>('deletingElement')

/**
 * 上部アラートにフォーカスを移す(送信の失敗を、長いフォームの末尾で押した利用者に気づかせる)。
 * 保存で削除中(編集不可)に切り替わったときは、削除中のアラートへ。
 */
function focusAlert(): void {
  if (props.isDeleting) deletingElement.value?.focus()
  else alertElement.value?.focus()
}
defineExpose({ focusAlert })

// 説明は「(対象: …)」に入れない: その段落は「入力し直して保存してください」「値を入力するまで変わりません」の対象で、
// 説明は空のまま保存すると、保存されている値が消えて未設定になる(当てはまらない)ため。
const unreadableLabels = computed(() =>
  props.unreadableFields
    .filter((field): field is RequiredUnreadableField => field !== 'description')
    .map((field) => UNREADABLE_FIELD_LABELS[field])
    .join('・'),
)
const isDescriptionUnreadable = computed(() => props.unreadableFields.includes('description'))
const saveLabel = computed(() => (props.mode === 'create' ? '登録' : '保存'))
const resendLabel = computed(() => (props.mode === 'create' ? 'もう一度登録' : 'もう一度保存'))
</script>

<template>
  <div class="source-form-alerts">
    <PageAlert
      v-if="mode === 'edit' && !isDeleting"
      type="info"
      data-testid="s4-state-reflection-note"
    >
      <p>
        保存した設定は、次に開始するジョブから使われます。実行中のジョブには反映されません(実行待ちのジョブには、開始時に反映されます)。
      </p>
    </PageAlert>

    <PageAlert
      v-if="showsScopeChangeWarning && !isDeleting"
      type="warning"
      role="status"
      title="起点・範囲・上限の変更は、登録済みの文書に影響します"
      data-testid="source-form-web-change-warning"
    >
      <ul class="source-form-alerts__list">
        <li>
          <strong
            >起点の URL・ホスト・スキーム(http と https)を変えると、URL が変わるため、古い URL
            の文書は「見つからなくなった」扱いになり、期限(TTL)を過ぎてから削除されます。</strong
          >それまで、同じ内容が新旧 2 件、検索結果に並びます。
        </li>
        <li>
          <strong
            >範囲を狭める(巡回する範囲を絞る・除外する URL
            を増やす)と、外れた文書は同様に期限後に削除されます。</strong
          >一度に多くの文書が外れると、削除の割合のしきい値(「削除の判断」のカード)を超えて、そのクロールでは削除されません。
        </li>
        <li>
          <strong
            >ページ数の上限を下げると、上限の外になった文書は同様に期限後に削除されることがあります。</strong
          >
        </li>
        <li>
          範囲を広げる場合は、新しい文書が追加されます。ただし、ページ数の上限に達すると、以前に取り込んだ文書が上限の外になることがあります。
        </li>
      </ul>
    </PageAlert>

    <div v-if="isDeleting" ref="deletingElement" tabindex="-1" class="source-form-alerts__alert">
      <PageAlert
        type="warning"
        role="status"
        title="このデータソースは削除中のため、編集できません"
        data-testid="s4-state-deleting"
      >
        <p>削除が終わるまで、設定は更新できません。</p>
      </PageAlert>
    </div>

    <PageAlert
      v-if="unreadableFields.length > 0"
      type="warning"
      role="status"
      title="保存されている値を読めない項目があります"
      data-testid="source-form-unreadable"
    >
      <p v-if="unreadableLabels !== ''">
        入力し直して保存してください(対象:
        {{ unreadableLabels }})。値を入力するまで、保存されている設定は変わりません。
      </p>
      <p v-if="isDescriptionUnreadable">
        説明は、保存されている内容を読めないため、入力欄を空にしています。入力せずに保存すると、保存されている値が消え、説明は未設定になります。
      </p>
    </PageAlert>

    <div v-if="alert !== null" ref="alertElement" tabindex="-1" class="source-form-alerts__alert">
      <PageAlert
        :type="alert.variant"
        role="alert"
        :title="alert.title"
        :data-testid="`source-form-alert-${alert.kind}`"
      >
        <p v-for="paragraph in alert.paragraphs" :key="paragraph">{{ paragraph }}</p>
        <p v-if="alert.diagnostic !== null" class="text-caption-sm">{{ alert.diagnostic }}</p>
        <p
          v-if="alert.actions.includes('resend') && resendDisabled"
          id="source-form-resend-reason"
          class="text-caption-sm"
          data-testid="source-form-resend-reason"
        >
          入力内容を変更したため、通常の「{{ saveLabel }}」ボタンで送ってください。
        </p>
        <template v-if="alert.actions.length > 0" #actions>
          <template v-for="action in alert.actions" :key="action">
            <v-btn
              v-if="action === 'check-detail'"
              variant="outlined"
              size="small"
              :to="{ name: ROUTE_NAMES.sourceDetail, params: { sourceId } }"
              data-testid="source-form-check-detail"
              >データソースの詳細で確認</v-btn
            >
            <v-btn
              v-else-if="action === 'resend'"
              variant="outlined"
              size="small"
              :disabled="isSubmitting || resendDisabled"
              :aria-describedby="resendDisabled ? 'source-form-resend-reason' : undefined"
              data-testid="source-form-resend"
              @click="emit('resend')"
              >{{ resendLabel }}</v-btn
            >
            <v-btn
              v-else
              variant="outlined"
              size="small"
              :to="{ name: ROUTE_NAMES.sources }"
              data-testid="source-form-back-to-list"
              >データソース一覧へ</v-btn
            >
          </template>
        </template>
      </PageAlert>
    </div>
  </div>
</template>

<style scoped>
.source-form-alerts {
  display: grid;
  gap: 16px;
}
.source-form-alerts__list {
  margin: 4px 0 0;
  padding-left: 20px;
}
.source-form-alerts:empty {
  display: none;
}
.source-form-alerts__alert:focus-visible {
  outline-offset: 2px;
}
</style>
