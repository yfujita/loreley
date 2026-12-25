<script setup lang="ts">
// 出典の一覧(CV 4.4)。件数が多くても全件出す。
import { useTemplateRef } from 'vue'

import type { Citation } from '@/chat/api'
import { toLinkHref } from '@/shared/lib/externalLink'
import { mdiOpenInNew } from '@/shared/theme/icons'
import SourceTag from '@/shared/ui/SourceTag.vue'

defineProps<{ citations: readonly Citation[] }>()

const list = useTemplateRef<HTMLOListElement>('list')

/** 本文の番号の印から移る(URL は変えない)。 */
function focusCitation(number: number): void {
  list.value?.querySelector<HTMLElement>(`[data-number="${number}"]`)?.focus()
}

defineExpose({ focusCitation })
</script>

<template>
  <section class="citation-list">
    <h3 class="citation-list__heading">出典</h3>
    <p class="citation-list__note">
      回答の作成時に読んだ文書です。内容が正しいかは、文書を開いて確かめてください。
    </p>
    <!-- 番号は続き番号とは限らないので、自動の番号は使わない。 -->
    <ol ref="list" class="citation-list__items">
      <li
        v-for="citation in citations"
        :key="citation.number"
        class="citation-list__item"
        :data-number="citation.number"
        tabindex="-1"
      >
        <span class="citation-list__number" aria-hidden="true">{{ citation.number }}</span>
        <div class="citation-list__content">
          <span class="sr-only">出典{{ citation.number }}</span>
          <p class="citation-list__title">
            <a
              v-if="toLinkHref(citation.url) !== null"
              :href="toLinkHref(citation.url) ?? undefined"
              target="_blank"
              rel="noopener noreferrer"
            >
              {{ citation.title || '(タイトルなし)' }}
              <v-icon :icon="mdiOpenInNew" size="14" />
              <span class="sr-only">(別タブで開く)</span>
            </a>
            <span v-else-if="citation.title !== ''">{{ citation.title }}</span>
            <span v-else class="citation-list__untitled">(タイトルなし)</span>
          </p>
          <div class="citation-list__meta">
            <SourceTag :source-id="citation.source_id" />
            <span v-if="citation.url || citation.path" class="citation-list__location">
              {{ citation.url || citation.path }}
            </span>
          </div>
        </div>
      </li>
    </ol>
  </section>
</template>

<style scoped>
.citation-list__heading {
  margin: 0;
  font-size: 0.875rem;
  font-weight: 600;
}
.citation-list__note {
  margin: 2px 0 0;
  font-size: 0.75rem;
  line-height: 1.125rem;
  color: rgb(var(--v-theme-on-surface-variant));
}
.citation-list__items {
  display: grid;
  gap: 14px;
  margin: 12px 0 0;
  padding: 0;
  list-style: none;
}
.citation-list__item {
  display: grid;
  grid-template-columns: 28px minmax(0, 1fr);
  gap: 8px;
  align-items: start;
  border-radius: 2px;
}
.citation-list__item:focus {
  outline: 2px solid rgb(var(--v-theme-focus));
  outline-offset: 4px;
}
.citation-list__number {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 24px;
  border-radius: 4px;
  background: rgb(var(--v-theme-primary-container));
  color: rgb(var(--v-theme-on-primary-container));
  font-size: 0.75rem;
  font-weight: 600;
}
.citation-list__title {
  margin: 0;
  font-size: 1rem;
  line-height: 1.5rem;
  font-weight: 600;
  color: var(--q-title);
  overflow-wrap: anywhere;
}
.citation-list__title a {
  color: inherit;
  text-decoration: none;
}
.citation-list__title a:hover {
  text-decoration: underline;
  text-underline-offset: 3px;
}
.citation-list__untitled {
  color: rgb(var(--v-theme-on-surface-variant));
}
.citation-list__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 12px;
  align-items: center;
  margin-top: 4px;
}
.citation-list__location {
  flex: 1 1 240px;
  min-width: 0;
  font-family: var(--font-mono);
  font-size: 0.8125rem;
  line-height: 1.375rem;
  color: rgb(var(--v-theme-on-surface-variant));
  overflow-wrap: anywhere;
}
</style>
