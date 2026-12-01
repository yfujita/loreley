<script setup lang="ts">
// S2 の見出しの右(操作ボタン群の先頭)の「最終更新 日時」+「更新」(sources 1.2・1.10。#33)。
// - 日時は S2 の詳細を最後に取得できた時刻。再取得に失敗している間(`isStale`)は「最終更新(成功)」にして、前回の成功の時刻だと示す。
// - 「更新」は取得中も無効にせず、文言もスピナーも変えない(進行は上端の進行バー。DS 4.5)。二重の取得は呼び出し側が防ぐ。
// - 日時には `aria-live` を付けない(自動で変わる値を読み上げさせない。DS 8)。「更新」を押した結果だけ、常設の `role="status"` に出す
//   (出現と同時の通知は読み上げが落ちるので、領域は常に DOM に置いて、内容だけ変える)。
import { mdiRefresh } from '@/shared/theme/icons'
import TimeText from '@/shared/ui/TimeText.vue'

defineProps<{
  /** 最後に取得できた時刻(ミリ秒)。まだ取得できていないとき null(日時を出さない) */
  updatedAt: number | null
  /** 再取得に失敗していて、前回のデータを出しているとき */
  isStale: boolean
  /** 「更新」を押した結果の通知文。通知がないとき空文字 */
  announcement: string
}>()

const emit = defineEmits<{ refresh: [] }>()
</script>

<template>
  <div class="source-refresh">
    <span
      v-if="updatedAt !== null"
      class="source-refresh__stamp text-caption-sm text-on-surface-variant"
    >
      {{ isStale ? '最終更新(成功)' : '最終更新' }}
      <TimeText :value="updatedAt" with-seconds data-testid="s2-updated-at" />
    </span>
    <v-btn variant="outlined" :prepend-icon="mdiRefresh" @click="emit('refresh')">更新</v-btn>
    <p class="sr-only" role="status">{{ announcement }}</p>
  </div>
</template>

<style scoped>
.source-refresh {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
/* 600px 未満は、群の中で「最終更新+更新」が 1 行目、続く「編集」「クロール起動」「⋮」が 2 行目になる(sources 1.10。375px で 2 行)。
   44px のボタンでは、幅が足りても 1 行目に「編集」が入り込み、行の分かれ方が幅ごとに変わるため */
@media (max-width: 599px) {
  .source-refresh {
    flex-basis: 100%;
  }
}
/* 日時は折り返さない。幅が足りないときは、群の中で「更新」が下の行へ回る(320px) */
.source-refresh__stamp {
  white-space: nowrap;
}
</style>
