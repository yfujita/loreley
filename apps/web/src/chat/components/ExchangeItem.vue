<script setup lang="ts">
// やり取り 1 件(CV 4 章)。質問の下の「話者の行」(顔・名前・生成中の段階)は CV 4.7。
import { computed, useTemplateRef } from 'vue'

import AnswerBody from '@/chat/components/AnswerBody.vue'
import BusyLine from '@/chat/components/BusyLine.vue'
import CitationList from '@/chat/components/CitationList.vue'
import ResultNotice from '@/chat/components/ResultNotice.vue'
import { exchangeElementId } from '@/chat/composables/useExchangeScroll'
import type { Exchange } from '@/chat/lib/conversation'
import { exchangeFace } from '@/chat/lib/face'
import { FAILURE_TEXTS, failureNote } from '@/chat/lib/failure'
import {
  CANCELLED_TITLE,
  INCOMPLETE_TITLE,
  NO_CITATION_TITLE,
  NOT_FOUND_TITLE,
  SCOPED_SEARCH_NOTE,
} from '@/chat/lib/outcome'
import {
  mdiAlertCircleOutline,
  mdiAlertOutline,
  mdiMagnify,
  mdiPlus,
  mdiStop,
} from '@/shared/theme/icons'
import MascotImage from '@/shared/ui/MascotImage.vue'

const props = defineProps<{
  exchange: Exchange
  /** 失敗した質問を入力欄に戻した */
  isQuestionRestored: boolean
}>()

const emit = defineEmits<{ newConversation: [] }>()

const PHASE_TEXTS = {
  thinking: '考えています',
  searching: '検索しています',
  reading: '文書を読んでいます',
  writing: '回答を書いています',
} as const

const result = computed(() => (props.exchange.state === 'completed' ? props.exchange.result : null))
const failure = computed(() => {
  if (props.exchange.state !== 'failed') return null
  const { failure } = props.exchange
  return { ...FAILURE_TEXTS[failure], note: failureNote(failure, props.isQuestionRestored) }
})
const hasAnswer = computed(
  () => props.exchange.answer !== '' && result.value?.outcome !== 'not_found',
)

const citationList = useTemplateRef<InstanceType<typeof CitationList>>('citationList')
const headingId = computed(() => `question-${props.exchange.id}`)
</script>

<template>
  <li :id="exchangeElementId(exchange.id)" class="exchange-item">
    <article :aria-labelledby="headingId">
      <h2 :id="headingId" class="exchange-item__question">
        <span class="sr-only">質問: </span>{{ exchange.question }}
      </h2>
      <div class="exchange-item__speaker">
        <MascotImage :kind="exchangeFace(exchange)" class="exchange-item__face" />
        <p class="exchange-item__name">Loreley</p>
        <BusyLine
          v-if="exchange.state === 'generating'"
          class="exchange-item__status"
          :text="PHASE_TEXTS[exchange.phase]"
        />
      </div>
      <div class="exchange-item__answer">
        <ResultNotice
          v-if="result?.outcome === 'no_citation'"
          tone="warning"
          :icon="mdiAlertOutline"
          :title="NO_CITATION_TITLE"
        >
          <p>文書に基づかない内容の可能性があります。</p>
        </ResultNotice>
        <ResultNotice
          v-if="result?.incomplete"
          tone="warning"
          :icon="mdiAlertOutline"
          :title="INCOMPLETE_TITLE"
        >
          <p>検索の一部ができなかったか、途中で打ち切りました。</p>
        </ResultNotice>
        <ResultNotice
          v-if="result?.outcome === 'not_found'"
          tone="neutral"
          :icon="mdiMagnify"
          :title="NOT_FOUND_TITLE"
        >
          <p v-if="exchange.sourceIds.length > 0">{{ SCOPED_SEARCH_NOTE }}。</p>
          <p>言葉を言い換えるか、文書名や用語を入れて質問してください。</p>
          <div v-if="result.queries.length > 0" class="exchange-item__queries">
            <span>検索した語</span>
            <ul aria-label="検索した語">
              <li v-for="query in result.queries" :key="query">{{ query }}</li>
            </ul>
          </div>
        </ResultNotice>
        <AnswerBody
          v-if="hasAnswer"
          :text="exchange.answer"
          :citations="result?.citations ?? []"
          :is-streaming="exchange.state === 'generating'"
          @select-citation="citationList?.focusCitation($event)"
        />
        <CitationList
          v-if="result !== null && result.citations.length > 0"
          ref="citationList"
          class="exchange-item__citations"
          :citations="result.citations"
        />
        <ResultNotice
          v-if="exchange.state === 'cancelled'"
          tone="neutral"
          :icon="mdiStop"
          :title="CANCELLED_TITLE"
        >
          <p>このやり取りは、次の質問に引き継ぎません。</p>
        </ResultNotice>
        <ResultNotice
          v-if="failure !== null"
          tone="error"
          :icon="mdiAlertCircleOutline"
          :title="failure.title"
        >
          <p>{{ failure.action }}</p>
          <p v-if="failure.note !== ''" class="exchange-item__note">{{ failure.note }}</p>
          <v-btn
            v-if="failure.offersNewConversation"
            class="exchange-item__new"
            variant="outlined"
            :prepend-icon="mdiPlus"
            @click="emit('newConversation')"
          >
            新しい会話
          </v-btn>
        </ResultNotice>
      </div>
    </article>
  </li>
</template>

<style scoped>
.exchange-item__question {
  width: fit-content;
  max-width: 85%;
  margin: 0 0 0 auto;
  padding: 12px 16px;
  border-radius: 8px;
  background: rgb(var(--v-theme-surface-variant));
  font-size: 1rem;
  line-height: 1.625rem;
  font-weight: 600;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
/* 高さは顔と同じ。生成が終わって状態の行が消えても、下の内容が動かない。 */
.exchange-item__speaker {
  display: flex;
  align-items: center;
  min-height: 56px;
  margin-top: 16px;
}
.exchange-item__face {
  flex: none;
  width: 56px;
  height: 56px;
  margin-right: 10px;
}
.exchange-item__name {
  flex: none;
  margin: 0;
  line-height: 1.25rem;
  font-weight: 600;
}
.exchange-item__status {
  min-width: 0;
  margin-left: 12px;
}
.exchange-item__answer {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 16px;
  padding-top: 8px;
}
.exchange-item__citations {
  margin-top: 4px;
}
.exchange-item__queries {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 8px;
}
.exchange-item__queries ul {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  min-width: 0;
  margin: 0;
  padding: 0;
  list-style: none;
}
.exchange-item__queries li {
  padding: 2px 8px;
  border: 1px solid rgba(var(--v-border-color), 0.4);
  border-radius: 4px;
  background: rgb(var(--v-theme-surface));
  font-size: 0.75rem;
  overflow-wrap: anywhere;
}
p.exchange-item__note {
  margin-top: 4px;
  font-size: 0.75rem;
  line-height: 1.125rem;
}
.exchange-item__new {
  margin-top: 8px;
}
@media (max-width: 599px) {
  .exchange-item__question {
    max-width: 92%;
    padding: 10px 12px;
  }
}
</style>
