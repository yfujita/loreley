<script setup lang="ts">
// ブランドの表示(UI v0.2 4.2・4.4)。見出しにしない。`href` を渡したときだけリンクにする(Search View の
// 検索後の上部バー。UI v0.4)。ほかの画面は、押すと会話や入力が消える操作が要件にないので、渡さない。
// マークは Admin のサイドバーと同じ図形(UI v0.1 4 章)。Search と Chat は admin/ を import できないので、ここに持つ。
defineProps<{
  /** アプリ名の副題(「検索」「チャット」) */
  label: string
  /** `hero` は画面の中央の大きい表示、`bar` は上部バー */
  size: 'hero' | 'bar'
  /** トップページの URL。渡すと、ページを読み直して移るリンクになる(画面の状態を残さない) */
  href?: string
}>()
</script>

<template>
  <div class="app-logo" :class="`app-logo--${size}`">
    <component :is="href ? 'a' : 'span'" class="app-logo__body" :href="href">
      <svg class="app-logo__mark" viewBox="0 0 24 24" aria-hidden="true">
        <rect width="24" height="24" rx="6" fill="rgb(var(--v-theme-primary))" />
        <path
          d="M4 14c2.2-4 3.8-4 6 0s3.8 4 6 0 2.8-3 4-3"
          fill="none"
          stroke="#fff"
          stroke-width="2"
          stroke-linecap="round"
        />
      </svg>
      <span class="app-logo__name">Loreley</span>
      <span class="app-logo__sub">{{ label }}</span>
      <span v-if="href" class="sr-only">(トップページへ戻る)</span>
    </component>
  </div>
</template>

<style scoped>
.app-logo {
  display: flex;
  align-items: center;
  gap: 10px;
  white-space: nowrap;
}
/* 中の並び方は `.app-logo` の指定(大きさごとの揃えと間隔)を引き継ぐ。 */
.app-logo__body {
  display: flex;
  align-items: inherit;
  gap: inherit;
}
a.app-logo__body {
  min-height: 44px;
  border-radius: 4px;
  color: inherit;
  text-decoration: none;
}
/* 1144px 以下のロゴの段は画面の上端から 48px で、共通の指定(offset 2px)ではリングの上辺が画面の外に出る。 */
a.app-logo__body:focus-visible {
  outline-offset: 0;
}
.app-logo__mark {
  flex: none;
  align-self: center;
  width: 28px;
  height: 28px;
}
.app-logo__name {
  font-size: 1.25rem;
  line-height: 28px;
  font-weight: 600;
  letter-spacing: -0.01em;
}
.app-logo__sub {
  font-size: 0.75rem;
  line-height: 18px;
  color: rgb(var(--v-theme-on-surface-variant));
}

.app-logo--hero {
  align-items: baseline;
  gap: 12px;
}
.app-logo--hero .app-logo__mark {
  width: 48px;
  height: 48px;
}
.app-logo--hero .app-logo__name {
  font-size: 2.5rem;
  line-height: 48px;
}
.app-logo--hero .app-logo__sub {
  font-size: 1rem;
  line-height: 24px;
  font-weight: 600;
}

@media (max-width: 599px) {
  .app-logo--hero {
    gap: 10px;
  }
  .app-logo--hero .app-logo__mark {
    width: 36px;
    height: 36px;
  }
  .app-logo--hero .app-logo__name {
    font-size: 2rem;
    line-height: 40px;
  }
  .app-logo--hero .app-logo__sub {
    font-size: 0.875rem;
  }
}
</style>
