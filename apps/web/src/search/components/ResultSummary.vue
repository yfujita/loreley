<script setup lang="ts">
// 結果の行の要約(UI 5.6)。4 行で切り、実際にはみ出しているときだけ「すべて表示」を出す。
import { nextTick, onBeforeUnmount, onMounted, ref, useId, useTemplateRef, watch } from 'vue'

import { mdiChevronDown, mdiChevronUp } from '@/shared/theme/icons'

const props = defineProps<{
  summary: string
  /** 結果を取得中。取得が終わったら、閉じた状態に戻す(再検索・ページの移動。UI 5.6) */
  isBusy: boolean
}>()

const textId = useId()
const text = useTemplateRef<HTMLElement>('text')
const isExpanded = ref(false)
const isOverflowing = ref(false)

// 切っていないと高さの差が出ないので、閉じている間だけ測る。
function measure(): void {
  const element = text.value
  if (!element || isExpanded.value) return
  isOverflowing.value = element.scrollHeight > element.clientHeight
}

// 幅が変わると行数が変わる。
let widthObserver: ResizeObserver | null = null
onMounted(() => {
  if (!text.value) return
  widthObserver = new ResizeObserver(measure)
  widthObserver.observe(text.value)
  measure()
})
onBeforeUnmount(() => widthObserver?.disconnect())
watch(() => props.summary, measure, { flush: 'post' })

async function setExpanded(isNextExpanded: boolean): Promise<void> {
  isExpanded.value = isNextExpanded
  await nextTick()
  measure()
}

watch(
  () => props.isBusy,
  (isBusy) => {
    if (!isBusy) void setExpanded(false)
  },
)
</script>

<template>
  <div class="result-summary">
    <p
      :id="textId"
      ref="text"
      class="result-summary__text"
      :class="{ 'result-summary__text--clamped': !isExpanded }"
    >
      {{ summary }}
    </p>
    <v-btn
      v-if="isOverflowing"
      variant="text"
      size="small"
      class="result-summary__toggle"
      :append-icon="isExpanded ? mdiChevronUp : mdiChevronDown"
      :aria-expanded="isExpanded ? 'true' : 'false'"
      :aria-controls="textId"
      @click="setExpanded(!isExpanded)"
    >
      {{ isExpanded ? '要約を折りたたむ' : '要約をすべて表示' }}
    </v-btn>
  </div>
</template>

<style scoped>
.result-summary {
  max-width: 72ch;
}
.result-summary__text {
  margin: 0;
  white-space: pre-line;
}
.result-summary__text--clamped {
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
/* 文字の左端を要約にそろえる。 */
.result-summary__toggle {
  margin-top: 2px;
  margin-left: -12px;
}
</style>
