<script setup lang="ts">
// ページ見出しの操作(DS 4.13)。`ActionSpec[]`(状態 → 操作の表が返す)を描く。
// - `visible` が false の操作は出さない(実行の見込みがない)
// - `disabledReason` がある操作は、無効にして理由を近くに出し、`aria-describedby` で結ぶ(状況が変われば実行できる)
// - 主操作は 1 つ(primary)。`primaryId` で指す。それ以外は outlined(副次)
// - 要入力確認(`confirm-typed`。データソースの削除)の操作は、常設のボタンにせず、末尾の「その他の操作」(`⋮`)のメニューに入れる
//   (危険な操作を常設しない。admin-view 6 章・sources 1.8。`RowActions` と同じ規則)
// 操作の実行は `action` イベントで id を渡す(ダイアログを開くのは画面)。
// メニューの項目から開くダイアログが、閉じたときに `⋮` のボタンへフォーカスを戻せるよう、項目を選んだらメニューを閉じて
// `⋮` にフォーカスを置いてから `action` を出す(閉じるメニューの項目へは戻れない。FMOD-U-5)。
import { computed, nextTick, ref, useId } from 'vue'

import type { ActionSpec } from '@/admin/lib/actions'
import { mdiDotsVertical } from '@/shared/theme/icons'

const props = defineProps<{
  actions: readonly ActionSpec[]
  /** 主操作の `ActionSpec.id`。省略すると、すべて副次の見た目 */
  primaryId?: string | null
  /** `⋮` ボタンのアクセシブルネーム(対象の識別子を含める。「demo-handbook のその他の操作」) */
  menuLabel?: string
}>()

const emit = defineEmits<{ action: [id: string] }>()

const idBase = useId()
const visibleActions = computed(() => props.actions.filter((action) => action.visible))
const buttonActions = computed(() =>
  visibleActions.value.filter((action) => action.level !== 'confirm-typed'),
)
const menuActions = computed(() =>
  visibleActions.value.filter((action) => action.level === 'confirm-typed'),
)

const menuOpen = ref(false)
const menuButton = ref<{ $el: HTMLElement } | null>(null)

async function onMenuAction(id: string): Promise<void> {
  // 無効の項目は実行しない(スタイルの pointer-events に頼らない)。
  if (menuActions.value.find((action) => action.id === id)?.disabledReason != null) return
  menuOpen.value = false
  // メニューを閉じてから(開いている間は、メニューの外へのフォーカスがメニューに引き戻される)。
  await nextTick()
  menuButton.value?.$el.focus({ preventScroll: true })
  emit('action', id)
}

function reasonId(action: ActionSpec): string {
  return `${idBase}-${action.id}-reason`
}
</script>

<template>
  <div v-if="visibleActions.length > 0" class="page-actions">
    <div v-for="action in buttonActions" :key="action.id" class="page-actions__item">
      <v-btn
        :variant="action.id === primaryId ? 'flat' : 'outlined'"
        :color="action.id === primaryId ? 'primary' : undefined"
        :disabled="action.disabledReason !== null"
        :aria-describedby="action.disabledReason !== null ? reasonId(action) : undefined"
        @click="emit('action', action.id)"
      >
        {{ action.label }}
      </v-btn>
      <p
        v-if="action.disabledReason !== null"
        :id="reasonId(action)"
        class="page-actions__reason text-caption-sm text-on-surface-variant"
      >
        {{ action.disabledReason }}
      </p>
    </div>
    <v-menu v-if="menuActions.length > 0" v-model="menuOpen">
      <template #activator="{ props: menuProps }">
        <v-btn
          v-bind="menuProps"
          ref="menuButton"
          icon
          variant="outlined"
          :aria-label="menuLabel ?? 'その他の操作'"
        >
          <v-icon :icon="mdiDotsVertical" />
        </v-btn>
      </template>
      <v-list>
        <v-list-item
          v-for="action in menuActions"
          :key="action.id"
          :title="action.label"
          :subtitle="action.disabledReason ?? undefined"
          :disabled="action.disabledReason !== null"
          class="page-actions__danger"
          @click="onMenuAction(action.id)"
        />
      </v-list>
    </v-menu>
  </div>
</template>

<style scoped>
.page-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.page-actions__item {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
}
.page-actions__danger :deep(.v-list-item-title) {
  color: rgb(var(--v-theme-error));
  font-weight: 600;
}
.page-actions__reason {
  margin: 0;
  max-width: 28ch;
  text-align: right;
}
</style>
