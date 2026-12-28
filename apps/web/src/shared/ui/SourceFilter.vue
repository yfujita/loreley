<script setup lang="ts">
// データソースの絞り込みの行(Search View は UI 5.4、Chat View は CV3 2・3 章)。選択中のタグ、選ぶメニュー、
// 選択を外す操作、SEP-03 の状態。文言の既定値は Search View のもの。
// 「データソースの選択を外す」は SEP-03 に依存しないので、選択がある限り、一覧の状態によらず出す。
import { computed, useId, useTemplateRef, watch, type ComponentPublicInstance } from 'vue'

import {
  hasNoSources,
  hasSourceRow,
  listedSources,
  type SourceListState,
} from '@/shared/lib/sourceFilter'
import { mdiRefresh } from '@/shared/theme/icons'
import PageAlert from '@/shared/ui/PageAlert.vue'
import SourceMenu from '@/shared/ui/SourceMenu.vue'
import SourceTagList from '@/shared/ui/SourceTagList.vue'

const props = withDefaults(
  defineProps<{
    /** 反映済みの選択 */
    selectedIds: readonly string[]
    listState: SourceListState
    /** メニューの説明文 */
    menuCaption?: string
    /** 一覧を取得できないときに、何が対象になるかを示す文(選択がない・ある) */
    failureScopeTexts?: { unselected: string; selected: string }
    /** 一覧にない選択中の ID。タグに印を付ける */
    unlistedIds?: readonly string[]
    /** 一覧にない ID があるときに、行の下に出す注記 */
    unlistedNote?: string
  }>(),
  {
    menuCaption: undefined,
    failureScopeTexts: () => ({
      unselected: 'すべてのデータソースを対象に検索します。',
      selected: '選んだデータソースのまま検索します。',
    }),
    unlistedIds: () => [],
    unlistedNote: undefined,
  },
)

const emit = defineEmits<{
  apply: [sourceIds: string[]]
  clear: []
  retry: []
}>()

const labelId = useId()
const loadingId = useId()
const menu = useTemplateRef<InstanceType<typeof SourceMenu>>('menu')
const retryButton = useTemplateRef<ComponentPublicInstance>('retryButton')

const sources = computed(() => listedSources(props.listState))
const hasSelection = computed(() => props.selectedIds.length > 0)
const isRowShown = computed(() => hasSourceRow(props.listState, props.selectedIds))
const isMenuShown = computed(
  () => props.listState.status !== 'error' && !hasNoSources(props.listState),
)

const failure = computed(() => {
  if (props.listState.status !== 'error') return null
  const { error, isRetrying } = props.listState
  const cause = error.isRetryable
    ? 'データソースの一覧を取得できません。'
    : '予期しないエラーが発生したため、データソースを選べません。'
  const scope = hasSelection.value
    ? props.failureScopeTexts.selected
    : props.failureScopeTexts.unselected
  return {
    message: cause + scope,
    note: error.isRetryable ? null : error.note,
    isRetryable: error.isRetryable,
    isRetrying,
  }
})

// 開いている間の読み直しで 0 件になると、メニューは消える。チェックが黙って失われ、次の質問が全件に
// 広がらないように、消える前(`flush: 'pre'`)に反映する。
watch(
  isMenuShown,
  (isShown) => {
    if (!isShown) commit()
  },
  { flush: 'pre' },
)

// `aria-disabled` のボタンは押せてしまうので、送信中はここで無視する。
function retry(): void {
  if (!failure.value?.isRetrying) emit('retry')
}

/** 「データソースを選ぶ」にフォーカスする。ないか、押せなければ false。 */
function focusMenuButton(): boolean {
  return menu.value?.focusButton() ?? false
}

/** この行の操作にフォーカスする(「選ぶ」、なければ「再試行」)。どちらもなければ false。 */
function focusOperation(): boolean {
  if (focusMenuButton()) return true
  if (retryButton.value === null) return false
  ;(retryButton.value.$el as HTMLElement).focus()
  return true
}

/** 「データソースを選ぶ」のメニューを開く。 */
function openMenu(): void {
  menu.value?.open()
}

/** 開いているメニューのチェックを、待たずに反映して閉じる。 */
function commit(): void {
  menu.value?.commit()
}

defineExpose({ commit, focusMenuButton, focusOperation, openMenu })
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
    <SourceTagList
      v-if="hasSelection"
      :source-ids="selectedIds"
      :sources="sources"
      :unlisted-ids="unlistedIds"
    />
    <span v-else-if="listState.status !== 'error'" class="source-filter__all">すべて</span>

    <SourceMenu
      v-if="isMenuShown"
      ref="menu"
      :sources="sources"
      :selected-ids="selectedIds"
      :caption="menuCaption"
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

    <p v-if="unlistedIds.length > 0 && unlistedNote !== undefined" class="source-filter__note">
      {{ unlistedNote }}
    </p>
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
.source-filter .source-filter__alert {
  flex: 1 1 320px;
  padding: 8px 12px;
}
.source-filter__note {
  flex-basis: 100%;
  margin: 0;
  font-size: 0.75rem;
  line-height: 1.125rem;
  color: rgb(var(--v-theme-on-surface-variant));
}
</style>
