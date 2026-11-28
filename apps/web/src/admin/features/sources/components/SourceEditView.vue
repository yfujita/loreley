<script setup lang="ts">
// S4 データソース編集の本体(AF-1。sources 2 章)。`SourceEditPage` が `sourceId` で `:key` して置く:
// ID が変わったら作り直し、フォームの値・検証エラー・サーバーエラー・送信状態をすべて破棄する(E 5.8)。
// 別の ID の設定を、前の ID の入力で全置換して送らない。
import { computed, toRef } from 'vue'

import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import FormPage from '@/admin/templates/FormPage.vue'

import SourceForm from '@/admin/features/sources/components/SourceForm.vue'
import { useCronTimezoneState } from '@/admin/features/sources/composables/useCronTimezone'
import { useSourceEditPage } from '@/admin/features/sources/composables/useSourceEditPage'

const props = defineProps<{ sourceId: string }>()

const { viewState, isConfigUnreadable, editableSettings, reload } = useSourceEditPage(
  toRef(props, 'sourceId'),
)
const { isLoading: timezoneLoading, timezone } = useCronTimezoneState()

const texts = computed(() =>
  isConfigUnreadable.value
    ? {
        errorTitle: 'このデータソースの設定は、画面から編集できません',
        errorMessage:
          '取得設定または種別を読み取れません。意図しない設定にならないよう、フォームを出していません。Crawler の API で設定を直してください。',
      }
    : {
        loadingLabel: '設定を読み込み中',
        errorTitle: '現在の設定を取得できません',
        errorMessage:
          '設定を安全に更新するには、現在の値が必要です。しばらくしてから再試行してください。',
        notfoundTitle: 'データソースが見つかりません',
        notfoundMessage: `識別子 ${props.sourceId} のデータソースは登録されていないか、削除されました。一覧で確認してください。`,
      },
)
</script>

<template>
  <FormPage
    title="データソースを編集"
    sectioned
    :view-state="viewState"
    :texts="texts"
    testid-prefix="s4"
    @retry="reload"
  >
    <template #tag>
      <span class="text-id source-edit__id">{{ sourceId }}</span>
    </template>

    <SourceForm
      v-if="editableSettings !== null"
      mode="edit"
      :initial="editableSettings.values"
      :initial-deleting="editableSettings.status === 'deleting'"
      :rounded-notice="editableSettings.roundedNotice"
      :unreadable-fields="editableSettings.unreadableFields"
      :timezone="timezone"
      :timezone-loading="timezoneLoading"
    />

    <template #notfound-actions>
      <v-btn variant="outlined" :to="{ name: ROUTE_NAMES.sources }">データソース一覧へ戻る</v-btn>
    </template>
  </FormPage>
</template>

<style scoped>
/* 見出しの識別子(等幅。「データソースを編集」に添える) */
.source-edit__id {
  font-size: 1.25rem;
  font-weight: 600;
  line-height: 1.75rem;
}
</style>
