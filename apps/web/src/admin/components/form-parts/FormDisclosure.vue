<script setup lang="ts">
// 折りたたみセクション(DS 4.20。S3・S4 の「詳細な取得設定」): 見出し行(シェブロン+見出し+現在の値の要約)と、開いたときの本体。
// Vuetify の `VExpansionPanels` の 1 パネル(`aria-expanded` は見出しのボタンに付く)。
// `eager`: 閉じていても本体を描く。閉じたまま送信したとき、中の入力が検証・フォーカスの対象から外れないようにする
// (エラー要約のリンクは、開いてから項目にフォーカスを移す)。要約は閉じていても読み上げられるテキスト。
import { computed } from 'vue'

import { mdiAlertOutline } from '@/shared/theme/icons'

defineProps<{
  title: string
  /** 現在の値の要約(閉じていても何が設定されているか分かる) */
  summary: string
  /** 要約の末尾に、目立たせて出す注意(なければ出さない) */
  summaryWarning?: string
  testid?: string
}>()

const open = defineModel<boolean>('open', { default: false })

const OPEN_VALUE = 'open'
const selected = computed<string | undefined>({
  get: () => (open.value ? OPEN_VALUE : undefined),
  set: (value) => {
    open.value = value === OPEN_VALUE
  },
})
</script>

<template>
  <v-expansion-panels v-model="selected" class="form-disclosure" :data-testid="testid" flat>
    <v-expansion-panel :value="OPEN_VALUE" eager>
      <v-expansion-panel-title class="form-disclosure__title">
        <span class="form-disclosure__heading">
          <span class="text-body-strong">{{ title }}</span>
          <span class="text-caption-sm text-on-surface-variant"
            >{{ summary
            }}<template v-if="summaryWarning !== undefined">
              /
              <span class="form-disclosure__warning"
                ><v-icon :icon="mdiAlertOutline" size="14" />{{ summaryWarning }}</span
              ></template
            ></span
          >
        </span>
      </v-expansion-panel-title>
      <v-expansion-panel-text>
        <div class="form-disclosure__body"><slot /></div>
      </v-expansion-panel-text>
    </v-expansion-panel>
  </v-expansion-panels>
</template>

<style scoped>
/* 枠は境界線+角丸 4px。開閉のアニメーションはなし(高さの遷移を止める) */
.form-disclosure :deep(.v-expansion-panel) {
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 4px;
  background: rgb(var(--v-theme-surface));
}
.form-disclosure :deep(.v-expansion-panel-text),
.form-disclosure :deep(.v-expansion-panel__shadow) {
  transition: none !important;
}
/* 見出し行は高さ 44px 以上で、行全体が押せる */
.form-disclosure__title {
  min-height: 44px;
  padding: 8px 16px;
}
.form-disclosure__heading {
  display: grid;
  gap: 2px;
  min-width: 0;
  text-align: left;
}
.form-disclosure__heading > span {
  overflow-wrap: anywhere;
}
.form-disclosure__warning {
  font-weight: 600;
  color: rgb(var(--v-theme-on-warning-container));
}
.form-disclosure__warning :deep(.v-icon) {
  margin-right: 2px;
}
.form-disclosure :deep(.v-expansion-panel-text__wrapper) {
  padding: 4px 16px 16px;
}
.form-disclosure__body {
  display: grid;
  gap: 20px;
}
</style>
