<script setup lang="ts">
// S2「設定値」カード(AF-2・UC-19。sources 1.4)。読み取り専用。値の組み立て(既定との差・読めない項目・タイムゾーン)は
// `buildSourceSettingsRows` が行い、ここは並べるだけ。パターンは件数と最初の 5 件、残りは「ほか n 件を表示」(`<details>`)。
import { computed } from 'vue'

import DetailCard from '@/admin/components/detail-card/DetailCard.vue'
import KeyValueList, { type KeyValueItem } from '@/admin/components/key-value-list/KeyValueList.vue'
import { formatCount } from '@/shared/lib/number'
import { mdiAlertOutline } from '@/shared/theme/icons'

import type { SettingRow } from '@/admin/features/sources/models/settingsView'

const props = defineProps<{ rows: readonly SettingRow[] }>()

// 値はすべてスロットで描く。読めない項目は「—」(読み上げ「読めません」)と、見える補足(KeyValueList の `note`)にする。
const items = computed<KeyValueItem[]>(() =>
  props.rows.map(({ key, label, value }) =>
    value.kind === 'unreadable'
      ? { key, label, note: '保存されている値を読めません' }
      : { key, label },
  ),
)
</script>

<template>
  <DetailCard title="設定値" testid="s2-settings-card">
    <KeyValueList :items="items">
      <template v-for="row in rows" :key="row.key" #[`value-${row.key}`]>
        <template v-if="row.value.kind === 'text'">
          <v-icon
            v-if="row.value.warning"
            class="source-settings__warning"
            :icon="mdiAlertOutline"
            size="16"
          />
          <span
            :class="{
              'text-id': row.value.mono,
              'text-on-surface-variant': row.value.muted,
              'source-settings__warning': row.value.warning,
            }"
            >{{ row.value.text }}</span
          >
          <span v-if="row.value.suffix !== null" class="text-on-surface-variant">{{
            row.value.suffix
          }}</span>
          <span
            v-for="note in row.value.notes"
            :key="note"
            class="source-settings__note text-caption-sm text-on-surface-variant"
            >{{ note }}</span
          >
        </template>
        <!-- 補間(`{{ }}`)だけで描く: HTML として解釈させない。改行・空行は CSS(`pre-wrap`)で保つ -->
        <span
          v-else-if="row.value.kind === 'multiline'"
          class="source-settings__description"
          data-testid="s2-description"
          >{{ row.value.text }}</span
        >
        <template v-else-if="row.value.kind === 'patterns'">
          <span v-if="row.value.count === 0" class="text-on-surface-variant">{{
            row.value.emptyText
          }}</span>
          <template v-else>
            <span class="source-settings__count">{{ formatCount(row.value.count) }} 件</span>
            <ul class="source-settings__patterns">
              <li v-for="(pattern, index) in row.value.preview" :key="index" class="text-id">
                {{ pattern }}
              </li>
            </ul>
            <details v-if="row.value.rest.length > 0">
              <summary>ほか {{ formatCount(row.value.rest.length) }} 件を表示</summary>
              <ul class="source-settings__patterns">
                <li v-for="(pattern, index) in row.value.rest" :key="index" class="text-id">
                  {{ pattern }}
                </li>
              </ul>
            </details>
          </template>
          <span
            v-if="row.value.note !== null"
            class="source-settings__note text-caption-sm text-on-surface-variant"
            >{{ row.value.note }}</span
          >
        </template>
        <span v-else class="text-on-surface-variant"
          >—<span class="sr-only">(読めません)</span></span
        >
      </template>
    </KeyValueList>
  </DetailCard>
</template>

<style scoped>
.source-settings__description {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.source-settings__count {
  font-weight: 600;
}
.source-settings__patterns {
  margin: 4px 0 0;
  padding-left: 0;
  list-style: none;
  overflow-wrap: anywhere;
}
.source-settings__warning {
  font-weight: 600;
  color: rgb(var(--v-theme-on-warning-container));
}
.source-settings__warning.v-icon {
  margin-right: 4px;
}
.source-settings__note {
  display: block;
}
</style>
