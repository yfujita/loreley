<script setup lang="ts">
// 件数つきタブ(DS 4.14。X1): `VTabs` のタブ名の横に、そのタブの一覧の総件数を数字ボックスで添える。
// 件数が 0 でも「0」を出す。取得できないタブは「—」(視覚的に隠した「件数を取得できません」)、読み込み中はスケルトン。
// `count` を省略したタブは数字ボックスを出さない(件数のないタブ。O1 の「クラスタ状態」「リクエスト送信」。見た目は DS 4.14 のまま)。
// 選択は矢印キーでの移動と同時に行う(自動選択。documents 5 章)。`VTabs` は矢印キーで移動するだけで選択はしないので、
// キーボードによるフォーカス(`:focus-visible`)で選択する。マウスで押したときは、押した操作(click)だけで選択する(二重に通知しない)。
// タブの対のパネル(`role="tabpanel"`)は画面が置く。`aria-controls` は `${idPrefix}-panel`、タブの id は `${idPrefix}-tab-${id}`。
import { formatCount } from '@/shared/lib/number'

import { tabId, tabPanelId, type CountTabItem } from './countTabs'

defineProps<{
  items: readonly CountTabItem[]
  /** タブのまとまりの名前(`role="tablist"` の `aria-label`) */
  label: string
  /** タブ・パネルの id の接頭辞(画面で一意にする) */
  idPrefix: string
}>()

const selectedId = defineModel<string>({ required: true })

function select(id: string): void {
  if (id !== selectedId.value) selectedId.value = id
}

function selectByKeyboardFocus(event: FocusEvent, id: string): void {
  if (event.target instanceof HTMLElement && event.target.matches(':focus-visible')) select(id)
}
</script>

<template>
  <v-tabs
    class="count-tabs"
    :model-value="selectedId"
    :aria-label="label"
    show-arrows
    height="48"
    color="primary"
    slider-color="primary"
    @update:model-value="select(String($event))"
  >
    <v-tab
      v-for="item in items"
      :id="tabId(idPrefix, item.id)"
      :key="item.id"
      :value="item.id"
      :aria-controls="tabPanelId(idPrefix)"
      class="count-tabs__tab"
      @focus="selectByKeyboardFocus($event, item.id)"
    >
      {{ item.label }}
      <span
        v-if="item.count !== undefined"
        class="count-tabs__count"
        :class="{ 'count-tabs__count--loading skeleton-line': item.count.kind === 'loading' }"
      >
        <template v-if="item.count.kind === 'value'">{{ formatCount(item.count.value) }}</template>
        <template v-else-if="item.count.kind === 'unavailable'"
          >—<span class="sr-only">件数を取得できません</span></template
        >
        <span v-else class="sr-only">件数を読み込み中</span>
      </span>
    </v-tab>
  </v-tabs>
</template>

<style scoped>
.count-tabs {
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
/* タブの余白は 16px。840〜1144px だけ 10px(DS 4.14。サイドバーが常時表示される幅で、4 つを収める) */
.count-tabs :deep(.v-tab) {
  padding: 0 16px;
  font-size: 0.875rem;
  font-weight: 400;
  letter-spacing: normal;
  text-transform: none;
  color: rgb(var(--v-theme-on-surface-variant));
}
@media (min-width: 840px) and (max-width: 1144px) {
  .count-tabs :deep(.v-tab) {
    padding: 0 10px;
  }
}
/* 選択中は、文字が primary・太字(600)・下に 3px の線(色・太さ・線の 3 つで示す) */
.count-tabs :deep(.v-tab--selected) {
  font-weight: 600;
  color: rgb(var(--v-theme-primary));
}
.count-tabs :deep(.v-tab__slider) {
  height: 3px;
}
.count-tabs__count {
  display: inline-block;
  margin-inline-start: 8px;
  min-width: 24px;
  height: 20px;
  padding: 0 6px;
  border-radius: 4px;
  background: rgb(var(--v-theme-secondary-container));
  color: rgb(var(--v-theme-on-secondary-container));
  font-size: 0.75rem;
  font-weight: 600;
  line-height: 20px;
  text-align: center;
  font-variant-numeric: tabular-nums;
}
.count-tabs :deep(.v-tab--selected) .count-tabs__count {
  background: rgb(var(--v-theme-primary-container));
  color: rgb(var(--v-theme-on-primary-container));
}
/* 読み込み中は、スケルトン(`skeleton-line`。動きは global.css)の見た目で、数字ボックスと同じ大きさ。
   選択中の数字ボックスの背景(詳細度が高い)を、スケルトンの背景で上書きするため、クラスを重ねる */
.count-tabs .count-tabs__count.count-tabs__count--loading {
  width: 24px;
  background: linear-gradient(
    90deg,
    rgb(var(--v-theme-surface-variant)) 25%,
    rgb(var(--v-theme-background)) 40%,
    rgb(var(--v-theme-surface-variant)) 60%
  );
  background-size: 300% 100%;
}
</style>
