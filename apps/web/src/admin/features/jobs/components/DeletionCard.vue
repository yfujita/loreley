<script setup lang="ts">
// J2「削除結果」カード(AF-10。jobs 2.9)。クロールのジョブにだけ出す(ソース削除ジョブには出さない)。
// 削除結果の現在値の状態(削除完了・割合ルールで削除なし・失敗…)ごとの表示と、結果未確認・結果不明のときの併記
// (Crawler の記録と現在値の 2 行。再確認の操作は置かない。PD §4.7)。表示モデルは `deletionView`。
import { computed } from 'vue'

import DetailCard from '@/admin/components/detail-card/DetailCard.vue'
import KeyValueList from '@/admin/components/key-value-list/KeyValueList.vue'
import { formatCount } from '@/shared/lib/number'
import PageAlert from '@/shared/ui/PageAlert.vue'
import StatusTag from '@/shared/ui/StatusTag.vue'
import TimeText from '@/shared/ui/TimeText.vue'

import type { DeletionView } from '@/admin/features/jobs/models/deletionView'

const props = defineProps<{ view: DeletionView }>()

const shown = computed(() => (props.view.kind === 'shown' ? props.view : null))
const current = computed(() => shown.value?.current ?? null)
const result = computed(() => (current.value?.kind === 'result' ? current.value : null))
const items = computed(() => [
  { key: 'status', label: '状態' },
  ...(result.value?.result.items ?? []),
])
</script>

<template>
  <DetailCard title="削除結果" testid="j2-deletion">
    <p v-if="view.kind === 'waiting'" class="deletion-card__text text-on-surface-variant">
      クロールが完了すると、削除の判断の結果がここに表示されます。
    </p>

    <!-- 結果未確認・結果不明: Crawler の記録と、削除結果の現在値を並べる -->
    <template v-else-if="shown?.recorded != null">
      <PageAlert
        class="deletion-card__alert"
        type="warning"
        role="status"
        :title="`削除の結果を確認できませんでした(${shown.recorded})`"
      >
        <p>
          Crawler は、Indexer
          の削除が終わったことを確認できないまま確認を打ち切りました。削除が行われたかどうかは、下の「削除結果の現在値」を見てください。この画面から再確認はできません。
        </p>
      </PageAlert>
      <table class="deletion-card__compare">
        <tbody>
          <tr>
            <th scope="row">Crawler の記録(確認結果の区分)</th>
            <td>{{ shown.recorded }}</td>
          </tr>
          <tr>
            <th scope="row">削除結果の現在値</th>
            <td>
              <template v-if="result !== null">
                <StatusTag
                  v-if="result.result.status !== null"
                  kind="deletion"
                  :value="result.result.status"
                />
                <span v-else>{{ result.result.statusFallback }}</span>
                <span v-if="result.result.deletedCount !== null" class="deletion-card__inline"
                  >削除件数 {{ formatCount(result.result.deletedCount) }} 件</span
                >
                <span
                  v-if="result.fetchedAt !== null"
                  class="deletion-card__inline text-caption-sm text-on-surface-variant"
                  >(取得時刻 <TimeText :value="result.fetchedAt" />)</span
                >
              </template>
              <span v-else-if="current?.kind === 'not-found'" class="text-on-surface-variant"
                >—<span class="sr-only">削除結果の記録が見つかりません</span></span
              >
              <span v-else class="text-on-surface-variant"
                >—<span class="sr-only">取得できません</span></span
              >
            </td>
          </tr>
        </tbody>
      </table>
      <p
        v-if="current?.kind === 'not-found'"
        class="deletion-card__text text-caption-sm text-on-surface-variant"
      >
        削除結果の記録が見つかりません。
      </p>
    </template>

    <!-- 通常: 現在値の状態ごとの表示 -->
    <template v-else>
      <KeyValueList v-if="result !== null" :items="items">
        <template #value-status>
          <StatusTag
            v-if="result.result.status !== null"
            kind="deletion"
            :value="result.result.status"
          />
          <span v-else>{{ result.result.statusFallback }}</span>
        </template>
      </KeyValueList>
      <p
        v-if="result?.result.note != null"
        class="deletion-card__text text-caption-sm text-on-surface-variant"
      >
        {{ result.result.note }}
      </p>
      <p
        v-else-if="current?.kind === 'not-found'"
        class="deletion-card__text text-on-surface-variant"
      >
        削除結果の記録がありません。
      </p>
    </template>

    <PageAlert
      v-if="current?.kind === 'unavailable'"
      class="deletion-card__alert"
      type="warning"
      role="status"
      title="削除結果を取得できませんでした"
    >
      <p>しばらくしてから、再読み込みしてください。</p>
    </PageAlert>
  </DetailCard>
</template>

<style scoped>
.deletion-card__text {
  margin: 0;
  padding: 12px 16px;
}
.deletion-card__alert {
  margin: 12px 16px;
}
.deletion-card__compare {
  width: 100%;
  border-collapse: collapse;
}
.deletion-card__compare th,
.deletion-card__compare td {
  padding: 10px 16px;
  border-bottom: 1px solid rgba(var(--v-border-color), 0.08);
  text-align: left;
  vertical-align: top;
  overflow-wrap: anywhere;
}
.deletion-card__compare th {
  width: 224px;
  font-weight: 400;
  color: rgb(var(--v-theme-on-surface-variant));
  /* 語の途中で折り返さない。収まらないときだけ、どこでも折る */
  word-break: keep-all;
  overflow-wrap: anywhere;
}
.deletion-card__inline {
  margin-left: 8px;
}
@media (max-width: 599px) {
  .deletion-card__compare th,
  .deletion-card__compare td {
    display: block;
    width: auto;
  }
  .deletion-card__compare th {
    padding-bottom: 0;
    border-bottom: 0;
    font-size: 0.75rem;
  }
}
</style>
