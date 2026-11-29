<script setup lang="ts">
// X1 文書の確認(AF-11〜15。documents 1 章): データソースごとに、確認が必要な文書(スキップ・抽出失敗・原本サイズ超過・要約未生成)を
// タブで一覧し(読み取り専用。操作はない)、同じ画面でそのデータソースの登録文書数を確認する。
// データソース・タブ・ページ・並べ替えは URL のクエリと同期する。状態(読み込み中・空・エラー・古いデータ)はタブごとに独立し、
// エラーはそのタブのパネルだけ。タブ名・データソースの選択は、パネルがエラーでも操作できる。
import { computed, ref, useId } from 'vue'

import CountTabs from '@/admin/components/count-tabs/CountTabs.vue'
import { tabId, tabPanelId } from '@/admin/components/count-tabs/countTabs'
import NoteBlock from '@/admin/components/note-block/NoteBlock.vue'
import { useRouteTitle } from '@/admin/composables/useRouteTitle'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { READY_VIEW_STATE, type ViewState } from '@/admin/lib/viewState'
import ListPage from '@/admin/templates/ListPage.vue'
import ViewStateBody from '@/admin/templates/ViewStateBody.vue'
import { formatCount } from '@/shared/lib/number'
import { mdiRefresh } from '@/shared/theme/icons'
import TimeText from '@/shared/ui/TimeText.vue'

import DocumentsTable from '@/admin/features/documents/components/DocumentsTable.vue'
import NoSourceState from '@/admin/features/documents/components/NoSourceState.vue'
import SourceDocumentCount from '@/admin/features/documents/components/SourceDocumentCount.vue'
import SourceSelect from '@/admin/features/documents/components/SourceSelect.vue'
import { DOCUMENT_COLUMNS } from '@/admin/features/documents/columns'
import { useDocumentsPage } from '@/admin/features/documents/composables/useDocumentsPage'

const title = useRouteTitle()
const {
  params,
  tab,
  sourceId,
  sourcesViewState,
  sourceOptions,
  viewState,
  showTabs,
  rows,
  total,
  itemsLength,
  windowLimit,
  windowExceeded,
  counts,
  tabItems,
  sort,
  selectSource,
  selectTab,
  setPage,
  setItemsPerPage,
  setSort,
  refresh,
  refreshSources,
} = useDocumentsPage()

const PAGE_TEXTS = {
  loadingLabel: 'データソースを読み込み中',
  errorTitle: 'データソースを取得できません',
  errorMessage:
    'Admin API に接続できませんでした。しばらくしてから再試行してください。解消しない場合は api コンテナの状態を確認してください。',
  staleNote: '実際の状態と異なる可能性があります。',
}
const NOTFOUND_TEXTS = {
  notfoundTitle: 'データソースが見つかりません',
  notfoundMessage:
    '指定されたデータソースは登録されていないか、削除されました。データソースを選び直してください。',
}

// ListPage の状態: データソースを選ぶまでは、データソース一覧(EP-01)の状態。選んだ後は、本文(パネル)が自分の状態を持つので、
// ここは「通常」にし、再取得中の進行バーだけをカード上端に出す。
const pageViewState = computed<ViewState>(() =>
  sourceId.value === null
    ? sourcesViewState.value
    : { ...READY_VIEW_STATE, isRefreshing: viewState.value.isRefreshing },
)

// タブ・パネルの id(`aria-controls`・`aria-labelledby` で結ぶ。DS 4.14)
const idPrefix = `x1-${useId()}`
const panelId = tabPanelId(idPrefix)
const selectedTabId = computed(() => tabId(idPrefix, tab.value.id))

const columns = computed(() => DOCUMENT_COLUMNS[tab.value.id])

const panelTexts = computed(() => ({
  loadingLabel: `${tab.value.subject}を読み込み中`,
  emptyTitle: tab.value.emptyTitle,
  emptyMessage: tab.value.emptyMessage,
  errorTitle: `${tab.value.subject}を取得できません`,
  errorMessage:
    '検索インデックスまたはジョブの記録を読み取れませんでした。しばらくしてから再試行してください。解消しない場合は、ダッシュボードで opensearch と api の状態を確認してください。',
  staleNote: '最新のクロールの結果と異なる可能性があります。',
}))

const caption = computed(
  () =>
    `${tab.value.subject}(${sourceId.value ?? ''})。${
      params.value.sort === null ? tab.value.orderTexts.descending : tab.value.orderTexts.ascending
    }`,
)

// タブ移動はスクロール位置を先頭に戻さない(router の `scrollBehavior` は同じ画面のクエリ変更では動かさない)。
// ただし、表の上端が画面の上に外れているときは、タブの位置まで戻す(documents 9 章)。
// 切り替えた直後は、取得中のスケルトンで画面が短くなりブラウザがスクロール位置を詰めるので、その前(押した時点)に測って戻す。
const tabsAnchor = ref<HTMLElement | null>(null)
function scrollTabsIntoViewIfAbove(): void {
  const anchor = tabsAnchor.value
  if (anchor !== null && anchor.getBoundingClientRect().top < 0) {
    anchor.scrollIntoView({ block: 'start' })
  }
}
function onSelectTab(id: string): void {
  if (id === tab.value.id) return
  scrollTabsIntoViewIfAbove()
  void selectTab(id)
}
</script>

<template>
  <ListPage
    :title="title"
    description="データソースごとに、確認が必要な文書を一覧します。原因を解消したら、データソースのクロールを起動して再処理します(文書ごとの再試行はありません)。"
    card-label="文書の確認"
    card-testid="x1-card"
    :view-state="pageViewState"
    :texts="PAGE_TEXTS"
    testid-prefix="x1"
    @retry="refreshSources"
  >
    <template #filters>
      <SourceSelect
        :options="sourceOptions"
        :model-value="sourceId"
        @update:model-value="selectSource"
      >
        <template v-if="showTabs" #trailing>
          <SourceDocumentCount :count="counts.documentCount" />
          <router-link
            v-if="sourceId !== null"
            class="documents-page__source-link"
            :to="{ name: ROUTE_NAMES.sourceDetail, params: { sourceId } }"
            >データソースの詳細(クロールの起動)</router-link
          >
        </template>
      </SourceSelect>
      <div v-if="showTabs" ref="tabsAnchor" class="documents-page__tabs">
        <CountTabs
          :model-value="tab.id"
          :items="tabItems"
          label="確認の種類"
          :id-prefix="idPrefix"
          @update:model-value="onSelectTab"
        />
      </div>
    </template>

    <NoSourceState
      v-if="sourceId === null"
      :kind="sourceOptions.length === 0 ? 'no-sources' : 'no-source'"
      :options="sourceOptions"
    />
    <ViewStateBody
      v-else-if="viewState.kind === 'notfound'"
      :view-state="viewState"
      :texts="NOTFOUND_TEXTS"
      testid-prefix="x1"
    />
    <div v-else :id="panelId" role="tabpanel" :aria-labelledby="selectedTabId">
      <ViewStateBody
        :view-state="viewState"
        :texts="panelTexts"
        testid-prefix="x1"
        @retry="refresh"
      >
        <NoteBlock>
          <p v-for="note in tab.notes" :key="note">{{ note }}</p>
        </NoteBlock>
        <div class="documents-page__toolbar">
          <span class="text-body-strong">{{ formatCount(total) }} 件</span>
          <span
            v-if="windowExceeded && windowLimit !== null"
            class="text-caption-sm text-on-surface-variant"
            >表示できるのは先頭 {{ formatCount(windowLimit) }} 件までです</span
          >
          <span class="documents-page__spacer" />
          <span v-if="viewState.updatedAt !== null" class="text-caption-sm text-on-surface-variant">
            {{ viewState.kind === 'stale' ? '最終更新(成功)' : '最終更新' }}
            <TimeText :value="viewState.updatedAt" with-seconds />
          </span>
          <v-btn
            variant="outlined"
            size="small"
            :prepend-icon="mdiRefresh"
            data-testid="x1-refresh"
            @click="refresh"
            >更新</v-btn
          >
        </div>
        <DocumentsTable
          :sort="sort"
          :columns="columns"
          :rows="rows"
          :items-length="itemsLength"
          :page="params.page"
          :items-per-page="params.itemsPerPage"
          :caption="caption"
          :data-testid="tab.tableTestid"
          @update:sort="setSort"
          @update:page="setPage"
          @update:items-per-page="setItemsPerPage"
        />

        <template #loading>
          <p class="sr-only" role="status">{{ panelTexts.loadingLabel }}</p>
          <DocumentsTable
            :sort="sort"
            :columns="columns"
            :rows="[]"
            :items-length="0"
            :page="params.page"
            :items-per-page="params.itemsPerPage"
            :caption="caption"
            loading
            data-testid="x1-state-loading"
          />
        </template>

        <!-- 0 件(empty)では表のツールバーを出さないので、更新は手動のみ(documents 9 章)という仕様どおり、ここに出す -->
        <template #empty-actions>
          <span v-if="viewState.updatedAt !== null" class="text-caption-sm text-on-surface-variant">
            最終更新 <TimeText :value="viewState.updatedAt" with-seconds />
          </span>
          <v-btn
            variant="outlined"
            size="small"
            :prepend-icon="mdiRefresh"
            data-testid="x1-refresh-empty"
            @click="refresh"
            >更新</v-btn
          >
        </template>

        <template #error-actions>
          <v-btn variant="text" :to="{ name: ROUTE_NAMES.dashboard }">ダッシュボードを開く</v-btn>
        </template>
      </ViewStateBody>
    </div>
  </ListPage>
</template>

<style scoped>
.documents-page__spacer {
  flex: 1;
}
.documents-page__source-link {
  display: inline-flex;
  align-items: center;
  min-height: 24px;
}
/* タブ移動で、画面の上に外れた表の上端まで戻すとき、固定の上部バー(48px)に隠れない余白 */
.documents-page__tabs {
  scroll-margin-top: 56px;
}
.documents-page__toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 16px;
  padding: 12px 16px;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
</style>
