<script setup lang="ts">
// 結果 1 件(UI 5.6、UI v0.2 5.6.1)。タイトルは、開ける `url` のときだけ原文へのリンクにする。
import { computed, useId } from 'vue'

import type { DocumentSearchItem } from '@/search/api'
import ResultSummary from '@/search/components/ResultSummary.vue'
import SourceTag from '@/search/components/SourceTag.vue'
import { toLinkHref } from '@/search/lib/externalLink'
import { splitLastGrapheme } from '@/search/lib/text'
import { mdiFileSearchOutline, mdiOpenInNew } from '@/shared/theme/icons'
import StatusTag from '@/shared/ui/StatusTag.vue'
import TimeText from '@/shared/ui/TimeText.vue'

const props = defineProps<{
  item: DocumentSearchItem
  /** 結果を取得中 */
  isBusy: boolean
}>()

const emit = defineEmits<{
  /** `trigger` は、プレビューを閉じたときにフォーカスを戻すボタン */
  preview: [item: DocumentSearchItem, trigger: HTMLElement]
}>()

const SCORE_FORMAT = new Intl.NumberFormat('ja-JP', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

const titleId = useId()

const displayTitle = computed(() => (props.item.title === '' ? '(タイトルなし)' : props.item.title))
const href = computed(() => toLinkHref(props.item.url))
// リンクの新しいタブの印が、1 つだけ次の行に送られないようにする。
const titleParts = computed(() => splitLastGrapheme(displayTitle.value))
const score = computed(() =>
  props.item.score === null ? null : SCORE_FORMAT.format(props.item.score),
)
const locations = computed(() =>
  [props.item.url, props.item.path].filter((location) => location !== null),
)
const isExtractFailed = computed(() => props.item.index_status === 'extract_failed')
const hasLedger = computed(
  () => isExtractFailed.value || props.item.digest.length > 0 || props.item.summary !== null,
)

function openPreview(event: MouseEvent): void {
  emit('preview', props.item, event.currentTarget as HTMLElement)
}
</script>

<template>
  <article
    class="result-row"
    :aria-labelledby="titleId"
    :data-testid="`q1-row-${item.document_id}`"
  >
    <div class="result-row__head">
      <h3 class="result-row__title" :class="{ 'result-row__title--none': item.title === '' }">
        <!-- 記事の名前(`titleId`)はタイトルの文字だけにし、「(別タブで開く)」はリンクの名前にだけ入れる。 -->
        <a
          v-if="href !== null"
          class="result-row__link"
          :href="href"
          target="_blank"
          rel="noopener noreferrer"
          ><span :id="titleId"
            >{{ titleParts.head
            }}<span class="result-row__nowrap"
              >{{ titleParts.last
              }}<v-icon class="result-row__external" :icon="mdiOpenInNew" size="14" /></span></span
          ><span class="sr-only">(別タブで開く)</span></a
        >
        <span v-else :id="titleId">{{ displayTitle }}</span>
      </h3>
      <p v-if="score !== null" class="result-row__score">
        スコア <b class="result-row__score-value num">{{ score }}</b>
      </p>
    </div>

    <div class="result-row__meta">
      <span class="sr-only">出典:</span>
      <SourceTag :source-id="item.source_id" />
      <!-- 所在はリンクにしない(原文へのリンクはタイトルだけ)。 -->
      <span v-if="locations.length > 0" class="result-row__location">
        <span v-for="(location, index) in locations" :key="index">{{ location }}</span>
      </span>
      <span v-if="item.source_updated_at !== null" class="result-row__updated">
        更新 <TimeText :value="item.source_updated_at" />
      </span>
    </div>

    <dl v-if="hasLedger" class="result-row__ledger">
      <template v-if="isExtractFailed">
        <dt>本文</dt>
        <dd class="result-row__failed">
          <StatusTag kind="document" value="extract_failed" />
          <span class="result-row__failed-note">関連箇所・要約・本文プレビューはありません。</span>
        </dd>
      </template>
      <template v-else>
        <template v-if="item.digest.length > 0">
          <dt>関連箇所</dt>
          <dd>
            <ul class="result-row__fragments">
              <li v-for="(fragment, index) in item.digest" :key="index">{{ fragment }}</li>
            </ul>
          </dd>
        </template>
        <template v-if="item.summary !== null">
          <dt>要約</dt>
          <dd><ResultSummary :summary="item.summary" :is-busy="isBusy" /></dd>
        </template>
      </template>
    </dl>

    <div v-if="!isExtractFailed" class="result-row__actions">
      <v-btn
        variant="outlined"
        size="small"
        :prepend-icon="mdiFileSearchOutline"
        @click="openPreview"
      >
        本文をプレビュー<span class="sr-only">({{ displayTitle }})</span>
      </v-btn>
    </div>
  </article>
</template>

<style scoped>
.result-row p,
.result-row h3,
.result-row dd,
.result-row ul {
  margin: 0;
}

.result-row__head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px 16px;
}
.result-row__title {
  flex: 1 1 280px;
  min-width: 0;
  font-size: 1rem;
  line-height: 1.5rem;
  font-weight: 600;
  overflow-wrap: anywhere;
  text-wrap: balance;
  word-break: auto-phrase;
  color: var(--q-title);
}
.result-row__title--none {
  color: rgb(var(--v-theme-on-surface-variant));
}
/* リンクでないタイトルと同じ色にし、訪問済みでも変えない。下線はホバーのときだけ。 */
.result-row__link,
.result-row__link:visited {
  color: var(--q-title);
  text-decoration: none;
  border-radius: 2px;
}
.result-row__link:hover {
  text-decoration: underline;
  text-decoration-thickness: 1px;
  text-underline-offset: 3px;
}
.result-row__nowrap {
  white-space: nowrap;
}
.result-row__external {
  margin-left: 4px;
  vertical-align: -1px;
}
.result-row__score {
  margin-left: auto !important;
  white-space: nowrap;
  font-size: 0.75rem;
  line-height: 1.125rem;
  color: rgb(var(--v-theme-on-surface-variant));
}
.result-row__score-value {
  margin-left: 2px;
  font-size: 0.8125rem;
  font-weight: 600;
  color: rgb(var(--v-theme-on-surface));
}

.result-row__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
  margin-top: 6px;
}
.result-row__location {
  display: grid;
  flex: 1 1 240px;
  min-width: 0;
  font-family: var(--font-mono);
  font-size: 0.8125rem;
  line-height: 1.375rem;
  color: rgb(var(--v-theme-on-surface-variant));
  overflow-wrap: anywhere;
}
.result-row__updated {
  white-space: nowrap;
  font-size: 0.75rem;
  line-height: 1.125rem;
  color: rgb(var(--v-theme-on-surface-variant));
}

.result-row__ledger {
  display: grid;
  grid-template-columns: 88px minmax(0, 1fr);
  gap: 10px 16px;
  margin: 14px 0 0;
}
.result-row__ledger dt {
  font-size: 0.75rem;
  line-height: 1.375rem;
  font-weight: 600;
  color: rgb(var(--v-theme-on-surface-variant));
}
.result-row__ledger dd {
  min-width: 0;
  overflow-wrap: anywhere;
}
.result-row__fragments {
  display: grid;
  gap: 8px;
  max-width: 72ch;
  padding: 0;
  list-style: none;
}
.result-row__fragments li {
  padding-left: 12px;
  border-left: 2px solid rgba(var(--v-theme-primary), 0.45);
}
.result-row__failed {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 10px;
}
.result-row__failed-note {
  font-size: 0.75rem;
  line-height: 1.125rem;
  color: rgb(var(--v-theme-on-surface-variant));
}

.result-row__actions {
  margin-top: 14px;
  /* 台帳の内容の列(88px + 間 16px)にそろえる。 */
  padding-left: 104px;
}

@media (max-width: 599px) {
  .result-row__title {
    flex-basis: 100%;
  }
  .result-row__score {
    margin-left: 0 !important;
  }
  .result-row__ledger {
    grid-template-columns: minmax(0, 1fr);
    gap: 2px;
  }
  .result-row__ledger dd {
    margin-bottom: 10px;
  }
  .result-row__ledger dd:last-child {
    margin-bottom: 0;
  }
  .result-row__actions {
    margin-top: 12px;
    padding-left: 0;
  }
}
</style>
