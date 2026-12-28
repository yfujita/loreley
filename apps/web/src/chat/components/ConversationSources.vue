<script setup lang="ts">
// 会話中の対象の表示(CV3 4 章)。選択は会話を始める前だけ変えられるので、読み取り専用で示す。
import { computed, useId } from 'vue'

import { hasSourceRow, listedSources, type SourceListState } from '@/shared/lib/sourceFilter'
import SourceTagList from '@/shared/ui/SourceTagList.vue'

const props = defineProps<{
  selectedIds: readonly string[]
  listState: SourceListState
  unlistedIds: readonly string[]
  isGenerating: boolean
}>()

const emit = defineEmits<{ change: [] }>()

const labelId = useId()
const reasonId = useId()
const isRowShown = computed(() => hasSourceRow(props.listState, props.selectedIds))

// `aria-disabled` のボタンは押せてしまうので、生成中はここで無視する。
function change(): void {
  if (!props.isGenerating) emit('change')
}
</script>

<template>
  <div v-if="isRowShown" class="conversation-sources" role="group" :aria-labelledby="labelId">
    <div class="conversation-sources__head">
      <span>
        <span :id="labelId" class="conversation-sources__label">データソース</span>
        <span class="conversation-sources__count">
          {{ selectedIds.length === 0 ? 'すべて' : `${selectedIds.length} 件` }}
        </span>
      </span>
      <v-btn
        class="conversation-sources__change"
        variant="text"
        size="small"
        :aria-disabled="isGenerating ? 'true' : undefined"
        :aria-describedby="isGenerating ? reasonId : undefined"
        @click="change"
      >
        新しい会話で対象を変更
      </v-btn>
      <span v-if="isGenerating" :id="reasonId" class="sr-only">回答の生成中は変更できません。</span>
    </div>
    <SourceTagList
      v-if="selectedIds.length > 0"
      class="conversation-sources__tags"
      :source-ids="selectedIds"
      :sources="listedSources(listState)"
      :unlisted-ids="unlistedIds"
    />
  </div>
</template>

<style scoped>
.conversation-sources__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 8px;
}
.conversation-sources__label {
  margin-right: 8px;
  font-weight: 600;
}
.conversation-sources__count {
  color: rgb(var(--v-theme-on-surface-variant));
}
.conversation-sources__change {
  margin-left: auto;
}
/* 2 行と、続きがあると分かる 3 行目の上端まで。固定した帯が高くなりすぎないようにする。 */
.conversation-sources__tags {
  --q-chosen-max-h: 68px;
  margin-top: 4px;
}
</style>
