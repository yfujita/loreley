<script setup lang="ts">
// 詳細テンプレート(DS 6.2): ページ見出し領域(識別子・状態タグ・操作)+カードの縦並び。
// 見出しの操作ボタン群の先頭に置くもの(S2 の「最終更新+更新」)は `actions-lead` スロット。
// 読み込み中・見つかりません・エラーはカードで出し、本文(カード群)は `viewState` が ready・stale のときだけ描く。
import PageHeader from './PageHeader.vue'
import TopProgress from '@/shared/ui/TopProgress.vue'
import ViewStateBody from './ViewStateBody.vue'
import type { PageHeaderProps, ViewStateProps } from './types'

defineProps<PageHeaderProps & ViewStateProps>()

const emit = defineEmits<{ action: [id: string]; retry: [] }>()
</script>

<template>
  <PageHeader
    :title="title"
    :mono-title="monoTitle"
    :description="description"
    :actions="actions"
    :primary-action-id="primaryActionId"
    :actions-menu-label="actionsMenuLabel"
    @action="emit('action', $event)"
  >
    <template #tag><slot name="tag" /></template>
    <template #description><slot name="description" /></template>
    <template v-if="$slots['actions-lead']" #actions-lead><slot name="actions-lead" /></template>
  </PageHeader>
  <div class="detail-page__body">
    <TopProgress :active="viewState.isRefreshing" />
    <ViewStateBody
      card
      :view-state="viewState"
      :texts="texts"
      :testid-prefix="testidPrefix"
      @retry="emit('retry')"
    >
      <div class="detail-page__stack">
        <slot />
      </div>
      <template v-if="$slots['notfound-actions']" #notfound-actions>
        <slot name="notfound-actions" />
      </template>
    </ViewStateBody>
  </div>
</template>

<style scoped>
.detail-page__body {
  position: relative;
}
/* stale のアラートと、続く本文の間隔は 16px(本文のブロックの間隔と同じ) */
.detail-page__body > :deep(.page-alert) {
  margin-bottom: 16px;
}
.detail-page__stack {
  display: grid;
  gap: 16px;
}
</style>
