<script setup lang="ts">
// Chat View の画面の形(CV 2 章)。`idle` と `conversation` は `data-view` と CSS だけで切り替える。
// 入力欄の置き場(`composer`)の要素を作り直すと、フォーカスが外れる。
import { useTemplateRef } from 'vue'

import { DOCK_ELEMENT_ID, useDockHeight } from '@/chat/composables/useExchangeScroll'
import { mdiMagnify, mdiOpenInNew, mdiPlus } from '@/shared/theme/icons'
import AppLogo from '@/shared/ui/AppLogo.vue'
import MascotImage from '@/shared/ui/MascotImage.vue'
import UserMenu from '@/shared/ui/UserMenu.vue'

defineProps<{
  view: 'idle' | 'conversation'
  /** 質問を始める前の見出し(顔・ロゴ・`h1`)を出す */
  isHeroShown: boolean
  /** 入力欄がある(会話の途中で無効になると、なくなる) */
  hasQuestionInput: boolean
}>()

const emit = defineEmits<{ newConversation: [] }>()

const dock = useTemplateRef<HTMLElement>('dock')
useDockHeight(() => dock.value)

function focusQuestion(): void {
  document.getElementById('chat-question')?.focus()
}
</script>

<template>
  <div class="chat-shell" :data-view="view">
    <a
      v-if="view === 'conversation' && hasQuestionInput"
      class="chat-shell__skip"
      href="#chat-question"
      @click.prevent="focusQuestion"
    >
      入力欄へ移動
    </a>
    <header class="chat-shell__bar">
      <AppLogo
        v-if="view === 'conversation'"
        class="chat-shell__logo"
        label="チャット"
        size="bar"
      />
      <!-- 会話中に同じタブで移ると会話が消えるので、別のタブで開く。 -->
      <v-btn
        class="chat-shell__search"
        variant="text"
        href="/search/"
        :target="view === 'conversation' ? '_blank' : undefined"
        :rel="view === 'conversation' ? 'noopener' : undefined"
      >
        <v-icon :icon="mdiMagnify" size="18" start />
        <span class="chat-shell__search-label">文書を検索</span>
        <template v-if="view === 'conversation'">
          <v-icon class="chat-shell__external" :icon="mdiOpenInNew" size="14" end />
          <span class="sr-only">(別タブで開く)</span>
        </template>
      </v-btn>
      <v-btn
        v-if="view === 'conversation'"
        class="chat-shell__new"
        variant="outlined"
        aria-label="新しい会話"
        :prepend-icon="mdiPlus"
        @click="emit('newConversation')"
      >
        新しい会話
      </v-btn>
      <!-- 会話中に同じタブで移ると会話が消えるので、メニューのリンクも別のタブで開く。 -->
      <UserMenu app="chat" :opens-in-new-tab="view === 'conversation'" />
    </header>
    <main class="chat-shell__main">
      <div v-if="isHeroShown" class="chat-shell__hero">
        <MascotImage kind="face-smile" class="chat-shell__face" />
        <AppLogo class="chat-shell__hero-logo" label="チャット" size="hero" />
        <h1 class="chat-shell__title">社内文書に、出典つきで答えます</h1>
      </div>
      <h1 v-else class="sr-only">社内文書に質問する</h1>
      <div class="chat-shell__body">
        <slot />
      </div>
      <div class="chat-shell__dock-slot">
        <div :id="DOCK_ELEMENT_ID" ref="dock" class="chat-shell__dock">
          <div class="chat-shell__column">
            <slot name="composer" />
          </div>
        </div>
      </div>
    </main>
  </div>
</template>

<style scoped>
.chat-shell {
  --q-pad-x: 32px;
  display: flex;
  flex-direction: column;
  min-height: 100dvh;
}
.chat-shell__skip {
  position: absolute;
  left: 8px;
  top: -100px;
  z-index: 3;
  padding: 8px 12px;
  border-radius: 4px;
  background: rgb(var(--v-theme-surface));
  font-weight: 600;
}
.chat-shell__skip:focus {
  top: 8px;
}
.chat-shell__bar {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  height: var(--q-bar-h);
  padding: 0 var(--q-pad-x);
  background: rgb(var(--v-theme-surface));
}
.chat-shell[data-view='conversation'] .chat-shell__bar {
  position: sticky;
  top: 0;
  z-index: 2;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.chat-shell__logo {
  margin-right: auto;
}
.chat-shell__main {
  display: flex;
  flex: 1;
  flex-direction: column;
}
.chat-shell__hero {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-bottom: 24px;
  padding: 32px var(--q-pad-x) 0;
  text-align: center;
}
.chat-shell__face {
  width: 96px;
  height: 96px;
}
.chat-shell__hero-logo {
  margin-top: 8px;
}
.chat-shell__title {
  margin: 16px 0 0;
  font-size: 1rem;
  line-height: 1.5rem;
  font-weight: 600;
  text-wrap: balance;
}
.chat-shell__body,
.chat-shell__dock {
  padding-inline: var(--q-pad-x);
}
.chat-shell__body > :deep(*),
.chat-shell__column {
  max-width: 720px;
  margin-inline: auto;
}
.chat-shell[data-view='conversation'] .chat-shell__body {
  flex: 1;
}
/* 固定する帯がページ上で占める高さは、最後の項目の `min-height` と同じ `--q-dock-h` にする。帯の実際の高さに
   すると、入力欄が縮んでから値が反映されるまでの 1 フレームだけページが短くなり、スクロール位置が切り詰められる。
   その間、帯は下端をそろえたまま、枠の上へはみ出すか、下に寄る。 */
.chat-shell[data-view='conversation'] .chat-shell__dock-slot {
  position: sticky;
  bottom: 0;
  z-index: 2;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  height: var(--q-dock-h, auto);
}
.chat-shell[data-view='conversation'] .chat-shell__dock {
  padding-block: 12px calc(12px + env(safe-area-inset-bottom));
  border-top: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  background: rgb(var(--v-theme-surface));
}
.chat-shell[data-view='idle'] .chat-shell__dock {
  padding-bottom: 40px;
}

@media (max-width: 1144px) {
  .chat-shell {
    --q-pad-x: 24px;
  }
}
@media (max-width: 839px) {
  .chat-shell {
    --q-pad-x: 16px;
  }
}
@media (max-width: 599px) {
  .chat-shell[data-view='conversation'] .chat-shell__search {
    min-width: 44px;
    padding-inline: 0;
  }
  .chat-shell[data-view='conversation'] .chat-shell__search-label {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
    white-space: nowrap;
  }
  .chat-shell[data-view='conversation'] .chat-shell__search :deep(.v-icon--start) {
    margin: 0;
  }
  .chat-shell__external {
    display: none;
  }
}
/* 狭い幅でも、ロゴ・検索・「新しい会話」・利用者メニューを左右 16px の中に収める。基準幅の 375px は、
   間隔を詰めるだけで副題を残し(CV 2.1・7 章)、それより狭いときに隠す。間隔を詰める幅は、字形の幅が OS で
   違う分の余裕を見て 400px まで(381px は Linux の字形で左にはみ出した)。 */
@media (max-width: 400px) {
  .chat-shell[data-view='conversation'] .chat-shell__bar {
    gap: 4px;
  }
  .chat-shell__logo {
    gap: 6px;
  }
}
/* 利用者メニューと 1 段に並べるため、「新しい会話」は + だけにする(名前は aria-label)。 */
@media (max-width: 479px) {
  .chat-shell__new {
    width: 44px;
    min-width: 44px;
    height: 44px;
    padding: 0;
  }
  .chat-shell__new :deep(.v-btn__prepend) {
    margin: 0;
  }
  .chat-shell__new :deep(.v-btn__content) {
    display: none;
  }
}
@media (max-width: 372px) {
  .chat-shell__logo :deep(.app-logo__sub) {
    display: none;
  }
}
/* 高さがないと、固定した上部バーと入力欄で本文が隠れる(200% 拡大)。 */
@media (max-height: 479px) {
  .chat-shell[data-view='conversation'] .chat-shell__bar,
  .chat-shell[data-view='conversation'] .chat-shell__dock-slot {
    position: static;
  }
  /* 固定しないので、下端ではなく上端をそろえる(下端のままだと、行を増減するたびに 1 フレームだけ逆向きに動く)。 */
  .chat-shell[data-view='conversation'] .chat-shell__dock-slot {
    justify-content: flex-start;
  }
}
</style>

<style>
:root {
  --q-bar-h: 72px;
}
/* 固定した上部バーと入力欄に、フォーカス先や寄せた質問が隠れないようにする(WCAG 2.4.11)。 */
html:has(.chat-shell[data-view='conversation']) {
  scroll-padding-top: var(--q-bar-h);
}
/* 入力欄の中にフォーカスがある間は、下を空けない。固定した入力欄は `scroll-padding-bottom` の範囲から出られず、
   ブラウザが文字を打つたびにカーソルを出そうとして、ページを下へ動かす。 */
html:has(.chat-shell[data-view='conversation']):not(:has(.chat-shell__dock:focus-within)) {
  scroll-padding-bottom: var(--q-dock-h, 0px);
}
@media (max-width: 599px) {
  :root {
    --q-bar-h: 56px;
  }
}
@media (max-height: 479px) {
  html:has(.chat-shell[data-view='conversation']) {
    /* 上の `:not(:has())` の指定は詳細度が高いので、`!important` で打ち消す。 */
    scroll-padding-block: 0 !important;
  }
}
</style>
