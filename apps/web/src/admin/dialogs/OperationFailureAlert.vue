<script setup lang="ts">
// 操作ダイアログ内のアラート(DS 4.7・admin-view 7.7): 失敗・拒否・結果不明を、消えない `role="alert"` で本文の先頭に出す。
// 文面・既存ジョブ・次の行動は、ダイアログごとの純関数(`refusal.ts`)が `OperationFailure` にして渡す。
// 表示されたらアラートにフォーカスを移す(ダイアログ内でフォーカスが実行ボタンに残ると、結果に気づきにくいため)。
// 次の行動のリンクを押したら `navigate` を出す(ダイアログを閉じるのは呼び出し元。同じ画面へのリンクでも閉じる)。
import { onMounted, ref } from 'vue'
import type { RouteLocationRaw } from 'vue-router'

import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { mdiRefresh } from '@/shared/theme/icons'
import PageAlert from '@/shared/ui/PageAlert.vue'

import type { FailureAction, OperationFailure } from './operationFailure'

defineProps<{ failure: OperationFailure }>()

const emit = defineEmits<{ navigate: []; reload: [] }>()

const root = ref<{ $el: HTMLElement } | null>(null)
onMounted(() => root.value?.$el.focus({ preventScroll: true }))

function locationOf(action: Exclude<FailureAction, { kind: 'reload' }>): RouteLocationRaw {
  switch (action.kind) {
    case 'job':
      return { name: ROUTE_NAMES.jobDetail, params: { jobId: action.jobId } }
    case 'source':
      return { name: ROUTE_NAMES.sourceDetail, params: { sourceId: action.sourceId } }
    case 'jobs-of-source':
      return { name: ROUTE_NAMES.jobs, query: { source: action.sourceId } }
    case 'users':
      return { name: ROUTE_NAMES.users }
  }
}
</script>

<template>
  <PageAlert
    ref="root"
    class="operation-failure"
    :type="failure.variant"
    role="alert"
    tabindex="-1"
    :title="failure.title"
  >
    <p v-for="paragraph in failure.paragraphs" :key="paragraph.text">
      <strong v-if="paragraph.strong !== null">{{ paragraph.strong }}</strong>
      {{ paragraph.text }}
    </p>
    <dl v-if="failure.existingJob !== null" class="operation-failure__job">
      <dt>ロックを保持するジョブ</dt>
      <dd>
        <span class="text-id">{{ failure.existingJob.jobId }}</span>(<span
          class="operation-failure__job-label"
          >{{ failure.existingJob.label }}</span
        >)
      </dd>
      <dt>リース期限</dt>
      <dd>{{ failure.existingJob.leaseExpiry }}</dd>
    </dl>
    <p v-if="failure.diagnostic !== null" class="text-caption-sm operation-failure__diagnostic">
      {{ failure.diagnostic }}
    </p>
    <template v-if="failure.actions.length > 0" #actions>
      <template v-for="action in failure.actions" :key="`${action.kind}:${action.label}`">
        <v-btn
          v-if="action.kind === 'reload'"
          variant="outlined"
          size="small"
          :prepend-icon="mdiRefresh"
          @click="emit('reload')"
          >{{ action.label }}</v-btn
        >
        <v-btn
          v-else
          variant="outlined"
          size="small"
          :to="locationOf(action)"
          @click="emit('navigate')"
          >{{ action.label }}</v-btn
        >
      </template>
    </template>
  </PageAlert>
</template>

<style scoped>
.operation-failure:focus-visible {
  outline-offset: 2px;
}
.operation-failure__job {
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr);
  gap: 2px 12px;
  margin: 6px 0 0;
}
.operation-failure__job dt,
.operation-failure__job dd {
  margin: 0;
}
/* 狭い幅では項目名の下に値を置く(項目名の列が幅を占めて、値が 1 文字ずつ縦に並ぶのを防ぐ) */
@media (max-width: 480px) {
  .operation-failure__job {
    grid-template-columns: minmax(0, 1fr);
    gap: 0;
  }
  .operation-failure__job dd + dt {
    margin-top: 6px;
  }
}
/* ジョブの種別・状態の表記は、語の途中(「ク/ロール」)で折り返さない。収まらないときだけ、どこでも折る */
.operation-failure__job-label {
  display: inline-block;
  max-width: 100%;
  word-break: keep-all;
  overflow-wrap: anywhere;
}
.operation-failure__diagnostic {
  margin-top: 4px;
}
</style>
