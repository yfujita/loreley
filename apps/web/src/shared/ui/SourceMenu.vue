<script setup lang="ts">
// 「データソースを選ぶ」と選択のメニュー(UI 5.4)。チェックの変更はここにだけ持ち、閉じたとき(か `commit()`)に
// 1 回だけ反映する。
// `attach` は指定しない(body 直下に描くので、メニューの中の操作が検索の `form` を送信しない。SFE v0.2 4.3)。
import { computed, onBeforeUnmount, onMounted, ref, useId, useTemplateRef, watch } from 'vue'

import { formatCount } from '@/shared/lib/number'
import { MAX_SOURCE_IDS, type SourceOption } from '@/shared/lib/sourceFilter'
import { mdiChevronDown, mdiChevronUp } from '@/shared/theme/icons'
import PageAlert from '@/shared/ui/PageAlert.vue'
import StatusTag from '@/shared/ui/StatusTag.vue'

const props = withDefaults(
  defineProps<{
    sources: readonly SourceOption[]
    /** 反映済みの選択 */
    selectedIds: readonly string[]
    /** メニューの説明文 */
    caption?: string
    /** 一覧を読み込んでいて、まだ選べない */
    isDisabled: boolean
    /** 起動ボタンの説明の id */
    describedBy?: string
  }>(),
  { caption: '複数選べます。閉じると結果に反映します。', describedBy: undefined },
)

const emit = defineEmits<{ apply: [sourceIds: string[]] }>()

const titleId = useId()
const limitId = useId()
// 起動ボタンの `ref` は、`v-menu` が渡す属性の `ref` で上書きされるので、囲む要素から取る。
const activatorBox = useTemplateRef<HTMLElement>('activatorBox')
const optionList = useTemplateRef<HTMLElement>('optionList')

const isOpen = ref(false)
const draftIds = ref<ReadonlySet<string>>(new Set())
/** 下書きを反映する必要があるかを比べる基準 */
let draftBaseKey = ''

const isLimitReached = computed(() => draftIds.value.size >= MAX_SOURCE_IDS)

function selectionKey(sourceIds: Iterable<string>): string {
  return [...sourceIds].sort().join(' ')
}

function startDraft(): void {
  draftIds.value = new Set(props.selectedIds)
  draftBaseKey = selectionKey(props.selectedIds)
}

function applyDraft(): void {
  const draftKey = selectionKey(draftIds.value)
  if (draftKey === draftBaseKey) return
  // `commit()` の後の閉じる処理などで、同じ下書き(その後に外した選択を含む)をもう一度送らない。
  draftBaseKey = draftKey
  emit('apply', [...draftIds.value].sort())
}

// `update:modelValue` は「閉じる」のように値を直接変える閉じ方では出ないので、値を監視する。
watch(isOpen, (isNowOpen) => {
  if (isNowOpen) startDraft()
  else applyDraft()
})

// 開いている間に反映済みの選択が変わったとき(メニューの外の「選択を外す」を押すと、選択が変わってから
// メニューが閉じる)は、そちらを正にする。古い下書きで元に戻さない。
watch(
  () => selectionKey(props.selectedIds),
  () => {
    if (isOpen.value) startDraft()
  },
)

function isUnavailable(sourceId: string): boolean {
  return isLimitReached.value && !draftIds.value.has(sourceId)
}

// `disabled` にするとフォーカスできなくなるので、`aria-disabled` にして、切り替わる既定の動きだけを止める。
function blockUnavailable(event: MouseEvent, sourceId: string): void {
  if (isUnavailable(sourceId)) event.preventDefault()
}

function setChecked(sourceId: string, isChecked: boolean): void {
  // クリック以外で値が届いても、上限を超えない。
  if (isChecked && isUnavailable(sourceId)) return
  const nextIds = new Set(draftIds.value)
  if (isChecked) nextIds.add(sourceId)
  else nextIds.delete(sourceId)
  draftIds.value = nextIds
}

function focusButton(): boolean {
  const button = activatorBox.value?.querySelector('button')
  if (props.isDisabled || !button) return false
  button.focus()
  return true
}

function open(): void {
  if (!props.isDisabled) isOpen.value = true
}

// メニューの外を押したときは、閉じる処理が後になり、反映は `watch` でさらに後になる。その前に送信する画面が使う。
// 外側を押した時点で `isOpen` だけが先に下りていることがあるので、開いているかは見ない。
function commit(): void {
  applyDraft()
  isOpen.value = false
}

// VMenu は開いてもフォーカスを中に移さない。
function focusFirstOption(): void {
  optionList.value?.querySelector('input')?.focus()
}

// 外側の余白を押して閉じると、フォーカスが body に落ちる。利用者が他の要素を押したときは奪わない。
function restoreLostFocus(): void {
  if (document.activeElement === document.body) focusButton()
}

// ブラウザの「戻る」「進む」では、下書きを反映せずに閉じる。反映すると、移った先の条件を上書きして履歴を積む。
function discardAndClose(): void {
  startDraft()
  isOpen.value = false
}
onMounted(() => window.addEventListener('popstate', discardAndClose))
onBeforeUnmount(() => window.removeEventListener('popstate', discardAndClose))

defineExpose({ commit, focusButton, open })
</script>

<template>
  <!-- `close-on-back` は使わない: 有効にすると、Vuetify がすべての画面遷移を `setTimeout` 1 回分遅らせる。
       メニューを開いたまま「検索」を押すと、遷移の前にメニューが閉じて、古い条件で反映し、キーワードが失われる。 -->
  <v-menu
    v-model="isOpen"
    :close-on-back="false"
    :close-on-content-click="false"
    retain-focus
    :activator-props="{ 'aria-haspopup': 'dialog' }"
    location="bottom start"
    :offset="4"
    @after-enter="focusFirstOption"
    @after-leave="restoreLostFocus"
  >
    <template #activator="{ props: activatorProps }">
      <span ref="activatorBox" class="source-menu__activator">
        <v-btn
          v-bind="activatorProps"
          variant="outlined"
          size="small"
          :disabled="isDisabled"
          :aria-describedby="describedBy"
          :append-icon="isOpen ? mdiChevronUp : mdiChevronDown"
        >
          データソースを選ぶ
        </v-btn>
      </span>
    </template>

    <v-card
      class="source-menu"
      rounded="md"
      role="dialog"
      :aria-labelledby="titleId"
      data-testid="q1-source-menu"
    >
      <div class="source-menu__head">
        <p :id="titleId" class="source-menu__title">データソースを選ぶ</p>
        <p class="source-menu__caption">{{ caption }}</p>
        <p class="source-menu__caption num" role="status">
          {{ draftIds.size }} 件を選択中(最大 {{ MAX_SOURCE_IDS }} 件)
        </p>
      </div>
      <PageAlert v-if="isLimitReached" :id="limitId" type="warning" class="source-menu__limit">
        選べるのは {{ MAX_SOURCE_IDS }} 件までです。ほかを選ぶには、どれかの選択を外してください。
      </PageAlert>
      <div ref="optionList" class="source-menu__list" role="group" :aria-labelledby="titleId">
        <div
          v-for="source in sources"
          :key="source.source_id"
          class="source-menu__option"
          :class="{ 'source-menu__option--unavailable': isUnavailable(source.source_id) }"
          @click.capture="blockUnavailable($event, source.source_id)"
        >
          <v-checkbox
            :model-value="draftIds.has(source.source_id)"
            color="primary"
            hide-details
            :data-testid="`q1-source-option-${source.source_id}`"
            :aria-disabled="isUnavailable(source.source_id) ? 'true' : undefined"
            :aria-describedby="isUnavailable(source.source_id) ? limitId : undefined"
            @update:model-value="setChecked(source.source_id, $event === true)"
          >
            <template #label>
              <span class="source-menu__label">
                <span class="source-menu__name">
                  <span class="source-menu__id">{{ source.source_id }}</span>
                  <StatusTag v-if="source.status === 'deleting'" kind="source" value="deleting" />
                </span>
                <span class="source-menu__count num">
                  {{ formatCount(source.document_count) }} 件
                </span>
                <span v-if="source.description !== null" class="source-menu__description">
                  {{ source.description }}
                </span>
              </span>
            </template>
          </v-checkbox>
        </div>
      </div>
      <div class="source-menu__foot">
        <v-btn variant="text" size="small" @click="draftIds = new Set()">
          データソースの選択を外す
        </v-btn>
        <v-btn variant="outlined" size="small" @click="isOpen = false">閉じる</v-btn>
      </div>
    </v-card>
  </v-menu>
</template>

<style scoped>
.source-menu__activator {
  display: contents;
}
/* Vuetify の `.v-menu > .v-overlay__content > .v-card` の影と角丸を、DS のメニューの値にする。 */
.v-card.source-menu {
  display: flex;
  flex-direction: column;
  width: min(440px, calc(100vw - 32px));
  max-height: 460px;
  min-height: 0;
  overflow: hidden;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 4px;
  box-shadow: var(--q-shadow-menu);
}
.source-menu p {
  margin: 0;
}
.source-menu__head {
  display: grid;
  gap: 2px;
  padding: 12px 16px 8px;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.source-menu__title {
  font-weight: 600;
}
.source-menu__caption {
  font-size: 0.75rem;
  line-height: 1.125rem;
  color: rgb(var(--v-theme-on-surface-variant));
}
.source-menu .source-menu__limit {
  margin: 8px 16px 0;
  padding: 8px 12px;
}
/* 一覧だけがスクロールする。 */
.source-menu__list {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: 4px 0;
}
.source-menu__option {
  padding: 0 12px;
}
/* 行のどこを押しても切り替わるように、ラベルを行の幅いっぱいにする。 */
.source-menu__option :deep(.v-selection-control) {
  align-items: flex-start;
  min-height: 44px;
}
.source-menu__option :deep(.v-selection-control__wrapper) {
  margin-top: 2px;
}
.source-menu__option :deep(.v-label) {
  flex: 1;
  min-width: 0;
  align-self: stretch;
  padding: 10px 4px;
  opacity: 1;
}
.source-menu__label {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 2px 10px;
  width: 100%;
}
.source-menu__name {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 8px;
  min-width: 0;
}
.source-menu__id {
  min-width: 0;
  font-family: var(--font-mono);
  font-size: 0.8125rem;
  line-height: 1.375rem;
  overflow-wrap: anywhere;
}
.source-menu__count {
  font-size: 0.75rem;
  line-height: 1.375rem;
  color: rgb(var(--v-theme-on-surface-variant));
  white-space: nowrap;
}
.source-menu__description {
  grid-column: 1 / -1;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  font-size: 0.75rem;
  line-height: 1.125rem;
  color: rgb(var(--v-theme-on-surface-variant));
  overflow-wrap: anywhere;
  white-space: pre-line;
}
.source-menu__option--unavailable :deep(*) {
  color: rgba(var(--v-theme-on-surface), 0.46);
  cursor: not-allowed;
}
.source-menu__foot {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  padding: 8px 12px 8px 8px;
  border-top: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
</style>
