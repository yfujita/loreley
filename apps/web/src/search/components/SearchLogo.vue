<script setup lang="ts">
// ブランドの表示(UI v0.2 4.2・4.4)。見出しにもリンクにもしない(押すと条件が消える操作は要件にない)。
// マークは Admin のサイドバーと同じ図形(UI v0.1 4 章)。Search は admin/ を import できないので、ここに持つ。
import type { SearchView } from '@/search/lib/searchParams'

defineProps<{ view: SearchView }>()
</script>

<template>
  <div class="search-logo" :class="`search-logo--${view}`">
    <svg class="search-logo__mark" viewBox="0 0 24 24" aria-hidden="true">
      <rect width="24" height="24" rx="6" fill="rgb(var(--v-theme-primary))" />
      <path
        d="M4 14c2.2-4 3.8-4 6 0s3.8 4 6 0 2.8-3 4-3"
        fill="none"
        stroke="#fff"
        stroke-width="2"
        stroke-linecap="round"
      />
    </svg>
    <span class="search-logo__name">Loreley</span>
    <span class="search-logo__sub">検索</span>
  </div>
</template>

<style scoped>
.search-logo {
  display: flex;
  align-items: center;
  gap: 10px;
  white-space: nowrap;
}
.search-logo__mark {
  flex: none;
  align-self: center;
  width: 28px;
  height: 28px;
}
.search-logo__name {
  font-size: 1.25rem;
  line-height: 28px;
  font-weight: 600;
  letter-spacing: -0.01em;
}
.search-logo__sub {
  font-size: 0.75rem;
  line-height: 18px;
  color: rgb(var(--v-theme-on-surface-variant));
}

.search-logo--idle {
  align-items: baseline;
  gap: 12px;
}
.search-logo--idle .search-logo__mark {
  width: 48px;
  height: 48px;
}
.search-logo--idle .search-logo__name {
  font-size: 2.5rem;
  line-height: 48px;
}
.search-logo--idle .search-logo__sub {
  font-size: 1rem;
  line-height: 24px;
  font-weight: 600;
}

@media (max-width: 599px) {
  .search-logo--idle {
    gap: 10px;
  }
  .search-logo--idle .search-logo__mark {
    width: 36px;
    height: 36px;
  }
  .search-logo--idle .search-logo__name {
    font-size: 2rem;
    line-height: 40px;
  }
  .search-logo--idle .search-logo__sub {
    font-size: 0.875rem;
  }
}
</style>
