// @vitest-environment node
// 依存ルール(F 6 章 R1〜R17・1.2 のモジュール表・2.2 の層、SFE 13.2 の SR-1〜10 と層、CFE 3 章の CR-1〜6 と層)を「ゾーン × モジュール」の行列で検査する。
//
// 期待値は、設計から**手で書いた許可リスト**で、eslint.config.js とは独立の情報源にしている
// (config を緩める・絞る変更は、ここの期待値との食い違いとして落ちる)。リストにないモジュールは、すべて禁止。
// 各セル: 値の import と型の import(`import type`)の両方を試す。
//   許可(A): どちらも通る / 禁止(D): どちらも落ちる / 型のみ(T): 値は落ち、型は通る / 不問(-): 設計に規定がなく検査しない
// 構文・グローバルの規則(R3 の fetch・R12〜R14 など)と例外の個別サンプルは dependencyRules.test.ts が持つ。
import { join } from 'node:path'

import { beforeAll, describe, expect, it, vi } from 'vitest'

import { eslint, WEB_DIR } from './eslintInstance'

vi.setConfig({ testTimeout: 60_000, hookTimeout: 60_000 })

/** 層ごとの代表的な import 先。 */
const MODULES = {
  sharedTheme: '@/shared/theme/tokens',
  sharedUi: '@/shared/ui/StatusTag',
  sharedApi: '@/shared/api/apiError',
  sharedLib: '@/shared/lib/datetime',
  api: '@/admin/api', // 公開口
  apiDeep: '@/admin/api/errors/toApiError', // 公開口以外の深い import(R2・E 11.1)
  lib: '@/admin/lib/viewState',
  queries: '@/admin/queries/jobs',
  queriesMeta: '@/admin/queries/meta',
  queriesMutations: '@/admin/queries/mutations/cancelJob',
  composables: '@/admin/composables/useListParams',
  components: '@/admin/components/data-table/AdminDataTable',
  templates: '@/admin/templates/ListPage',
  dialogs: '@/admin/dialogs/job-cancel/JobCancelDialog',
  shell: '@/admin/shell/AppShell',
  featureJobs: '@/admin/features/jobs/jobActions',
  featureSources: '@/admin/features/sources/sourceActions',
  router: '@/admin/router/routes',
  app: '@/admin/app/setupRouter',
  searchApi: '@/search/api', // 公開口
  searchApiDeep: '@/search/api/client', // 公開口以外の深い import(SR-2)
  searchLib: '@/search/lib/searchParams',
  searchQueries: '@/search/queries/documents',
  searchComposables: '@/search/composables/useSearchConditions',
  searchComponents: '@/search/components/SearchForm',
  searchPages: '@/search/pages/SearchPage',
  searchApp: '@/search/app/router',
  chatApi: '@/chat/api', // 公開口
  chatApiDeep: '@/chat/api/events', // 公開口以外の深い import(CR-2)
  chatLib: '@/chat/lib/conversation',
  chatComposables: '@/chat/composables/useConversation',
  chatComponents: '@/chat/components/QuestionForm',
  chatPages: '@/chat/pages/ChatPage',
  chatApp: '@/chat/app/setupVuetify',
  vue: 'vue',
  vueRouter: 'vue-router',
  vueQuery: '@tanstack/vue-query',
  vuetify: 'vuetify/components',
  markdownIt: 'markdown-it', // CR-5
  eventsourceParser: 'eventsource-parser', // CR-5
} as const
type ModuleKey = keyof typeof MODULES

type Cell = 'A' | 'D' | 'T' | '-'

type Row = {
  /** 行の見出し。設計の根拠(章・R 番号)を添える */
  zone: string
  path: string
  /** 値も型も import できるモジュール */
  allow: ModuleKey[]
  /** 型(import type)だけ import できるモジュール */
  typeOnly?: ModuleKey[]
  /** 設計に規定がなく、検査しないモジュール */
  unspecified?: ModuleKey[]
}

const SHARED = ['sharedTheme', 'sharedUi', 'sharedApi', 'sharedLib'] as const
const QUERIES = ['queries', 'queriesMeta', 'queriesMutations'] as const
const FEATURES = ['featureJobs', 'featureSources'] as const
/** search/app が import してよい Search のモジュール(公開口以外の深い import は SR-2 で不可) */
const SEARCH_ALL = [
  'searchApi',
  'searchLib',
  'searchQueries',
  'searchComposables',
  'searchComponents',
  'searchPages',
  'searchApp',
] as const

/** chat/app が import してよい Chat のモジュール(公開口以外の深い import は CR-2 で不可) */
const CHAT_ALL = [
  'chatApi',
  'chatLib',
  'chatComposables',
  'chatComponents',
  'chatPages',
  'chatApp',
] as const

const ROWS: Row[] = [
  // ── 層 0: shared(R1: admin/・vue-router・vue-query・生成コードを import しない。R13: vuetify の部品は .vue だけ)
  // shared 内の相互 import は R1 に規定がない(F 2.2 は同じ層の import を原則禁止)。実需のある範囲(ui→theme の icons・
  // lib の datetime、api→lib)だけを許可している。
  {
    zone: 'shared/theme(R1。R13: 部品を使ってよい)',
    path: 'src/shared/theme/tokens.ts',
    allow: [...SHARED, 'vue', 'vuetify'],
  },
  // icons.ts は @mdi/js を import できる唯一のファイル(R12)で、別のゾーン。それ以外の import は shared/theme と同じ(R1)。
  // この行がないと、icons.ts に admin/ などを許す変更を検出できない。
  {
    zone: 'shared/theme/icons.ts(R1・R12)',
    path: 'src/shared/theme/icons.ts',
    allow: [...SHARED, 'vue', 'vuetify'],
  },
  {
    zone: 'shared/ui の .ts(R1。R13: .vue 以外は型だけ)',
    path: 'src/shared/ui/statusMaps.ts',
    allow: [...SHARED, 'vue'],
    typeOnly: ['vuetify'],
  },
  {
    zone: 'shared/ui の .vue(R1。R13)',
    path: 'src/shared/ui/StatusTag.vue',
    allow: [...SHARED, 'vue', 'vuetify'],
  },
  {
    zone: 'shared/api(R1。生成型・fetch に依存しない純粋な定義。3.2)',
    path: 'src/shared/api/apiError.ts',
    allow: ['sharedApi', 'sharedLib', 'vue'],
  },
  {
    zone: 'shared/lib(R1。純粋。3.2)',
    path: 'src/shared/lib/datetime.ts',
    allow: ['sharedLib', 'vue'],
  },

  // ── 層 1: admin/api(R17: shared/api と自分の generated だけ。R4: vue-query 不可。R13: vuetify 不可)
  {
    zone: 'admin/api(R17)',
    path: 'src/admin/api/errors/toApiError.ts',
    allow: ['api', 'apiDeep', 'sharedApi'],
    unspecified: ['vue', 'vueRouter'],
  },
  // admin/lib(R5: 純粋。型は公開口 @/admin/api から可。vue は import type だけ)
  {
    zone: 'admin/lib(R5)',
    path: 'src/admin/lib/viewState.ts',
    allow: ['lib', ...SHARED],
    typeOnly: ['api', 'vue'],
  },

  // ── 層 2: admin/queries(R6: vue-router・.vue・vuetify・components 以上を import しない。1.2: 入力は admin/api。
  // composables は同じ層(F 2.2)、shared/ui・shared/theme は UI(R6「UI を知らない」)なので不可)
  {
    zone: 'admin/queries(R6)',
    path: 'src/admin/queries/jobs.ts',
    allow: [...QUERIES, 'api', 'lib', 'sharedApi', 'sharedLib', 'vue', 'vueQuery'],
  },
  // admin/composables(R16: queries・components・templates・dialogs・shell・features・router・app 不可。
  // vue・vue-router・@/admin/api(値も)・lib は可。R4: vue-query は useViewState.ts の型だけ)
  {
    zone: 'admin/composables(R16)',
    path: 'src/admin/composables/useListParams.ts',
    allow: ['composables', 'api', 'lib', ...SHARED, 'vue', 'vueRouter'],
  },
  {
    zone: 'admin/composables/useViewState.ts(R16・R4)',
    path: 'src/admin/composables/useViewState.ts',
    allow: ['composables', 'api', 'lib', ...SHARED, 'vue', 'vueRouter'],
    typeOnly: ['vueQuery'],
  },

  // ── 層 3: components・templates(R7: queries・admin/api の値・vue-router・features・dialogs・shell 不可。
  // composables・lib・shared は可。components と templates は同じ層(F 2.2・6 章)なので互いに不可)
  {
    zone: 'admin/components の .ts(R7。R13: 型だけ)',
    path: 'src/admin/components/data-table/columns.ts',
    allow: ['components', 'composables', 'lib', ...SHARED, 'vue'],
    typeOnly: ['api', 'vuetify'],
  },
  {
    zone: 'admin/components の .vue(R7。R13)',
    path: 'src/admin/components/data-table/AdminDataTable.vue',
    allow: ['components', 'composables', 'lib', ...SHARED, 'vue', 'vuetify'],
    typeOnly: ['api'],
  },
  {
    zone: 'admin/templates の .ts(R7。R13: 型だけ)',
    path: 'src/admin/templates/sample.ts',
    allow: ['templates', 'composables', 'lib', ...SHARED, 'vue'],
    typeOnly: ['api', 'vuetify'],
  },
  {
    zone: 'admin/templates の .vue(R7。R13)',
    path: 'src/admin/templates/ListPage.vue',
    allow: ['templates', 'composables', 'lib', ...SHARED, 'vue', 'vuetify'],
    typeOnly: ['api'],
  },

  // ── 層 4: dialogs(R9: features・shell・router・app 不可。queries/mutations と @/admin/api は可。
  // 1.2 の入力は queries(書き込み)・components。composables・lib・shared は R9 が禁止せず、層の向きでも可。
  // templates は 1.2 の入力になく不使用)
  {
    zone: 'admin/dialogs の .ts(R9。R13: 型だけ)',
    path: 'src/admin/dialogs/useOperationDialog.ts',
    allow: [
      'dialogs',
      'api',
      'components',
      'composables',
      'lib',
      ...SHARED,
      'queriesMutations',
      'vue',
    ],
    typeOnly: ['vuetify'],
    unspecified: ['vueRouter'],
  },
  {
    zone: 'admin/dialogs の .vue(R9。R13)',
    path: 'src/admin/dialogs/job-cancel/JobCancelDialog.vue',
    allow: [
      'dialogs',
      'api',
      'components',
      'composables',
      'lib',
      ...SHARED,
      'queriesMutations',
      'vue',
      'vuetify',
    ],
    unspecified: ['vueRouter'],
  },
  // shell(R10: features・dialogs・app 不可。queries/meta・composables・vue-router は可。
  // 1.2 の入力は composables・queries/meta・vue-router。@/admin/api は型だけ(層の向きで許され、R10 が禁止しない))
  {
    zone: 'admin/shell の .ts(R10。R13: 型だけ)',
    path: 'src/admin/shell/externalLinks.ts',
    allow: ['shell', 'composables', 'lib', ...SHARED, 'queriesMeta', 'vue', 'vueRouter'],
    typeOnly: ['api', 'vuetify'],
  },
  {
    zone: 'admin/shell の .vue(R10。R13)',
    path: 'src/admin/shell/AppShell.vue',
    allow: ['shell', 'composables', 'lib', ...SHARED, 'queriesMeta', 'vue', 'vueRouter', 'vuetify'],
    typeOnly: ['api'],
  },

  // ── 層 5: features/<A>(R8: 他の features・router・app 不可。1.2 の入力は queries・dialogs・components・templates・lib。
  // composables は useListParams など(3.4)で使う。shell は入力になく不使用)
  {
    zone: 'admin/features/jobs の .ts(R8。R13: 型だけ)',
    path: 'src/admin/features/jobs/jobActions.ts',
    allow: [
      'featureJobs',
      ...QUERIES,
      'api',
      'components',
      'templates',
      'dialogs',
      'composables',
      'lib',
      ...SHARED,
      'vue',
    ],
    typeOnly: ['vuetify'],
    unspecified: ['vueRouter'],
  },
  {
    zone: 'admin/features/jobs の .vue(R8。R13)',
    path: 'src/admin/features/jobs/pages/JobsListPage.vue',
    allow: [
      'featureJobs',
      ...QUERIES,
      'api',
      'components',
      'templates',
      'dialogs',
      'composables',
      'lib',
      ...SHARED,
      'vue',
      'vuetify',
    ],
    unspecified: ['vueRouter'],
  },

  // ── 層 6: router(R11: features のページ・templates(404)・lib を import。queries・shell・app 不可。
  // composables は R11 が禁止せず、ガードのタイトル更新などで使う(FMOD-U-10)。R13 の列挙に無いので vuetify 不可)
  {
    zone: 'admin/router の .ts(R11・R13)',
    path: 'src/admin/router/routes.ts',
    allow: [
      'router',
      'templates',
      'composables',
      'lib',
      ...FEATURES,
      ...SHARED,
      'vue',
      'vueRouter',
    ],
  },
  {
    zone: 'admin/router の .vue(R11・R13)',
    path: 'src/admin/router/NotFoundPage.vue',
    allow: [
      'router',
      'templates',
      'composables',
      'lib',
      ...FEATURES,
      ...SHARED,
      'vue',
      'vueRouter',
    ],
  },

  // ── 層 7: app(下の層をすべて import してよい。R4: vue-query は setupQuery.ts だけ。
  // R13: vuetify・createVuetify は setupVuetify.ts だけ。公開口以外の admin/api の深い import は不可。R2)
  {
    zone: 'admin/app/setupRouter.ts(R4・R13)',
    path: 'src/admin/app/setupRouter.ts',
    allow: [
      'api',
      'lib',
      ...QUERIES,
      'composables',
      'components',
      'templates',
      'dialogs',
      'shell',
      ...FEATURES,
      'router',
      'app',
      ...SHARED,
      'vue',
    ],
    unspecified: ['vueRouter'],
  },
  {
    zone: 'admin/app/App.vue(R4・R13)',
    path: 'src/admin/app/App.vue',
    allow: [
      'api',
      'lib',
      ...QUERIES,
      'composables',
      'components',
      'templates',
      'dialogs',
      'shell',
      ...FEATURES,
      'router',
      'app',
      ...SHARED,
      'vue',
    ],
    unspecified: ['vueRouter'],
  },
  {
    zone: 'admin/app/setupQuery.ts(R4: vue-query 可)',
    path: 'src/admin/app/setupQuery.ts',
    allow: [
      'api',
      'lib',
      ...QUERIES,
      'composables',
      'components',
      'templates',
      'dialogs',
      'shell',
      ...FEATURES,
      'router',
      'app',
      ...SHARED,
      'vue',
      'vueQuery',
    ],
    unspecified: ['vueRouter'],
  },
  {
    zone: 'admin/app/setupVuetify.ts(R13: vuetify 可)',
    path: 'src/admin/app/setupVuetify.ts',
    allow: [
      'api',
      'lib',
      ...QUERIES,
      'composables',
      'components',
      'templates',
      'dialogs',
      'shell',
      ...FEATURES,
      'router',
      'app',
      ...SHARED,
      'vue',
      'vuetify',
    ],
    unspecified: ['vueRouter'],
  },

  // ── main.ts(2.4・R15: admin/app と公開口 @/admin/api(configureApiClient)・vuetify/styles だけ)
  {
    zone: 'main.ts(2.4・R15)',
    path: 'src/main.ts',
    allow: ['app', 'api', ...SHARED, 'vue'],
    unspecified: ['vueRouter'],
  },

  // ══ Search(SFE 13.2・13.3)。admin のモジュールはすべて禁止(SR-1)。表に無い admin 側の行の search も禁止(SR-1・R1)
  // ── 層 1: search/api(SR-10: shared/api と自分の generated だけ。SR-3: vue-query 不可。R13: vuetify 不可)
  {
    zone: 'search/api(SR-10)',
    path: 'src/search/api/client.ts',
    allow: ['searchApi', 'searchApiDeep', 'sharedApi'],
    unspecified: ['vue', 'vueRouter'],
  },
  // search/lib(SR-4: 純粋。vue は型も不可。型は公開口 @/search/api から可)
  {
    zone: 'search/lib(SR-4)',
    path: 'src/search/lib/searchParams.ts',
    allow: ['searchLib', ...SHARED],
    typeOnly: ['searchApi'],
  },

  // ── 層 2: search/queries(SR-7: components・pages・app・vue-router・vuetify 不可。composables は同じ層で不可。
  // shared/ui・shared/theme は UI なので不可(Admin の R6 と同じ))
  {
    zone: 'search/queries(SR-7)',
    path: 'src/search/queries/documents.ts',
    allow: ['searchQueries', 'searchApi', 'searchLib', 'sharedApi', 'sharedLib', 'vue', 'vueQuery'],
  },
  // search/composables(SR-9: components・pages・app 不可。vue・vue-router・lib・queries は可。SR-3: vue-query 不可)
  {
    zone: 'search/composables(SR-9)',
    path: 'src/search/composables/useSearchConditions.ts',
    allow: [
      'searchComposables',
      'searchQueries',
      'searchApi',
      'searchLib',
      ...SHARED,
      'vue',
      'vueRouter',
    ],
  },

  // ── 層 3: search/components(SR-8: queries・@/search/api の値・pages・app 不可。型は可。vue-router は SR-8 に規定がない)
  {
    zone: 'search/components の .ts(SR-8。R13: 型だけ)',
    path: 'src/search/components/types.ts',
    allow: ['searchComponents', 'searchComposables', 'searchLib', ...SHARED, 'vue'],
    typeOnly: ['searchApi', 'vuetify'],
    unspecified: ['vueRouter'],
  },
  {
    zone: 'search/components の .vue(SR-8。SFE 13.3: vuetify 可)',
    path: 'src/search/components/SearchForm.vue',
    allow: ['searchComponents', 'searchComposables', 'searchLib', ...SHARED, 'vue', 'vuetify'],
    typeOnly: ['searchApi'],
    unspecified: ['vueRouter'],
  },

  // ── 層 4: search/pages(app 以外の下の層は可。SR-5: app 不可。SR-3: vue-query 不可。SFE 13.3: vuetify 不可)
  {
    zone: 'search/pages(SR-5・SR-3・SFE 13.3)',
    path: 'src/search/pages/SearchPage.vue',
    allow: [
      'searchPages',
      'searchComponents',
      'searchComposables',
      'searchQueries',
      'searchApi',
      'searchLib',
      ...SHARED,
      'vue',
    ],
    unspecified: ['vueRouter'],
  },

  // ── 層 5: search/app(Search の下の層をすべて import してよい。SR-3: vue-query は setupQuery.ts だけ。
  // R13: vuetify・createVuetify は setupVuetify.ts だけ。SR-2: 公開口以外の深い import は不可)
  {
    zone: 'search/app/router.ts(SR-3・R13)',
    path: 'src/search/app/router.ts',
    allow: [...SEARCH_ALL, ...SHARED, 'vue'],
    unspecified: ['vueRouter'],
  },
  {
    zone: 'search/app/App.vue(SR-3・R13)',
    path: 'src/search/app/App.vue',
    allow: [...SEARCH_ALL, ...SHARED, 'vue'],
    unspecified: ['vueRouter'],
  },
  {
    zone: 'search/app/setupQuery.ts(SR-3: vue-query 可)',
    path: 'src/search/app/setupQuery.ts',
    allow: [...SEARCH_ALL, ...SHARED, 'vue', 'vueQuery'],
    unspecified: ['vueRouter'],
  },
  {
    zone: 'search/app/setupVuetify.ts(R13: vuetify 可)',
    path: 'src/search/app/setupVuetify.ts',
    allow: [...SEARCH_ALL, ...SHARED, 'vue', 'vuetify'],
    unspecified: ['vueRouter'],
  },

  // ── 層 6: search/main.ts(SR-5: app・@/search/api・vuetify/styles・shared/theme/global.css だけ)
  {
    zone: 'search/main.ts(SR-5)',
    path: 'src/search/main.ts',
    allow: ['searchApp', 'searchApi', 'sharedTheme', 'vue'],
    unspecified: ['vueRouter'],
  },

  // ══ Chat(CFE 3 章)。admin・search のモジュールはすべて禁止(CR-1)。vue-router・vue-query はどの行でも禁止。
  // ── 層 1: chat/api(shared/api と自分の中だけ。eventsource-parser は answerStream.ts だけ)
  {
    zone: 'chat/api(CR-2・CR-5)',
    path: 'src/chat/api/events.ts',
    allow: ['chatApi', 'chatApiDeep', 'sharedApi'],
    unspecified: ['vue'],
  },
  {
    zone: 'chat/api/answerStream.ts(CR-5)',
    path: 'src/chat/api/answerStream.ts',
    allow: ['chatApi', 'chatApiDeep', 'sharedApi', 'eventsourceParser'],
    unspecified: ['vue'],
  },
  // chat/lib(CR-3: 純粋。vue は型も不可。型は公開口 @/chat/api から可。markdown-it は markdown.ts だけ)
  {
    zone: 'chat/lib(CR-3)',
    path: 'src/chat/lib/conversation.ts',
    allow: ['chatLib', ...SHARED],
    typeOnly: ['chatApi'],
  },
  {
    zone: 'chat/lib/markdown.ts(CR-3・CR-5)',
    path: 'src/chat/lib/markdown.ts',
    allow: ['chatLib', ...SHARED, 'markdownIt'],
    typeOnly: ['chatApi'],
  },

  // ── 層 2: chat/composables
  {
    zone: 'chat/composables(CR-4)',
    path: 'src/chat/composables/useConversation.ts',
    allow: ['chatComposables', 'chatApi', 'chatLib', ...SHARED, 'vue'],
  },

  // ── 層 3: chat/components(api は型だけ。pages・app 不可)
  {
    zone: 'chat/components の .ts(CR-4。R13: 型だけ)',
    path: 'src/chat/components/types.ts',
    allow: ['chatComponents', 'chatComposables', 'chatLib', ...SHARED, 'vue'],
    typeOnly: ['chatApi', 'vuetify'],
  },
  {
    zone: 'chat/components の .vue(CR-4)',
    path: 'src/chat/components/QuestionForm.vue',
    allow: ['chatComponents', 'chatComposables', 'chatLib', ...SHARED, 'vue', 'vuetify'],
    typeOnly: ['chatApi'],
  },

  // ── 層 4: chat/pages(app 以外の下の層は可。vuetify 不可)
  {
    zone: 'chat/pages(CR-4)',
    path: 'src/chat/pages/ChatPage.vue',
    allow: [
      'chatPages',
      'chatComponents',
      'chatComposables',
      'chatApi',
      'chatLib',
      ...SHARED,
      'vue',
    ],
  },

  // ── 層 5: chat/app(vuetify は setupVuetify.ts だけ)
  {
    zone: 'chat/app/App.vue(CR-4・R13)',
    path: 'src/chat/app/App.vue',
    allow: [...CHAT_ALL, ...SHARED, 'vue'],
  },
  {
    zone: 'chat/app/setupVuetify.ts(R13: vuetify 可)',
    path: 'src/chat/app/setupVuetify.ts',
    allow: [...CHAT_ALL, ...SHARED, 'vue', 'vuetify'],
  },

  // ── 層 6: chat/main.ts(app・vuetify/styles・shared/theme だけ)
  {
    zone: 'chat/main.ts(CR-4)',
    path: 'src/chat/main.ts',
    allow: ['chatApp', 'sharedTheme', 'vue'],
  },

  // ── どのゾーンにも属さないファイル: 最も厳しい規則(`allow: []`)
  {
    zone: '未所属のファイル',
    path: 'src/admin/foo/sample.ts',
    allow: [],
    // vue は設計に規定がなく、検査しない(vue-router・vue-query・vuetify は禁止)。
    unspecified: ['vue'],
  },
]

function expectedCell(row: Row, key: ModuleKey): Cell {
  if (row.allow.includes(key)) return 'A'
  if (row.typeOnly?.includes(key)) return 'T'
  if (row.unspecified?.includes(key)) return '-'
  return 'D'
}

const MODULE_KEYS = Object.keys(MODULES) as ModuleKey[]

/** 全モジュールの import を 1 ファイルに並べて 1 回で検査し、import 文の行番号から結果を戻す。 */
async function lintImports(row: Row, kind: 'value' | 'type'): Promise<Map<ModuleKey, boolean>> {
  const importLines = MODULE_KEYS.map((key, index) =>
    kind === 'value'
      ? `import { x${index} } from '${MODULES[key]}'`
      : `import type { X${index} } from '${MODULES[key]}'`,
  )
  const exportLine =
    kind === 'value'
      ? `export { ${MODULE_KEYS.map((_, index) => `x${index}`).join(', ')} }`
      : `export type Y = [${MODULE_KEYS.map((_, index) => `X${index}`).join(', ')}]`
  const isVue = row.path.endsWith('.vue')
  const code = isVue
    ? `<script setup lang="ts">\n${importLines.join('\n')}\n${exportLine.replace(/^export /, '// ')}\n</script>\n<template><div /></template>\n`
    : `${importLines.join('\n')}\n${exportLine}\n`
  const firstImportLine = isVue ? 2 : 1

  const [result] = await eslint.lintText(code, { filePath: join(WEB_DIR, row.path) })
  const restrictedLines = new Set(
    (result?.messages ?? [])
      .filter((message) => message.ruleId === 'no-restricted-imports')
      .map((message) => message.line),
  )
  return new Map(
    MODULE_KEYS.map((key, index) => [key, restrictedLines.has(firstImportLine + index)]),
  )
}

describe('依存ルールの行列(ゾーン × モジュール)', () => {
  beforeAll(async () => {
    await lintImports(ROWS[0]!, 'value')
  })

  it.each(ROWS)('$zone($path)', async (row) => {
    const [valueRestricted, typeRestricted] = await Promise.all([
      lintImports(row, 'value'),
      lintImports(row, 'type'),
    ])

    const mismatches: string[] = []
    for (const key of MODULE_KEYS) {
      const expected = expectedCell(row, key)
      if (expected === '-') continue
      const value = valueRestricted.get(key)
      const type = typeRestricted.get(key)
      const actual = !value && !type ? 'A' : value && type ? 'D' : value && !type ? 'T' : '?'
      if (actual !== expected) {
        mismatches.push(
          `${MODULES[key]}: 期待 ${expected}(A 許可 / D 禁止 / T 型のみ)、実際 ${actual}`,
        )
      }
    }

    expect(mismatches).toEqual([])
  })
})
