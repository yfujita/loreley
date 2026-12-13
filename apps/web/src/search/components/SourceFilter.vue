<script setup lang="ts">
// データソースの絞り込みの行(UI 5.4)。選択中のタグ、選ぶメニュー、選択を外す操作、SEP-03 の状態。
// 「データソースの選択を外す」は SEP-03 に依存しないので、選択がある限り、一覧の状態によらず出す。
import { computed, useId, useTemplateRef, type ComponentPublicInstance } from 'vue'

import SourceMenu from '@/search/components/SourceMenu.vue'
import SourceTag from '@/search/components/SourceTag.vue'
import { hasNoSources, type SourceListState } from '@/search/lib/sourceListState'
import { mdiRefresh } from '@/shared/theme/icons'
import PageAlert from '@/shared/ui/PageAlert.vue'
import StatusTag from '@/shared/ui/StatusTag.vue'

const props = defineProps<{
  /** 反映済みの選択(URL の値) */
  selectedIds: readonly string[]
  listState: SourceListState
}>()

const emit = defineEmits<{
  apply: [sourceIds: string[]]
  clear: []
  retry: []
}>()

const labelId = useId()
const loadingId = useId()
const menu = useTemplateRef<InstanceType<typeof SourceMenu>>('menu')
const retryButton = useTemplateRef<ComponentPublicInstance>('retryButton')

const sources = computed(() => (props.listState.status === 'ready' ? props.listState.sources : []))
const hasSelection = computed(() => props.selectedIds.length > 0)
const isUnregistered = computed(() => hasNoSources(props.listState))
// データソースが未登録で選択もなければ、行ごと出さない。
const isRowShown = computed(() => hasSelection.value || !isUnregistered.value)
const isMenuShown = computed(() => props.listState.status !== 'error' && !isUnregistered.value)

const deletingIds = computed(
  () =>
    new Set(
      sources.value
        .filter((source) => source.status === 'deleting')
        .map((source) => source.source_id),
    ),
)

const failure = computed(() => {
  if (props.listState.status !== 'error') return null
  const { error, isRetrying } = props.listState
  const cause = error.isRetryable
    ? 'データソースの一覧を取得できません。'
    : '予期しないエラーが発生したため、データソースを選べません。'
  const scope = hasSelection.value
    ? '選んだデータソースのまま検索します。'
    : 'すべてのデータソースを対象に検索します。'
  return {
    message: cause + scope,
    note: error.isRetryable ? null : error.note,
    isRetryable: error.isRetryable,
    isRetrying,
  }
})

// `aria-disabled` のボタンは押せてしまうので、送信中はここで無視する。
function retry(): void {
  if (!failure.value?.isRetrying) emit('retry')
}

/** この行の操作にフォーカスする(「選ぶ」、なければ「再試行」)。どちらもなければ false。 */
function focusOperation(): boolean {
  if (menu.value?.focusButton()) return true
  if (retryButton.value === null) return false
  ;(retryButton.value.$el as HTMLElement).focus()
  return true
}

/** 「データソースを選ぶ」のメニューを開く。 */
function openMenu(): void {
  menu.value?.open()
}

defineExpose({ focusOperation, openMenu })
</script>

<template>
  <div
    v-if="isRowShown"
    class="source-filter"
    role="group"
    :aria-labelledby="labelId"
    data-testid="q1-source-filter"
  >
    <span :id="labelId" class="source-filter__label">データソース</span>
    <ul
      v-if="hasSelection"
      class="source-filter__chosen"
      :aria-label="`選択中のデータソース(${selectedIds.length} 件)`"
    >
      <li v-for="sourceId in selectedIds" :key="sourceId" class="source-filter__chosen-item">
        <SourceTag :source-id="sourceId" />
        <StatusTag v-if="deletingIds.has(sourceId)" kind="source" value="deleting" />
      </li>
    </ul>
    <span v-else-if="listState.status !== 'error'" class="source-filter__all">すべて</span>

    <SourceMenu
      v-if="isMenuShown"
      ref="menu"
      :sources="sources"
      :selected-ids="selectedIds"
      :is-disabled="listState.status === 'loading'"
      :described-by="listState.status === 'loading' ? loadingId : undefined"
      @apply="emit('apply', $event)"
    />
    <v-btn v-if="hasSelection" variant="text" size="small" @click="emit('clear')">
      データソースの選択を外す
    </v-btn>
    <span
      v-if="listState.status === 'loading'"
      :id="loadingId"
      class="source-filter__loading"
      role="status"
    >
      データソースの一覧を読み込んでいます
    </span>

    <PageAlert
      v-if="failure !== null"
      type="error"
      role="alert"
      class="source-filter__alert"
      data-testid="q1-source-filter-error"
    >
      <p>{{ failure.message }}</p>
      <p v-if="failure.note !== null" class="text-caption-sm">{{ failure.note }}</p>
      <template v-if="failure.isRetryable" #actions>
        <v-btn
          ref="retryButton"
          variant="outlined"
          size="small"
          :prepend-icon="mdiRefresh"
          :aria-disabled="failure.isRetrying ? 'true' : undefined"
          @click="retry"
        >
          {{ failure.isRetrying ? '再試行しています' : '再試行' }}
        </v-btn>
      </template>
    </PageAlert>
  </div>
</template>

<style scoped>
.source-filter {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: var(--q-filter-justify, flex-start);
  gap: 8px 12px;
}
.source-filter__label {
  font-weight: 600;
}
.source-filter__all,
.source-filter__loading {
  color: rgb(var(--v-theme-on-surface-variant));
}
.source-filter__loading {
  font-size: 0.75rem;
  line-height: 1.125rem;
}
.source-filter__chosen {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: inherit;
  gap: 6px;
  min-width: 0;
  max-width: 100%;
  margin: 0;
  padding: 0;
  list-style: none;
}
.source-filter__chosen-item {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  min-width: 0;
  max-width: 100%;
}
.source-filter .source-filter__alert {
  flex: 1 1 320px;
  padding: 8px 12px;
}
</style>
