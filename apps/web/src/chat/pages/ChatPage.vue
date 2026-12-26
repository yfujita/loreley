<script setup lang="ts">
// Chat View の唯一の画面。状態と操作を部品につなぐ(CF 4 章、CV 5・6 章)。
import { computed, nextTick, onMounted, onUnmounted, ref, useTemplateRef, watch } from 'vue'

import BusyLine from '@/chat/components/BusyLine.vue'
import ChatShell from '@/chat/components/ChatShell.vue'
import DisabledState from '@/chat/components/DisabledState.vue'
import DisclosureNote from '@/chat/components/DisclosureNote.vue'
import ExchangeItem from '@/chat/components/ExchangeItem.vue'
import QuestionForm from '@/chat/components/QuestionForm.vue'
import UnavailableState from '@/chat/components/UnavailableState.vue'
import { useChatStatus } from '@/chat/composables/useChatStatus'
import { useConversation } from '@/chat/composables/useConversation'
import { scrollToExchange } from '@/chat/composables/useExchangeScroll'
import type { Exchange } from '@/chat/lib/conversation'
import { CHAT_FACES } from '@/chat/lib/face'
import { settledAnnouncement } from '@/chat/lib/outcome'
import { preloadMascots } from '@/shared/ui/MascotImage.vue'

const DISCLOSURE_ID = 'chat-disclosure'

const draft = ref('')
const restoredExchangeId = ref<number | null>(null)
/** 画面で 1 つの読み上げ(`role="status"`)の文。開始と終了だけを知らせる。 */
const announcement = ref('')

const chatStatus = useChatStatus(() => conversation.exchanges.value.length > 0)
const conversation = useConversation({
  destination: () => chatStatus.destination.value,
  reloadStatus: chatStatus.reload,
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

const hasExchanges = computed(() => conversation.exchanges.value.length > 0)
// 生成中に「無効」と分かっても、その回答が終わるまでは入力欄を残す(「中止」の操作を消さないため)。
const isDisabled = computed(
  () => chatStatus.availability.value === 'disabled' && !conversation.isGenerating.value,
)
const isComposerShown = computed(() => {
  if (hasExchanges.value) return !isDisabled.value
  return chatStatus.availability.value === 'enabled'
})

// 会話の途中で入力欄がなくなったときに、フォーカスが `body` に落ちないようにする。
watch(
  isComposerShown,
  (isShown) => {
    if (!isShown && document.activeElement === document.body) disabledNotice.value?.focus()
  },
  { flush: 'post' },
)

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

// 確認は出さない。書きかけの文は残す。
async function startNewConversation(): Promise<void> {
  conversation.reset()
  restoredExchangeId.value = null
  announcement.value = ''
  chatStatus.acknowledgeDestination()
  const reloaded = chatStatus.reload()
  await nextTick()
  focusStart()
  // 読み直しで有効・無効が入れ替わると、移った先が消える。
  await reloaded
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
    @new-conversation="startNewConversation"
  >
    <ol v-if="hasExchanges" class="chat-page__exchanges">
      <ExchangeItem
        v-for="exchange in conversation.exchanges.value"
        :key="exchange.id"
        :exchange="exchange"
        :is-question-restored="isComposerShown && restoredExchangeId === exchange.id"
        @new-conversation="startNewConversation"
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
          :described-by="DISCLOSURE_ID"
          @submit="submit"
          @cancel="cancel"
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
.chat-page__disabled {
  margin: 0;
  color: rgb(var(--v-theme-on-surface-variant));
  text-align: center;
}
</style>
