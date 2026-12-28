<script setup lang="ts">
// 選択中のデータソースのタグの一覧。削除中と、一覧にないことの印を添える。
// 高さの上限は `--q-chosen-max-h` で指定する(指定しなければ上限なし)。超えた分は中でスクロールする。
// タグの横の間隔は `--q-chosen-column-gap` で指定する(指定しなければ 6px)。
import { computed, onBeforeUnmount, onMounted, onUpdated, ref, useTemplateRef } from 'vue'

import type { SourceOption } from '@/shared/lib/sourceFilter'
import { mdiAlertOutline } from '@/shared/theme/icons'
import SourceTag from '@/shared/ui/SourceTag.vue'
import StatusTag from '@/shared/ui/StatusTag.vue'

const props = withDefaults(
  defineProps<{
    sourceIds: readonly string[]
    /** 取得できている一覧(削除中の印に使う) */
    sources: readonly SourceOption[]
    /** 一覧にない ID */
    unlistedIds?: readonly string[]
  }>(),
  { unlistedIds: () => [] },
)

const deletingIds = computed(
  () =>
    new Set(
      props.sources
        .filter((source) => source.status === 'deleting')
        .map((source) => source.source_id),
    ),
)

// あふれているときだけ Tab で止まり、矢印キーでスクロールできるようにする。
const list = useTemplateRef<HTMLUListElement>('list')
const isOverflowing = ref(false)
function measureOverflow(): void {
  const element = list.value
  isOverflowing.value = element !== null && element.scrollHeight > element.clientHeight
}
let observer: ResizeObserver | null = null
onMounted(() => {
  observer = new ResizeObserver(measureOverflow)
  observer.observe(list.value!)
})
// 高さが上限に達した後は、タグが増えても要素の寸法が変わらず、`ResizeObserver` は通知しない。
onUpdated(measureOverflow)
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <ul
    ref="list"
    class="source-tag-list"
    :tabindex="isOverflowing ? 0 : undefined"
    :aria-label="`選択中のデータソース(${sourceIds.length} 件)`"
  >
    <li v-for="sourceId in sourceIds" :key="sourceId" class="source-tag-list__item">
      <SourceTag :source-id="sourceId" />
      <StatusTag v-if="deletingIds.has(sourceId)" kind="source" value="deleting" />
      <span v-if="unlistedIds.includes(sourceId)" class="source-tag-list__unlisted">
        <v-icon :icon="mdiAlertOutline" size="14" />
        一覧にありません
      </span>
    </li>
  </ul>
</template>

<style scoped>
.source-tag-list {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: inherit;
  gap: 6px var(--q-chosen-column-gap, 6px);
  min-width: 0;
  max-width: 100%;
  max-height: var(--q-chosen-max-h, none);
  margin: 0;
  padding: 0;
  overflow-y: auto;
  list-style: none;
}
.source-tag-list__item {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  min-width: 0;
  max-width: 100%;
}
.source-tag-list__unlisted {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  font-size: 0.75rem;
  line-height: 1.125rem;
  color: rgb(var(--v-theme-warning));
}
</style>
