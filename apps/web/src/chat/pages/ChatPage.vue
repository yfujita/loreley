<script setup lang="ts">
// Chat View の唯一の画面。状態と操作を部品につなぐ(CF 4 章、CV 5・6 章)。
import { computed, nextTick, onMounted, onUnmounted, ref, useTemplateRef, watch } from 'vue'

import BusyLine from '@/chat/components/BusyLine.vue'
import ChatShell from '@/chat/components/ChatShell.vue'
import ConversationSources from '@/chat/components/ConversationSources.vue'
import DisabledState from '@/chat/components/DisabledState.vue'
import DisclosureNote from '@/chat/components/DisclosureNote.vue'
import ExchangeItem from '@/chat/components/ExchangeItem.vue'
import QuestionForm from '@/chat/components/QuestionForm.vue'
import UnavailableState from '@/chat/components/UnavailableState.vue'
import { useChatStatus } from '@/chat/composables/useChatStatus'
import { useConversation } from '@/chat/composables/useConversation'
import { scrollToExchange } from '@/chat/composables/useExchangeScroll'
import { useSourceScope } from '@/chat/composables/useSourceScope'
import type { Exchange } from '@/chat/lib/conversation'
import { CHAT_FACES } from '@/chat/lib/face'
import { settledAnnouncement } from '@/chat/lib/outcome'
import { describeScope } from '@/chat/lib/sourceScope'
import { confirmTabUser } from '@/shared/api/currentUser'
import { useIsGuestTab } from '@/shared/api/tabUser'
import { hasSourceRow, listedSources, noSourcesAdvice } from '@/shared/lib/sourceFilter'
import { preloadMascots } from '@/shared/ui/MascotImage.vue'
import SourceFilter from '@/shared/ui/SourceFilter.vue'

const DISCLOSURE_ID = 'chat-disclosure'
const SCOPE_ID = 'chat-source-scope'
const SOURCES_CHOOSABLE_ANNOUNCEMENT = '新しい会話を始めました。データソースを選べます'

const draft = ref('')
const restoredExchangeId = ref<number | null>(null)
/** 画面で 1 つの読み上げ(`role="status"`)の文。開始と終了だけを知らせる。 */
const announcement = ref('')

const isGuest = useIsGuestTab()
const chatStatus = useChatStatus(() => conversation.exchanges.value.length > 0)
const sourceScope = useSourceScope()
const conversation = useConversation({
  destination: () => chatStatus.destination.value,
  sourceIds: () => sourceScope.selectedIds.value,
  reloadStatus: chatStatus.reload,
  confirmUser: confirmTabUser,
  markDisabled: chatStatus.markDisabled,
  // 読み直しは失敗の直後に終わることがあるので、失敗の文を消さずに続ける。
  onDestinationChanged: () =>
    (announcement.value = [announcement.value, '送り先が変わりました'].filter(Boolean).join('。')),
  onSettled: handleSettled,
})

const form = useTemplateRef<InstanceType<typeof QuestionForm>>('form')
const disabledState = useTemplateRef<InstanceType<typeof DisabledState>>('disabledState')
const unavailableState = useTemplateRef<InstanceType<typeof UnavailableState>>('unavailableState')
const disabledNotice = useTemplateRef<HTMLParagraphElement>('disabledNotice')
const sourceFilter = useTemplateRef<InstanceType<typeof SourceFilter>>('sourceFilter')

const hasExchanges = computed(() => conversation.exchanges.value.length > 0)
// 生成中に「無効」と分かっても、その回答が終わるまでは入力欄を残す(「中止」の操作を消さないため)。
const isDisabled = computed(
  () => chatStatus.availability.value === 'disabled' && !conversation.isGenerating.value,
)
const isComposerShown = computed(() => {
  if (hasExchanges.value) return !isDisabled.value
  return chatStatus.availability.value === 'enabled'
})
const isSourceRowShown = computed(() =>
  hasSourceRow(sourceScope.listState.value, sourceScope.selectedIds.value),
)
const questionDescribedBy = computed(() =>
  isSourceRowShown.value ? `${SCOPE_ID} ${DISCLOSURE_ID}` : DISCLOSURE_ID,
)

// 無効・利用不可の間は、一覧を読まない。
watch(
  () => chatStatus.availability.value,
  (availability) => {
    if (availability === 'enabled') sourceScope.loadOnce()
  },
)

// 会話の途中で入力欄がなくなったときに、フォーカスが `body` に落ちないようにする。
watch(
  isComposerShown,
  (isShown) => {
    if (!isShown && document.activeElement === document.body) disabledNotice.value?.focus()
  },
  { flush: 'post' },
)

/** 絞り込みの行の操作(「データソースを選ぶ」、なければ「再試行」)へ移る。どちらもなければ入力欄へ。 */
function focusSourceOperation(): void {
  if (!sourceFilter.value?.focusOperation()) form.value?.focus()
}

function focusSourceChooser(): void {
  if (sourceFilter.value?.focusMenuButton()) {
    announcement.value = SOURCES_CHOOSABLE_ANNOUNCEMENT
    return
  }
  focusSourceOperation()
}

const hasSourceRetryButton = computed(() => {
  const state = sourceScope.listState.value
  return state.status === 'error' && state.error.isRetryable
})
const hasSourceChoices = computed(() => listedSources(sourceScope.listState.value).length > 0)
// 「再試行」は読み込みが終わると、「データソースを選ぶ」は読み直した一覧が 0 件だと消える。
// 利用者が他の要素に移っていたら、フォーカスは奪わない。
watch(
  [hasSourceRetryButton, hasSourceChoices],
  ([hasRetry, hasChoices], [hadRetry, hadChoices]) => {
    const isChooserGone = hadChoices && !hasChoices
    if (isChooserGone && announcement.value === SOURCES_CHOOSABLE_ANNOUNCEMENT) {
      announcement.value = ''
    }
    const isOperationGone = isChooserGone || (hadRetry && !hasRetry)
    if (isOperationGone && document.activeElement === document.body) focusSourceOperation()
  },
  { flush: 'post' },
)

function selectSources(sourceIds: readonly string[]): void {
  sourceScope.select(sourceIds)
  announcement.value = describeScope(sourceIds)
}

// 押したボタンは選択がなくなると消えるので、残る操作にフォーカスを移す。
async function clearSources(): Promise<void> {
  selectSources([])
  await nextTick()
  focusSourceOperation()
}

/** 画面の状態が変わった後の、最初に操作する場所へ移る。 */
function focusStart(): void {
  const target = form.value ?? disabledState.value ?? unavailableState.value
  target?.focus()
}

// 「再試行」のボタンは、読み込み中の表示に変わると消える。
async function retry(): Promise<void> {
  await chatStatus.load()
  await nextTick()
  // 読み込みを待つ間に利用者が別の場所へ移っていたら、動かさない。
  if (document.activeElement === document.body) focusStart()
}

function handleSettled(exchange: Exchange): void {
  announcement.value = settledAnnouncement(exchange)
  const isUnanswered = exchange.state === 'cancelled' || exchange.state === 'failed'
  // 無効になったら入力欄がなくなるので、戻さない。
  const isInputGone = exchange.state === 'failed' && exchange.failure === 'chat_disabled'
  if (isUnanswered && !isInputGone && draft.value === '') {
    draft.value = exchange.question
    restoredExchangeId.value = exchange.id
  }
}

function submit(): void {
  // メニューを開いたまま送信したときは、付けたチェックを先に反映する(画面と送る範囲をそろえる)。
  sourceFilter.value?.commit()
  const question = draft.value
  draft.value = ''
  restoredExchangeId.value = null
  chatStatus.acknowledgeDestination()
  announcement.value = '回答を作成しています'
  void conversation.send(question)
  const sent = conversation.exchanges.value.at(-1)
  if (sent !== undefined) void scrollToExchange(sent.id)
}

function cancel(): void {
  conversation.cancel()
  form.value?.focus()
}

// 確認は出さない。書きかけの文と、データソースの選択は残す。
async function startNewConversation(focusNext: () => void): Promise<void> {
  conversation.reset()
  restoredExchangeId.value = null
  announcement.value = ''
  chatStatus.acknowledgeDestination()
  const reloaded = chatStatus.reload()
  await nextTick()
  focusNext()
  // 読み直しで有効・無効が入れ替わると、移った先が消える。
  const { outcome } = await reloaded
  if (outcome === 'enabled') sourceScope.reload()
  await nextTick()
  if (document.activeElement === document.body) focusStart()
}

onMounted(() => {
  preloadMascots(Object.values(CHAT_FACES))
  window.addEventListener('pagehide', conversation.cancel)
  void chatStatus.load()
})
onUnmounted(() => window.removeEventListener('pagehide', conversation.cancel))
</script>

<template>
  <ChatShell
    :view="hasExchanges ? 'conversation' : 'idle'"
    :is-hero-shown="!hasExchanges && chatStatus.availability.value === 'enabled'"
    :has-question-input="isComposerShown"
    @new-conversation="startNewConversation(focusStart)"
  >
    <ol v-if="hasExchanges" class="chat-page__exchanges">
      <ExchangeItem
        v-for="exchange in conversation.exchanges.value"
        :key="exchange.id"
        :exchange="exchange"
        :is-question-restored="isComposerShown && restoredExchangeId === exchange.id"
        @new-conversation="startNewConversation(focusStart)"
      />
    </ol>
    <div
      v-else-if="chatStatus.availability.value === 'loading'"
      class="chat-page__loading"
      aria-busy="true"
    >
      <BusyLine text="読み込んでいます" />
      <span class="skeleton-line chat-page__loading-field" />
    </div>
    <UnavailableState
      v-else-if="chatStatus.availability.value === 'unavailable'"
      ref="unavailableState"
      @retry="retry"
    />
    <DisabledState v-else-if="chatStatus.availability.value === 'disabled'" ref="disabledState" />

    <template #composer>
      <template v-if="isComposerShown && chatStatus.destination.value !== null">
        <QuestionForm
          ref="form"
          v-model="draft"
          :is-generating="conversation.isGenerating.value"
          :described-by="questionDescribedBy"
          @submit="submit"
          @cancel="cancel"
        />
        <span v-if="isSourceRowShown" :id="SCOPE_ID" class="sr-only">
          {{ describeScope(sourceScope.selectedIds.value) }}。
        </span>
        <p v-if="!isSourceRowShown" class="chat-page__no-sources">
          閲覧できるデータソースがありません。{{ noSourcesAdvice(isGuest) }}
        </p>
        <!-- 選択は会話を始める前だけ変えられる(前の対象で得た内容が、次の回答に混ざらないように)。 -->
        <ConversationSources
          v-if="hasExchanges"
          class="chat-page__sources"
          :selected-ids="sourceScope.selectedIds.value"
          :list-state="sourceScope.listState.value"
          :unlisted-ids="sourceScope.unlistedIds.value"
          :is-generating="conversation.isGenerating.value"
          @change="startNewConversation(focusSourceChooser)"
        />
        <SourceFilter
          v-else
          ref="sourceFilter"
          class="chat-page__sources chat-page__source-filter"
          :selected-ids="sourceScope.selectedIds.value"
          :list-state="sourceScope.listState.value"
          menu-caption="複数選べます。閉じると反映します。会話の途中では変えられません。"
          :failure-scope-texts="{
            unselected: 'すべてのデータソースを対象に回答します。',
            selected: '選んだデータソースだけを対象に回答します。',
          }"
          :unlisted-ids="sourceScope.unlistedIds.value"
          unlisted-note="一覧にないデータソースも、対象に含めたままです。外すには「データソースの選択を外す」を押して、選び直してください。"
          @apply="selectSources"
          @clear="clearSources"
          @retry="sourceScope.retry()"
        />
        <DisclosureNote
          :id="DISCLOSURE_ID"
          :llm-host="chatStatus.destination.value.llmHost"
          :llm-model="chatStatus.destination.value.llmModel"
          :is-destination-changed="chatStatus.isDestinationChanged.value"
        />
      </template>
      <p v-else-if="hasExchanges" ref="disabledNotice" class="chat-page__disabled" tabindex="-1">
        チャットは無効になっています。管理者が設定で有効にすると使えます。
      </p>
    </template>
  </ChatShell>
  <p class="sr-only" role="status">{{ announcement }}</p>
</template>

<style scoped>
.chat-page__exchanges {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 40px;
  width: 100%;
  padding: 24px 0 32px;
  list-style: none;
}
/* 最後の質問を、上部バーの下まで寄せられるようにする(CV 4.2)。 */
.chat-page__exchanges > :deep(li:last-child) {
  min-height: calc(100dvh - var(--q-bar-h) - var(--q-dock-h, 0px) - 56px);
}
.chat-page__loading {
  display: grid;
  gap: 12px;
  padding-block: 48px;
}
.chat-page__loading-field {
  height: 56px;
  border-radius: 28px;
}
.chat-page__sources {
  /* 「一覧にありません」の印が、隣のタグのものに見えないようにする。 */
  --q-chosen-column-gap: 16px;
  margin: 8px 8px 0;
}
/* 多く選んでも、外部送信の説明が画面の外へ押し出されないようにする。 */
.chat-page__source-filter {
  --q-chosen-max-h: 128px;
}
.chat-page__no-sources {
  margin: 8px 8px 0;
  font-size: 0.75rem;
  color: rgb(var(--v-theme-on-surface-variant));
}
.chat-page__disabled {
  margin: 0;
  color: rgb(var(--v-theme-on-surface-variant));
  text-align: center;
}
@media (max-width: 599px) {
  .chat-page__sources {
    margin-inline: 4px;
  }
}
</style>
