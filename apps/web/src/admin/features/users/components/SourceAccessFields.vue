<script setup lang="ts">
// 閲覧できるデータソース(認証の画面仕様 5.2)。行の形は `SourceMenu` に合わせる(EP-01 は説明を返さないので出さない)。
import { computed } from 'vue'

import type { SourceAccessMode } from '@/admin/api'
import { formatCount } from '@/shared/lib/number'
import { mdiRefresh } from '@/shared/theme/icons'
import PageAlert from '@/shared/ui/PageAlert.vue'
import StateBlock from '@/shared/ui/StateBlock.vue'
import StatusTag from '@/shared/ui/StatusTag.vue'

import RadioFieldset from '@/admin/features/users/components/RadioFieldset.vue'

const props = withDefaults(
  defineProps<{
    options: readonly { sourceId: string; isDeleting: boolean }[]
    /** 一覧の取得状態。`listed` でないと、選択肢を出せない */
    status: 'loading' | 'failed' | 'listed'
    /** 保存済みの閲覧範囲の ID(U3)。一覧にないものは、保存すると外れる */
    savedIds: readonly string[]
    /** 一覧がないと保存済みの値のまま送るので、範囲の切り替えも止める(U3) */
    isModeLocked: boolean
    /** この範囲が何に効くかの説明 */
    description?: string
  }>(),
  { description: '検索・チャット・API トークンで見つけられる文書の範囲です。' },
)

const mode = defineModel<SourceAccessMode>('mode', { required: true })
const selectedIds = defineModel<string[]>('selectedIds', { required: true })

const emit = defineEmits<{ retry: [] }>()

const MODE_OPTIONS = [
  { value: 'selected', label: '選んだデータソースだけ' },
  {
    value: 'all',
    label: 'すべてのデータソース',
    description: 'あとから登録されるものも含みます',
  },
] as const

const selectedCount = computed(
  () => props.options.filter((option) => selectedIds.value.includes(option.sourceId)).length,
)
const unlistedIds = computed(() => {
  if (props.status !== 'listed') return []
  const listed = new Set(props.options.map((option) => option.sourceId))
  return props.savedIds.filter((id) => !listed.has(id))
})

function setChecked(sourceId: string, isChecked: boolean): void {
  const others = selectedIds.value.filter((id) => id !== sourceId)
  selectedIds.value = isChecked ? [...others, sourceId] : others
}
</script>

<template>
  <div class="source-access">
    <p class="text-caption-sm text-on-surface-variant">{{ description }}</p>
    <RadioFieldset
      v-model="mode"
      legend="閲覧の範囲"
      :options="MODE_OPTIONS"
      :disabled="isModeLocked"
      testid="user-form-access-mode"
    />

    <PageAlert
      v-if="unlistedIds.length > 0"
      type="warning"
      data-testid="user-form-unlisted-sources"
    >
      <p>登録されていないデータソース({{ unlistedIds.join('、') }})は、保存すると外れます。</p>
    </PageAlert>

    <StateBlock
      v-if="status === 'loading'"
      kind="loading"
      loading-label="データソースの一覧を読み込み中"
      :rows="3"
    />
    <PageAlert
      v-else-if="status === 'failed'"
      type="error"
      role="alert"
      data-testid="user-form-sources-error"
    >
      <p>データソースの一覧を取得できません。選択は変更できません。</p>
      <template #actions>
        <v-btn variant="outlined" size="small" :prepend-icon="mdiRefresh" @click="emit('retry')"
          >再試行</v-btn
        >
      </template>
    </PageAlert>
    <template v-else-if="mode === 'selected'">
      <p v-if="options.length === 0">データソースがまだ登録されていません。</p>
      <template v-else>
        <p class="text-body-strong num" role="status">
          {{ formatCount(selectedCount) }} 件を選択中
        </p>
        <p v-if="selectedCount === 0" class="text-caption-sm">
          このままでは、検索もチャットも文書を見つけられません。
        </p>
        <div class="source-access__list" role="group" aria-label="閲覧できるデータソース">
          <v-checkbox
            v-for="option in options"
            :key="option.sourceId"
            :model-value="selectedIds.includes(option.sourceId)"
            color="primary"
            hide-details
            :data-testid="`user-form-source-${option.sourceId}`"
            @update:model-value="setChecked(option.sourceId, $event === true)"
          >
            <template #label>
              <span class="source-access__label">
                <span class="source-access__id">{{ option.sourceId }}</span>
                <StatusTag v-if="option.isDeleting" kind="source" value="deleting" />
              </span>
            </template>
          </v-checkbox>
        </div>
      </template>
    </template>
  </div>
</template>

<style scoped>
.source-access {
  display: grid;
  gap: 12px;
  padding: 16px;
}
.source-access p {
  margin: 0;
}
.source-access__list {
  max-height: 360px;
  overflow-y: auto;
  padding: 0 8px;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 4px;
}
.source-access__list :deep(.v-selection-control) {
  min-height: 44px;
}
.source-access__list :deep(.v-label) {
  flex: 1;
  min-width: 0;
  opacity: 1;
}
.source-access__label {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 8px;
  min-width: 0;
}
.source-access__id {
  min-width: 0;
  font-family: var(--font-mono);
  font-size: 0.8125rem;
  overflow-wrap: anywhere;
}
</style>
