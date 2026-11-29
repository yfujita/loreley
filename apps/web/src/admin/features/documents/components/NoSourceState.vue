<script setup lang="ts">
// データソースを選んでいないときの表示(documents 8 章): 未選択(選択肢のリスト)と、登録が 0 件。
// 選択肢は、識別子のリンク(`?source=` を付けて開く)+登録文書数。削除中のデータソースはリンクにしない。
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { formatCount } from '@/shared/lib/number'
import { mdiDatabaseOutline, mdiFileSearchOutline } from '@/shared/theme/icons'
import StateBlock from '@/shared/ui/StateBlock.vue'

import type { SourceOption } from '@/admin/features/documents/models/sourceOptions'

defineProps<{
  /** 登録が 0 件のとき `sources`、それ以外(2 件以上、または 1 件が削除中)は `no-source` */
  kind: 'no-source' | 'no-sources'
  options: readonly SourceOption[]
}>()
</script>

<template>
  <StateBlock
    v-if="kind === 'no-sources'"
    kind="empty"
    title="データソースがまだ登録されていません"
    message="データソースを登録してクロールを実行すると、読めなかった文書などをここで確認できます。"
    :icon="mdiDatabaseOutline"
    data-testid="x1-state-no-sources"
  >
    <v-btn variant="tonal" :to="{ name: ROUTE_NAMES.sourceNew }">データソースを登録</v-btn>
  </StateBlock>
  <StateBlock
    v-else
    kind="empty"
    title="データソースを選んでください"
    message="選んだデータソースの、スキップ・抽出失敗・原本サイズ超過・要約未生成の文書を確認できます。"
    :icon="mdiFileSearchOutline"
    data-testid="x1-state-no-source"
  >
    <ul class="no-source-state__list" aria-label="データソースの選択">
      <li v-for="option in options" :key="option.sourceId" class="no-source-state__item">
        <span v-if="option.deleting" class="text-id text-on-surface-variant"
          >{{ option.sourceId }}(削除中)</span
        >
        <router-link
          v-else
          class="text-id no-source-state__link"
          :to="{ name: ROUTE_NAMES.documents, query: { source: option.sourceId } }"
          >{{ option.sourceId }}</router-link
        >
        <span class="text-caption-sm text-on-surface-variant num">
          <template v-if="option.documentCount.kind === 'value'"
            >{{ formatCount(option.documentCount.value) }} 件</template
          >
          <template v-else
            >—<span class="sr-only">{{
              option.documentCount.kind === 'unavailable' ? '取得できません' : '読み取れません'
            }}</span></template
          >
        </span>
      </li>
    </ul>
  </StateBlock>
</template>

<style scoped>
.no-source-state__list {
  display: grid;
  width: min(520px, 100%);
  padding: 0;
  margin: 8px 0 0;
  text-align: left;
  list-style: none;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 4px;
  overflow: hidden;
}
.no-source-state__item {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;
  background: rgb(var(--v-theme-surface));
}
.no-source-state__item + .no-source-state__item {
  border-top: 1px solid rgba(var(--v-border-color), 0.08);
}
/* 本文内のリンクの操作領域は高さ 24px 以上(WCAG 2.2 の 2.5.8) */
.no-source-state__link {
  display: inline-flex;
  align-items: center;
  min-height: 24px;
}
</style>
