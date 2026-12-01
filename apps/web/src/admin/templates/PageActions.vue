<script setup lang="ts">
// ページ見出しの操作(DS 4.13)。`ActionSpec[]`(状態 → 操作の表が返す)を描く。
// - `visible` が false の操作は出さない(実行の見込みがない)
// - `disabledReason` がある操作は、無効にして理由を近くに出し、`aria-describedby` で結ぶ(状況が変われば実行できる)
// - 主操作は 1 つ(primary)。`primaryId` で指す。それ以外は outlined(副次)
// - 要入力確認(`confirm-typed`。データソースの削除)の操作は、常設のボタンにせず、末尾の「その他の操作」(`⋮`)のメニューに入れる
//   (危険な操作を常設しない。admin-view 6 章・sources 1.8。`RowActions` と同じ規則)
// `lead` スロット: 操作ボタン群の先頭(左)に置く、操作以外のもの(S2 の「最終更新+更新」。DS 6.2)。群の中に置くので、
// DOM の順=Tab の順=見た目の順になる(`order` で入れ替えない)。スロットがあれば、操作が 1 つもなくても群を出す。
// 操作の実行は `action` イベントで id を渡す(ダイアログを開くのは画面)。
// メニューの項目から開くダイアログが、閉じたときに `⋮` のボタンへフォーカスを戻せるよう、項目を選んだらメニューを閉じて
// `⋮` にフォーカスを置いてから `action` を出す(閉じるメニューの項目へは戻れない。FMOD-U-5)。
import { computed, useId } from 'vue'

import { useActionMenu } from '@/admin/composables/useActionMenu'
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

const { menuOpen, menuButton, onMenuAction } = useActionMenu(menuActions, (id) =>
  emit('action', id),
)

function reasonId(action: ActionSpec): string {
  return `${idBase}-${action.id}-reason`
}
</script>

<template>
  <div v-if="visibleActions.length > 0 || $slots.lead" class="page-actions">
    <slot name="lead" />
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
          class="page-actions__menu-button"
          variant="outlined"
          :aria-label="menuLabel ?? 'その他の操作'"
        >
          <v-icon :icon="mdiDotsVertical" />
        </v-btn>
      </template>
      <!-- ボタンの `aria-haspopup="menu"` に合わせ、中身も `menu` / `menuitem` にする(Vuetify の既定は `list` / `listitem`) -->
      <v-list role="menu" :aria-label="menuLabel ?? 'その他の操作'">
        <v-list-item
          v-for="action in menuActions"
          :key="action.id"
          role="menuitem"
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
/* 操作ボタン群はすべて同じ高さにそろえる(DS 2.3: 36px。600px 未満の 44px は global.css)。
   アイコンだけのボタンは Vuetify の既定が 48px で、隣の 36px のボタンと縦にずれる */
.page-actions__menu-button.v-btn--icon {
  width: 36px;
  height: 36px;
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
