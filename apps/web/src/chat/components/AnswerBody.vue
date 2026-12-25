<script setup lang="ts">
// 回答の本文(CV 4.3)。`lib/markdown.ts` の木を Vue の要素にする。HTML の文字列は扱わない。
import { computed, h, type VNodeChild } from 'vue'

import type { Citation } from '@/chat/api'
import { useThrottledText } from '@/chat/composables/useThrottledText'
import { parseAnswer, type MarkdownNode } from '@/chat/lib/markdown'

const props = defineProps<{
  text: string
  /** 印にしてよい出典。生成中・中止・失敗では空 */
  citations: readonly Citation[]
  isStreaming: boolean
}>()

const emit = defineEmits<{ selectCitation: [number: number] }>()

const shownText = useThrottledText(
  () => props.text,
  () => props.isStreaming,
)

const titlesByNumber = computed(
  () => new Map(props.citations.map(({ number, title }) => [number, title])),
)
const nodes = computed(() => parseAnswer(shownText.value, new Set(titlesByNumber.value.keys())))

function renderMarker(number: number): VNodeChild {
  const title = titlesByNumber.value.get(number) || '(タイトルなし)'
  return h(
    'button',
    {
      type: 'button',
      class: 'answer-body__marker',
      'aria-label': `出典${number}: ${title}`,
      onClick: () => emit('selectCitation', number),
    },
    String(number),
  )
}

function renderNode(node: MarkdownNode): VNodeChild {
  switch (node.type) {
    case 'text':
      return node.text
    case 'marker':
      return renderMarker(node.number)
    case 'break':
      return h('br')
    case 'rule':
      return h('hr')
    case 'code':
      return h('code', node.children.map(renderNode))
    case 'codeBlock':
      return h('pre', { tabindex: '0' }, h('code', node.children.map(renderNode)))
    case 'element': {
      const element = h(
        node.tag,
        node.start === undefined ? {} : { start: node.start },
        node.children.map(renderNode),
      )
      if (node.tag !== 'table') return element
      // 横に長い表は、この囲みの中でスクロールする。
      return h(
        'div',
        { class: 'answer-body__table', role: 'region', 'aria-label': '表', tabindex: '0' },
        [element],
      )
    }
  }
}

const Content = () => nodes.value.map(renderNode)
</script>

<template>
  <div class="answer-body">
    <Content />
  </div>
</template>

<style scoped>
.answer-body {
  font-size: 1rem;
  line-height: 1.75rem;
  overflow-wrap: anywhere;
}
.answer-body :deep(p),
.answer-body :deep(ul),
.answer-body :deep(ol),
.answer-body :deep(blockquote),
.answer-body :deep(pre),
.answer-body :deep(hr),
.answer-body :deep(.answer-body__table) {
  margin: 0;
}
.answer-body :deep(:is(p, ul, ol, blockquote, pre, hr, .answer-body__table) + *),
.answer-body :deep(* + :is(p, ul, ol, blockquote, pre, hr, .answer-body__table)) {
  margin-top: 12px;
}
.answer-body :deep(:is(h3, h4, h5, h6)) {
  margin: 20px 0 0;
  font-size: 1rem;
  font-weight: 600;
}
.answer-body :deep(:first-child) {
  margin-top: 0;
}
.answer-body :deep(ul),
.answer-body :deep(ol) {
  padding-left: 1.5em;
}
/* 回答の列が `li` の中にあるので、既定のままだと 1 段目の印が入れ子の形(○)になる。 */
.answer-body :deep(ul) {
  list-style-type: disc;
}
.answer-body :deep(ul ul) {
  list-style-type: circle;
}
.answer-body :deep(blockquote) {
  padding-left: 12px;
  border-left: 2px solid rgb(var(--v-theme-line-strong));
  color: rgb(var(--v-theme-on-surface-variant));
}
.answer-body :deep(code) {
  padding: 1px 4px;
  border-radius: 2px;
  background: rgb(var(--v-theme-surface-variant));
  font-family: var(--font-mono);
  font-size: 0.875rem;
}
.answer-body :deep(pre) {
  padding: 12px;
  overflow-x: auto;
  border-radius: 4px;
  background: rgb(var(--v-theme-surface-variant));
  line-height: 1.375rem;
}
.answer-body :deep(pre code) {
  padding: 0;
  background: none;
}
.answer-body :deep(.answer-body__table) {
  overflow-x: auto;
}
.answer-body :deep(table) {
  min-width: 100%;
  border-collapse: collapse;
  font-size: 0.875rem;
  line-height: 1.375rem;
  overflow-wrap: normal;
}
/* 日本語はどこでも折り返せるので、列に最小の幅を持たせて、狭い画面では囲みの中でスクロールする。
   表のセルの `min-width` は効かないため、中に幅を置く。 */
.answer-body :deep(th)::before,
.answer-body :deep(td)::before {
  content: '';
  display: block;
  width: 5em;
}
.answer-body :deep(th),
.answer-body :deep(td) {
  padding: 6px 10px;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  text-align: left;
  vertical-align: top;
}
.answer-body :deep(th) {
  background: rgb(var(--v-theme-surface-variant));
  font-weight: 600;
}
.answer-body :deep(.answer-body__marker) {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 20px;
  height: 20px;
  margin: 0 2px;
  padding: 0 4px;
  border: 0;
  border-radius: 4px;
  background: rgb(var(--v-theme-primary-container));
  color: rgb(var(--v-theme-on-primary-container));
  font-size: 0.75rem;
  font-weight: 600;
  line-height: 1;
  font-variant-numeric: tabular-nums;
  vertical-align: 0.1em;
  cursor: pointer;
}
/* 当たり判定を 24px 以上にする。 */
.answer-body :deep(.answer-body__marker)::after {
  content: '';
  position: absolute;
  inset: -2px;
}
@media (max-width: 599px) {
  .answer-body :deep(.answer-body__marker)::after {
    inset: -4px;
  }
}
</style>
