<script setup lang="ts">
// Search View の画面の形(SFE v0.2 4.3、UI v0.2 4 章)。`header`(ロゴ・キャラクター・検索)と `main`。
// 未入力と検索後は `data-view` と CSS だけで切り替える。要素を作り直すと、入力欄のフォーカスが外れる。
// 中に置く部品は画面の形を知らないので、形と幅で変わる値は CSS のカスタムプロパティで渡す。
import type { SearchView } from '@/search/lib/searchParams'
import AppLogo from '@/shared/ui/AppLogo.vue'
import MascotImage from '@/shared/ui/MascotImage.vue'

defineProps<{
  view: SearchView
  isMascotShown: boolean
}>()
</script>

<template>
  <div class="search-shell" :data-view="view">
    <header class="search-shell__header">
      <!-- 検索後のロゴは、検索のトップ(未入力の画面)へのリンク。 -->
      <AppLogo
        class="search-shell__logo"
        label="検索"
        :size="view === 'idle' ? 'hero' : 'bar'"
        :href="view === 'results' ? '/search/' : undefined"
      />
      <!-- 後から現れても他の要素が動かないように、流れの外に置く(Tab の順はロゴの次、検索欄の前)。 -->
      <div class="search-shell__actions">
        <div v-if="$slots['chat-link']" class="search-shell__chat-link">
          <slot name="chat-link" />
        </div>
        <div class="search-shell__user-menu">
          <slot name="user-menu" />
        </div>
      </div>
      <div class="search-shell__search">
        <MascotImage v-if="isMascotShown" kind="jump" class="search-shell__mascot" />
        <slot name="search" />
      </div>
    </header>
    <main class="search-shell__main">
      <h1 class="sr-only">文書を検索</h1>
      <div class="search-shell__column">
        <slot />
      </div>
    </main>
  </div>
</template>

<style scoped>
/* Search の寸法(UI v0.2 10 章。トークンではない)。 */
.search-shell {
  --q-hero-w: 640px;
  --q-column: 720px;
  --q-pad-x: 32px;
  --q-bar-h: 72px;
  --q-mascot-h: 176px;
}
/*
 * --q-field-h: 検索欄の高さ / --q-field-offset: 検索欄の上の余白
 * --q-below-field: 検索欄の下端から上部バーの下端まで(長さのエラーとデータソースの行は、バーの下から数える)
 * --q-filter-gap-after-error: 長さのエラーとデータソースの行の間
 */
.search-shell[data-view='idle'] {
  --q-field-h: 56px;
  --q-field-offset: 0px;
  --q-below-field: 0px;
  --q-filter-gap-after-error: 16px;
  --q-filter-justify: center;
}
.search-shell[data-view='results'] {
  --q-field-h: 48px;
  --q-field-offset: 12px;
  --q-below-field: 12px;
  --q-filter-gap-after-error: 12px;
  --q-filter-justify: flex-start;
}

.search-shell__header {
  position: relative;
}
.search-shell__search {
  position: relative;
}
/* 右上の導線と利用者メニュー。 */
.search-shell__actions {
  position: absolute;
  z-index: 2;
  top: 12px;
  right: var(--q-pad-x);
  display: flex;
  align-items: center;
  gap: 4px;
}
.search-shell__user-menu {
  margin-left: auto;
}
/* 上部バーの中で縦中央。 */
.search-shell[data-view='results'] .search-shell__actions {
  top: calc((var(--q-bar-h) - 36px) / 2);
}
/* 下端が検索欄の上端に 6px 重なり、検索欄の後ろに回る(UI v0.2 1.4)。 */
.search-shell__mascot {
  position: absolute;
  z-index: 0;
  top: calc(6px - var(--q-mascot-h));
  right: 8px;
  width: auto;
  height: var(--q-mascot-h);
}

.search-shell[data-view='idle'] .search-shell__header {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: max(96px, calc(var(--q-mascot-h) - 40px)) var(--q-pad-x) 0;
}
.search-shell[data-view='idle'] .search-shell__search {
  width: 100%;
  max-width: var(--q-hero-w);
  margin-top: 32px;
}

/* 1 段の上部バー: ロゴと検索欄を同じセルに重ね、検索欄をロゴの幅に左右されず画面の中央に置く。 */
.search-shell[data-view='results'] .search-shell__header {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  padding: 0 var(--q-pad-x);
}
/* 境界線は `header` の下端ではなく、バーの高さに引く(データソースの行はバーの下に続く)。 */
.search-shell[data-view='results'] .search-shell__header::before {
  content: '';
  position: absolute;
  inset: 0 0 auto;
  height: var(--q-bar-h);
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.search-shell[data-view='results'] .search-shell__logo {
  grid-area: 1 / 1;
  justify-self: start;
  align-self: start;
  position: relative;
  z-index: 2;
  height: var(--q-bar-h);
}
.search-shell[data-view='results'] .search-shell__search {
  grid-area: 1 / 1;
  min-width: 0;
}

.search-shell__main {
  padding: 32px var(--q-pad-x) 56px;
}
.search-shell[data-view='idle'] .search-shell__main {
  padding-bottom: 48px;
}
.search-shell__column {
  max-width: var(--q-column);
  margin-inline: auto;
}

/* 検索欄を画面の中央・640px に保ったまま 1 段に並べられない幅では、ロゴの段と検索欄の段に分ける。 */
@media (max-width: 1144px) {
  .search-shell {
    --q-pad-x: 24px;
    --q-bar-h: 112px;
  }
  .search-shell[data-view='results'] {
    --q-field-offset: 0px;
    --q-below-field: calc(var(--q-bar-h) - 48px - var(--q-field-h));
  }
  .search-shell[data-view='results'] .search-shell__logo {
    grid-area: auto;
    height: 48px;
  }
  .search-shell[data-view='results'] .search-shell__search {
    grid-area: auto;
  }
  /* ロゴの段(48px)の右端。 */
  .search-shell[data-view='results'] .search-shell__actions {
    top: 6px;
  }
}
@media (max-width: 839px) {
  .search-shell {
    --q-pad-x: 16px;
  }
  .search-shell__main {
    padding-top: 24px;
  }
}
@media (max-width: 599px) {
  .search-shell {
    --q-mascot-h: 120px;
  }
  .search-shell[data-view] {
    --q-field-h: 52px;
  }
  .search-shell[data-view='idle'] {
    --q-filter-justify: flex-start;
  }
  /* 右上のメニューとキャラクターが重ならない高さ。 */
  .search-shell[data-view='idle'] .search-shell__header {
    align-items: stretch;
    padding-top: 112px;
  }
  .search-shell[data-view='idle'] .search-shell__logo {
    align-self: flex-start;
  }
  .search-shell[data-view='idle'] .search-shell__search {
    margin-top: 24px;
  }
  /* 導線は左上(文字の左端を余白に揃える)、メニューは右上。 */
  .search-shell[data-view='idle'] .search-shell__actions {
    top: 8px;
    right: 8px;
    left: 2px;
  }
  .search-shell[data-view='results'] .search-shell__actions {
    top: 2px;
  }
}
/* この幅では、176px のままだとロゴとの間が 40px に届かない(UI v0.2 4.4)。
   キャラクターだけを小さくし、上の余白(検索欄の位置)は変えない。 */
@media (min-width: 600px) and (max-width: 667px) {
  .search-shell__mascot {
    --q-mascot-h: 120px;
  }
}
/* 結果の上部バーでは導線とメニューがロゴと同じ段に並ぶので、狭い幅では導線をアイコンだけにする。 */
@media (max-width: 479px) {
  .search-shell[data-view='results'] .search-shell__chat-link :deep(.v-btn) {
    width: 44px;
    min-width: 44px;
    height: 44px;
    padding: 0;
  }
  .search-shell[data-view='results'] .search-shell__chat-link :deep(.chat-link__label) {
    display: none;
  }
  .search-shell[data-view='results'] .search-shell__chat-link :deep(.v-icon--start) {
    margin: 0;
  }
}
/* これより狭いと、字幅の広いフォントではキャラクターがロゴに重なる(本文フォントでロゴの幅が変わる)。 */
@media (max-width: 359px) {
  .search-shell__mascot {
    display: none;
  }
}
</style>
