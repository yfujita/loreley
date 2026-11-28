<script setup lang="ts">
// フォーム / 編集テンプレート(DS 6.3): ページ見出し領域+最大幅 640px の 1 列のカード。
// `sectioned` のとき(S3・S4)は、フォーム本体が複数のカードを持ち、最大幅 720px(sources 2.2)。
// 編集の現在値の取得中・見つかりません・エラーは `viewState` で出し分け、フォーム本体は ready のときだけ描く
// (取得できなければフォームを出さない)。エラー要約・保存ボタンはフォーム(スロット)が持つ。
import PageHeader from './PageHeader.vue'
import ViewStateBody from './ViewStateBody.vue'
import type { PageHeaderProps, ViewStateProps } from './types'

const props = defineProps<
  PageHeaderProps &
    ViewStateProps & {
      /** フォーム本体が自分でカードを持つ(複数のカードに分けるとき)。最大幅は 720px のカードの縦並び(S3・S4。sources 2.2) */
      sectioned?: boolean
    }
>()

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
  </PageHeader>
  <div class="form-page__body" :class="{ 'form-page__body--sectioned': props.sectioned }">
    <ViewStateBody
      card
      :view-state="viewState"
      :texts="texts"
      :testid-prefix="testidPrefix"
      @retry="emit('retry')"
    >
      <slot v-if="props.sectioned" />
      <v-card v-else class="form-page__card">
        <slot />
      </v-card>
      <template v-if="$slots['notfound-actions']" #notfound-actions>
        <slot name="notfound-actions" />
      </template>
    </ViewStateBody>
  </div>
</template>

<style scoped>
.form-page__body {
  max-width: 640px;
}
/* 複数のカードに分けるフォーム(S3・S4): 最大幅 720px。カードはフォーム本体が持つ */
.form-page__body--sectioned {
  max-width: 720px;
}
/* stale のアラートと、続くフォームのカードの間隔は 16px */
.form-page__body > :deep(.page-alert) {
  margin-bottom: 16px;
}
.form-page__card {
  padding: 24px;
}
</style>
