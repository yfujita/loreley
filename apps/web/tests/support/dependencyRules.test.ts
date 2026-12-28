// @vitest-environment node
// 依存ルール R1〜R17(F 6 章)・tests/support/shared/ の依存の制限(F 6 章の注記)・Search の SR-1〜10(SFE 13 章)と、
// それを表す eslint.config.js のゾーンの回帰テスト。
// `npm run lint` は実ファイルしか検査しないので、規則を変えたときに、違反が止まらなくなることをここで検出する。
// 各行は「ファイルの場所(ゾーンが決まる)・コード・期待する違反」。違反を期待しない行は、例外として許される書き方。
import { readdirSync } from 'node:fs'
import { join, relative } from 'node:path'

import { beforeAll, describe, expect, it, vi } from 'vitest'

import { eslint, WEB_DIR } from './eslintInstance'

// ESLint の初回の読み込み(config・パーサー)に数秒かかる。
vi.setConfig({ testTimeout: 60_000, hookTimeout: 60_000 })

type Violation = {
  rule: string
  ruleId: string
  /** メッセージに含まれる文字列(R 番号や理由) */
  message: string
}
type Sample = {
  /** 表の見出し(どの規則の、どういう書き方か) */
  title: string
  path: string
  code: string
  /** 期待する違反。省略すると「違反なし(許される書き方)」 */
  violation?: Violation
}

const IMPORT = 'no-restricted-imports'
const GLOBALS = 'no-restricted-globals'
const PROPERTIES = 'no-restricted-properties'
const SYNTAX = 'no-restricted-syntax'
/** tests/support/shared/ の依存の制限(R 番号を付けない規則。F 6 章の注記) */
const SHARED_SUPPORT = 'tests/support/shared'
const SHARED_SUPPORT_MESSAGE = '依存ルール(tests/support/shared)'
/** `SR-1` は `SR-10` の部分文字列なので、括弧まで含めて判定する。 */
const SR1_MESSAGE = '依存ルール(SR-1)'

const violates = (rule: string, ruleId: string, message = rule): Violation => ({
  rule,
  ruleId,
  message,
})

/** `import { x } from '<source>'` を使って export する、最小のモジュール。 */
const importing = (source: string) => `import { x } from '${source}'\nexport { x }\n`
const importingType = (source: string) => `import type { X } from '${source}'\nexport type Y = X\n`
const vueFile = (script: string) =>
  `<script setup lang="ts">\n${script}\n</script>\n<template><div /></template>\n`

const SAMPLES: Sample[] = [
  // ── R1: shared は admin/・vue-router・vue-query・生成コードを import しない
  {
    title: 'shared/ui が admin/lib を import',
    path: 'src/shared/ui/Sample.ts',
    code: importing('@/admin/lib/a'),
    violation: violates('R1', IMPORT, '依存ルール'),
  },
  {
    title: 'shared/ui が vue-router を import',
    path: 'src/shared/ui/Sample.ts',
    code: importing('vue-router'),
    violation: violates('R1', IMPORT, 'R1'),
  },
  {
    title: 'shared/lib が vue-query を import',
    path: 'src/shared/lib/sample.ts',
    code: importing('@tanstack/vue-query'),
    violation: violates('R1', IMPORT, 'R4'),
  },
  {
    title: 'shared/lib が生成コードを import',
    path: 'src/shared/lib/sample.ts',
    code: importing('@/admin/api/generated/client.gen'),
    violation: violates('R1', IMPORT, '依存ルール'),
  },

  // ── R2: 生成コードは admin/api の中だけ。外は公開口 @/admin/api から
  {
    title: 'components が生成コードを import',
    path: 'src/admin/components/x/sample.ts',
    code: importing('@/admin/api/generated/client.gen'),
    violation: violates('R2', IMPORT),
  },
  {
    title: 'queries が generated ディレクトリを import',
    path: 'src/admin/queries/sample.ts',
    code: importing('@/admin/api/generated'),
    violation: violates('R2', IMPORT),
  },
  {
    title: 'queries が公開口以外の深い import(errors)をする',
    path: 'src/admin/queries/sample.ts',
    code: importing('@/admin/api/errors/toApiError'),
    violation: violates('R2', IMPORT),
  },
  {
    title: 'テストが生成コードを @/ で import',
    path: 'tests/support/sample.ts',
    code: importing('@/admin/api/generated/client.gen'),
    violation: violates('R2', IMPORT),
  },
  {
    title: 'テストが生成コードを相対パスで import',
    path: 'tests/support/sample.ts',
    code: importing('../../src/admin/api/generated/client.gen'),
    violation: violates('R2', IMPORT, '相対パス'),
  },
  {
    title: 'テストが生成コードを動的 import',
    path: 'tests/support/sample.ts',
    code: `export const load = () => import('../../src/admin/api/generated/client.gen')\n`,
    violation: violates('R2', SYNTAX),
  },
  {
    title: 'テストが公開口の型だけを import(許される)',
    path: 'tests/support/sample.ts',
    code: importingType('@/admin/api'),
  },
  {
    title: 'admin/api の中での ./generated の import(許される)',
    path: 'src/admin/api/sample.ts',
    code: importing('./generated/client.gen'),
  },
  {
    title: 'admin/api の中での @/ 形式の generated の import(許される)',
    path: 'src/admin/api/sample.ts',
    code: importing('@/admin/api/generated'),
  },
  {
    title: 'テストの中の admin/api の ./generated の import(許される)',
    path: 'src/admin/api/errors/sample.contract.test.ts',
    code: importing('../generated/types.gen'),
  },
  {
    title: 'queries が公開口 @/admin/api を import(許される)',
    path: 'src/admin/queries/sample.ts',
    code: importing('@/admin/api'),
  },

  // ── R3: HTTP の入口は admin/api と shared/api
  {
    title: 'lib が fetch を呼ぶ',
    path: 'src/admin/lib/sample.ts',
    code: `export const response = fetch('/x')\n`,
    violation: violates('R3', GLOBALS),
  },
  {
    title: 'lib が XMLHttpRequest を使う',
    path: 'src/admin/lib/sample.ts',
    code: `export const request = new XMLHttpRequest()\n`,
    violation: violates('R3', GLOBALS),
  },
  {
    title: 'lib が window.fetch を参照',
    path: 'src/admin/lib/sample.ts',
    code: `export const request = window.fetch\n`,
    violation: violates('R3', PROPERTIES),
  },
  {
    title: 'features の .vue が fetch を呼ぶ',
    path: 'src/admin/features/jobs/pages/SampleJobPage.vue',
    code: vueFile(`const response = fetch('/x')\nvoid response`),
    violation: violates('R3', GLOBALS),
  },
  {
    title: "lib が文字列 '/api/admin/v1' を持つ",
    path: 'src/admin/lib/sample.ts',
    code: `export const base = '/api/admin/v1/jobs'\n`,
    violation: violates('R3', SYNTAX),
  },
  {
    title: "lib がテンプレートリテラルに '/api/admin/v1' を持つ",
    path: 'src/admin/lib/sample.ts',
    code: 'export const url = `/api/admin/v1/${1}`\n',
    violation: violates('R3', SYNTAX),
  },
  {
    title: 'lib が @hey-api/* を import',
    path: 'src/admin/lib/sample.ts',
    code: importing('@hey-api/client-fetch'),
    violation: violates('R3', IMPORT),
  },
  {
    title: 'テストが @hey-api/* を import',
    path: 'src/admin/lib/sample.test.ts',
    code: importing('@hey-api/client-fetch'),
    violation: violates('R3', IMPORT),
  },
  {
    title: 'テストが fetch を呼ぶ',
    path: 'tests/support/sample.ts',
    code: `export const response = fetch('/x')\n`,
    violation: violates('R3', GLOBALS),
  },
  {
    title: 'admin/api が fetch と文字列 /api/admin/v1 を使う(許される)',
    path: 'src/admin/api/sample.ts',
    code: `export const response = fetch('/api/admin/v1')\n`,
  },
  {
    title: 'shared/api が fetch と文字列 /api/admin/v1 を使う(許される)',
    path: 'src/shared/api/sample.ts',
    code: `export const response = fetch('/api/admin/v1')\n`,
  },
  {
    title: 'テストが fetch を差し替え、モックのパスを書く(許される)',
    path: 'tests/support/sample.ts',
    code: `globalThis.fetch = (() => Promise.resolve(new Response())) as typeof fetch\nexport const pattern = '**/api/admin/v1/**'\n`,
  },

  // ── R4: vue-query は queries と setupQuery.ts だけ(型は useViewState.ts でも可)
  {
    title: 'features が vue-query を import',
    path: 'src/admin/features/jobs/sample.ts',
    code: importing('@tanstack/vue-query'),
    violation: violates('R4', IMPORT),
  },
  {
    title: 'composables(useViewState.ts 以外)が vue-query の型を import',
    path: 'src/admin/composables/sample.ts',
    code: importingType('@tanstack/vue-query'),
    violation: violates('R4', IMPORT),
  },
  {
    title: 'admin/api が vue-query を import',
    path: 'src/admin/api/sample.ts',
    code: importing('@tanstack/vue-query'),
    violation: violates('R4', IMPORT),
  },
  {
    title: 'useViewState.ts が vue-query の型を import(許される)',
    path: 'src/admin/composables/useViewState.ts',
    code: importingType('@tanstack/vue-query'),
  },
  {
    title: 'useViewState.ts が vue-query の値を import',
    path: 'src/admin/composables/useViewState.ts',
    code: importing('@tanstack/vue-query'),
    violation: violates('R4', IMPORT),
  },
  {
    title: 'queries が vue-query を import(許される)',
    path: 'src/admin/queries/sample.ts',
    code: importing('@tanstack/vue-query'),
  },
  {
    title: 'app/setupQuery.ts が vue-query を import(許される)',
    path: 'src/admin/app/setupQuery.ts',
    code: importing('@tanstack/vue-query'),
  },
  {
    title: 'app/setupRouter.ts が vue-query を import',
    path: 'src/admin/app/setupRouter.ts',
    code: importing('@tanstack/vue-query'),
    violation: violates('R4', IMPORT),
  },

  // ── R5: lib は純粋(型は @/admin/api から可。vue は import type だけ)
  {
    title: 'lib が vue の値を import',
    path: 'src/admin/lib/sample.ts',
    code: importing('vue'),
    violation: violates('R5', IMPORT),
  },
  {
    title: 'lib が vue の型(InjectionKey)を import(許される)',
    path: 'src/admin/lib/sample.ts',
    code: importingType('vue'),
  },
  {
    title: 'lib が vue-router を import',
    path: 'src/admin/lib/sample.ts',
    code: importing('vue-router'),
    violation: violates('R5', IMPORT),
  },
  {
    title: 'lib が vuetify を import',
    path: 'src/admin/lib/sample.ts',
    code: importing('vuetify/components'),
    violation: violates('R5', IMPORT, 'R13'),
  },
  {
    title: 'lib が .vue を import',
    path: 'src/admin/lib/sample.ts',
    code: importing('@/shared/ui/StatusTag.vue'),
    violation: violates('R5', IMPORT),
  },
  {
    title: 'lib が queries を import',
    path: 'src/admin/lib/sample.ts',
    code: importing('@/admin/queries/jobs'),
    violation: violates('R5', IMPORT),
  },
  {
    title: 'lib が公開口の値を import',
    path: 'src/admin/lib/sample.ts',
    code: importing('@/admin/api'),
    violation: violates('R5', IMPORT),
  },
  {
    title: 'lib が公開口の型を import(許される)',
    path: 'src/admin/lib/sample.ts',
    code: importingType('@/admin/api'),
  },

  // ── R6: queries は UI を知らない
  {
    title: 'queries が vue-router を import',
    path: 'src/admin/queries/sample.ts',
    code: importing('vue-router'),
    violation: violates('R6', IMPORT),
  },
  {
    title: 'queries が components を import',
    path: 'src/admin/queries/sample.ts',
    code: importing('@/admin/components/a'),
    violation: violates('R6', IMPORT),
  },
  {
    title: 'queries が vuetify を import',
    path: 'src/admin/queries/sample.ts',
    code: importing('vuetify/components'),
    violation: violates('R6', IMPORT, 'R13'),
  },
  {
    title: 'queries が features を import',
    path: 'src/admin/queries/sample.ts',
    code: importing('@/admin/features/jobs/a'),
    violation: violates('R6', IMPORT),
  },

  // ── R7: components・templates はデータ取得を知らない
  {
    title: 'components が queries を import',
    path: 'src/admin/components/sample.ts',
    code: importing('@/admin/queries/jobs'),
    violation: violates('R7', IMPORT),
  },
  {
    title: 'components が公開口の値を import',
    path: 'src/admin/components/sample.ts',
    code: importing('@/admin/api'),
    violation: violates('R7', IMPORT),
  },
  {
    title: 'components が公開口の型を import(許される)',
    path: 'src/admin/components/sample.ts',
    code: importingType('@/admin/api'),
  },
  {
    title: 'templates が vue-router を import',
    path: 'src/admin/templates/sample.ts',
    code: importing('vue-router'),
    violation: violates('R7', IMPORT),
  },
  {
    title: 'templates が shell を import',
    path: 'src/admin/templates/sample.ts',
    code: importing('@/admin/shell/a'),
    violation: violates('R7', IMPORT),
  },
  {
    title: 'templates が components(同じ層)を import',
    path: 'src/admin/templates/sample.ts',
    code: importing('@/admin/components/a'),
    violation: violates('R7', IMPORT),
  },
  {
    title: 'components が型だけ vuetify から import(許される)',
    path: 'src/admin/components/sample.ts',
    code: importingType('vuetify/components'),
  },

  // ── R8: features どうし・router・app を import しない
  {
    title: 'features が他の feature を import',
    path: 'src/admin/features/jobs/sample.ts',
    code: importing('@/admin/features/sources/a'),
    violation: violates('R8', IMPORT),
  },
  {
    title: 'features が router を import',
    path: 'src/admin/features/jobs/sample.ts',
    code: importing('@/admin/router'),
    violation: violates('R8', IMPORT),
  },
  {
    title: 'features が shell を import(設計 1.2 の入力に無い)',
    path: 'src/admin/features/jobs/sample.ts',
    code: importing('@/admin/shell/a'),
    violation: violates('R8', IMPORT, '依存ルール'),
  },
  {
    title:
      'features が queries・dialogs・templates・components・自分の feature を import(許される)',
    path: 'src/admin/features/jobs/sample.ts',
    code: [
      `import { a } from '@/admin/queries/jobs'`,
      `import { b } from '@/admin/dialogs/job-cancel/a'`,
      `import { c } from '@/admin/templates/a'`,
      `import { d } from '@/admin/components/a'`,
      `import { e } from '@/admin/features/jobs/b'`,
      `export { a, b, c, d, e }`,
      '',
    ].join('\n'),
  },

  // ── R9: dialogs は features・shell・router・app を import しない。queries は mutations だけ
  {
    title: 'dialogs が features を import',
    path: 'src/admin/dialogs/sample.ts',
    code: importing('@/admin/features/jobs/a'),
    violation: violates('R9', IMPORT),
  },
  {
    title: 'dialogs が queries の読み取りを import',
    path: 'src/admin/dialogs/sample.ts',
    code: importing('@/admin/queries/jobs'),
    violation: violates('R9', IMPORT),
  },
  {
    title: 'dialogs が queries/mutations を import(許される)',
    path: 'src/admin/dialogs/sample.ts',
    code: importing('@/admin/queries/mutations/a'),
  },

  // ── R10: shell は features・dialogs・app を import しない。queries は meta だけ
  {
    title: 'shell が dialogs を import',
    path: 'src/admin/shell/sample.ts',
    code: importing('@/admin/dialogs/a'),
    violation: violates('R10', IMPORT),
  },
  {
    title: 'shell が queries の meta 以外を import',
    path: 'src/admin/shell/sample.ts',
    code: importing('@/admin/queries/jobs'),
    violation: violates('R10', IMPORT),
  },
  {
    title: 'shell が queries/meta・composables・vue-router を import(許される)',
    path: 'src/admin/shell/sample.ts',
    code: [
      `import { a } from '@/admin/queries/meta'`,
      `import { b } from '@/admin/composables/useBreadcrumbs'`,
      `import { c } from 'vue-router'`,
      `export { a, b, c }`,
      '',
    ].join('\n'),
  },

  // ── R11: router は features のページ・templates・lib だけ。queries・shell・app は import しない
  {
    title: 'router が queries を import',
    path: 'src/admin/router/sample.ts',
    code: importing('@/admin/queries/meta'),
    violation: violates('R11', IMPORT),
  },
  {
    title: 'router が shell を import',
    path: 'src/admin/router/sample.ts',
    code: importing('@/admin/shell/a'),
    violation: violates('R11', IMPORT),
  },
  {
    title: 'router が components を import(設計 R11 の入力に無い)',
    path: 'src/admin/router/sample.ts',
    code: importing('@/admin/components/a'),
    violation: violates('R11', IMPORT),
  },
  {
    title: 'router が features のページ・templates・lib を import(許される)',
    path: 'src/admin/router/sample.ts',
    code: [
      `import { a } from '@/admin/features/jobs/pages/JobsListPage.vue'`,
      `import { b } from '@/admin/templates/ListPage.vue'`,
      `import { c } from '@/admin/lib/routeNames'`,
      `export { a, b, c }`,
      '',
    ].join('\n'),
  },

  // ── R12: @mdi/js は shared/theme/icons.ts だけ。@mdi/font は禁止
  {
    title: 'icons.ts 以外が @mdi/js を import',
    path: 'src/shared/theme/sample.ts',
    code: importing('@mdi/js'),
    violation: violates('R12', IMPORT),
  },
  {
    title: '@mdi/font を import',
    path: 'src/admin/lib/sample.ts',
    code: `import '@mdi/font/css/materialdesignicons.css'\n`,
    violation: violates('R12', IMPORT),
  },
  {
    title: 'icons.ts が @mdi/js を import(許される)',
    path: 'src/shared/theme/icons.ts',
    code: importing('@mdi/js'),
  },

  // ── R13: vuetify の部品は .vue だけ。createVuetify は setupVuetify.ts だけ
  {
    title: 'admin/api が vuetify を import',
    path: 'src/admin/api/sample.ts',
    code: importing('vuetify/components'),
    violation: violates('R13', IMPORT),
  },
  {
    title: 'composables が vuetify を import',
    path: 'src/admin/composables/sample.ts',
    code: importing('vuetify'),
    violation: violates('R13', IMPORT),
  },
  {
    title: 'components の .ts が vuetify の値を import',
    path: 'src/admin/components/sample.ts',
    code: importing('vuetify/components'),
    violation: violates('R13', IMPORT),
  },
  {
    title: 'router が vuetify を import(.vue も不可。R13 の列挙に無い)',
    path: 'src/admin/router/SampleRoutePage.vue',
    code: vueFile(`import { VBtn } from 'vuetify/components'\nvoid VBtn`),
    violation: violates('R13', IMPORT),
  },
  {
    title: 'app の .vue が vuetify を import(R13 の列挙に無い)',
    path: 'src/admin/app/SampleApp.vue',
    code: vueFile(`import { VBtn } from 'vuetify/components'\nvoid VBtn`),
    violation: violates('R13', IMPORT),
  },
  {
    title: 'features の .vue が createVuetify を import',
    path: 'src/admin/features/jobs/pages/SampleJobPage.vue',
    code: vueFile(`import { createVuetify } from 'vuetify'\nvoid createVuetify`),
    violation: violates('R13', IMPORT),
  },
  {
    title: 'app の setupVuetify.ts 以外が createVuetify を import',
    path: 'src/admin/app/sample.ts',
    code: importing('vuetify'),
    violation: violates('R13', IMPORT),
  },
  {
    title: 'features の .vue が vuetify/styles を import',
    path: 'src/admin/features/jobs/pages/SampleJobPage.vue',
    code: vueFile(`import 'vuetify/styles'`),
    violation: violates('R13', IMPORT),
  },
  {
    title: 'features の .vue が vuetify の部品を import(許される)',
    path: 'src/admin/features/jobs/pages/SampleJobPage.vue',
    code: vueFile(`import { VBtn } from 'vuetify/components'\nvoid VBtn`),
  },
  {
    title: 'setupVuetify.ts が createVuetify を import(許される)',
    path: 'src/admin/app/setupVuetify.ts',
    code: importing('vuetify'),
  },
  {
    title: 'main.ts が vuetify/styles を import(許される)',
    path: 'src/main.ts',
    code: `import 'vuetify/styles'\n`,
  },
  {
    title: 'main.ts が vuetify の部品を import',
    path: 'src/main.ts',
    code: importing('vuetify/components'),
    violation: violates('R13', IMPORT),
  },

  // ── R14: localStorage・sessionStorage を使わない
  {
    title: 'localStorage を使う',
    path: 'src/admin/lib/sample.ts',
    code: `export const value = localStorage.getItem('a')\n`,
    violation: violates('R14', GLOBALS),
  },
  {
    title: 'window.sessionStorage を使う',
    path: 'src/admin/lib/sample.ts',
    code: `export const value = window.sessionStorage\n`,
    violation: violates('R14', PROPERTIES),
  },

  // ── R15: admin/app を import するのは main.ts だけ
  {
    title: 'features が admin/app を import',
    path: 'src/admin/features/jobs/sample.ts',
    code: importing('@/admin/app/App.vue'),
    // メッセージの番号は、import する側のゾーン(features は R8)のもの。
    violation: violates('R15', IMPORT, 'import できない'),
  },
  {
    title: 'main.ts が admin/app を import(許される)',
    path: 'src/main.ts',
    code: importing('@/admin/app/App.vue'),
  },
  {
    title: 'main.ts が router を import(設計 2.4: main.ts は admin/app だけ)',
    path: 'src/main.ts',
    code: importing('@/admin/router'),
    violation: violates('R15', IMPORT),
  },

  // ── R16: composables は queries・components などを import しない
  {
    title: 'composables が queries を import',
    path: 'src/admin/composables/sample.ts',
    code: importing('@/admin/queries/jobs'),
    violation: violates('R16', IMPORT),
  },

  // ── R17: admin/api は admin/ 内の他モジュールを import しない
  {
    title: 'admin/api が lib を import',
    path: 'src/admin/api/sample.ts',
    code: importing('@/admin/lib/a'),
    violation: violates('R17', IMPORT),
  },
  {
    title: 'admin/api が shared/lib を import',
    path: 'src/admin/api/sample.ts',
    code: importing('@/shared/lib/a'),
    violation: violates('R17', IMPORT),
  },
  {
    title: 'admin/api が shared/api を import(許される)',
    path: 'src/admin/api/sample.ts',
    code: importing('@/shared/api/a'),
  },

  // ── 親ディレクトリへの相対 import(設計に無い追加規則。層をまたぐ回避を止める)
  {
    title: '../ の相対 import',
    path: 'src/admin/lib/sample.ts',
    code: importing('../queries/a'),
    violation: violates('相対 import', IMPORT, '親ディレクトリ'),
  },
  {
    title: './../ の相対 import',
    path: 'src/admin/lib/sample.ts',
    code: importing('./../queries/a'),
    violation: violates('相対 import', IMPORT, '親ディレクトリ'),
  },
  {
    title: '.. だけの相対 import',
    path: 'src/admin/lib/sample.ts',
    code: importing('..'),
    violation: violates('相対 import', IMPORT, '親ディレクトリ'),
  },
  {
    title: '同じディレクトリの ./ の相対 import(許される)',
    path: 'src/admin/lib/sample.ts',
    code: importing('./other'),
  },
  {
    title: 'テストは ../ の相対 import をしてよい(許される)',
    path: 'src/admin/lib/sample.test.ts',
    code: importing('../../../tests/support/admin/fetchStub'),
  },

  // ── 動的 import・import.meta.glob(FMOD-P-17: すべて同期 import)
  {
    title: 'features が動的 import',
    path: 'src/admin/features/jobs/sample.ts',
    code: `export const load = () => import('./other')\n`,
    violation: violates('FMOD-P-17', SYNTAX, '動的 import'),
  },
  {
    title: 'router が動的 import(.vue のルート遅延読み込み)',
    path: 'src/admin/router/sample.ts',
    code: `export const load = () => import('@/admin/features/jobs/pages/JobsListPage.vue')\n`,
    violation: violates('FMOD-P-17', SYNTAX, '動的 import'),
  },
  {
    title: 'main.ts が動的 import',
    path: 'src/main.ts',
    code: `export const load = () => import('./other')\n`,
    violation: violates('FMOD-P-17', SYNTAX, '動的 import'),
  },
  {
    title: 'admin/api が動的 import',
    path: 'src/admin/api/sample.ts',
    code: `export const load = () => import('./other')\n`,
    violation: violates('FMOD-P-17', SYNTAX, '動的 import'),
  },
  {
    title: 'import.meta.glob',
    path: 'src/admin/features/jobs/sample.ts',
    code: `export const modules = import.meta.glob('./pages/*.vue')\n`,
    violation: violates('FMOD-P-17', SYNTAX, 'import.meta.glob'),
  },
  {
    title: 'import.meta.globEager',
    path: 'src/admin/lib/sample.ts',
    code: `export const modules = import.meta.globEager('./*.ts')\n`,
    violation: violates('FMOD-P-17', SYNTAX, 'import.meta.glob'),
  },
  {
    title: 'テストは動的 import をしてよい(許される)',
    path: 'tests/support/sample.ts',
    code: `export const load = () => import('./other')\n`,
  },

  // ── ゾーンに属さないファイル: 最も厳しい規則を掛け、ファイルがあること自体を違反にする
  {
    title: '未所属のディレクトリ(admin/foo)',
    path: 'src/admin/foo/sample.ts',
    code: `export const a = 1\n`,
    violation: violates('未所属', SYNTAX, 'ゾーン'),
  },
  {
    title: '未所属のディレクトリ(shared/foo)',
    path: 'src/shared/foo/sample.ts',
    code: `export const a = 1\n`,
    violation: violates('未所属', SYNTAX, 'ゾーン'),
  },
  {
    title: 'features 直下のファイル',
    path: 'src/admin/features/sample.ts',
    code: `export const a = 1\n`,
    violation: violates('未所属', SYNTAX, 'ゾーン'),
  },
  {
    title: 'FEATURES に無い feature',
    path: 'src/admin/features/unknown/sample.ts',
    code: `export const a = 1\n`,
    violation: violates('未所属', SYNTAX, 'ゾーン'),
  },
  {
    title: 'lib の .vue',
    path: 'src/admin/lib/Sample.vue',
    code: vueFile(`const a = 1\nvoid a`),
    violation: violates('未所属', SYNTAX, 'ゾーン'),
  },
  {
    title: 'queries の .vue',
    path: 'src/admin/queries/Sample.vue',
    code: vueFile(`const a = 1\nvoid a`),
    violation: violates('未所属', SYNTAX, 'ゾーン'),
  },
  {
    title: 'shared/api の .vue',
    path: 'src/shared/api/Sample.vue',
    code: vueFile(`const a = 1\nvoid a`),
    violation: violates('未所属', SYNTAX, 'ゾーン'),
  },
  {
    title: '未所属のファイルでの import の違反も止める(最も厳しい規則)',
    path: 'src/admin/foo/sample.ts',
    code: importing('@/admin/lib/a'),
    violation: violates('未所属', IMPORT, '依存ルール'),
  },

  // ── import type の副作用(verbatimModuleSyntax)
  {
    title: 'import { type X } は副作用 import として残る',
    path: 'src/admin/lib/sample.ts',
    code: `import { type X } from 'vue'\nexport type Y = X\n`,
    violation: violates('型の import', '@typescript-eslint/no-import-type-side-effects', 'import'),
  },
  // ── src/ は Node の API(process・Buffer)を使わない(tsconfig.app.json は Node の型を持たない)
  {
    title: 'src の lib が process を使う',
    path: 'src/admin/lib/sample.ts',
    code: `export const mode = process.env.NODE_ENV\n`,
    violation: violates('Node API', GLOBALS, 'process'),
  },
  {
    title: 'src の features の .vue が Buffer を使う',
    path: 'src/admin/features/jobs/pages/SampleJobPage.vue',
    code: vueFile(`const bytes = Buffer.from('a')\nvoid bytes`),
    violation: violates('Node API', GLOBALS, 'Buffer'),
  },
  {
    title: 'main.ts が process を使う',
    path: 'src/main.ts',
    code: `export const mode = process.env.NODE_ENV\n`,
    violation: violates('Node API', GLOBALS, 'process'),
  },
  {
    title: 'テストは process を使ってよい(許される)',
    path: 'src/admin/lib/sample.test.ts',
    code: `export const dir = process.cwd()\n`,
  },
  {
    title: 'tests/ は process を使ってよい(許される)',
    path: 'tests/support/sample.ts',
    code: `export const dir = process.cwd()\n`,
  },
  {
    title: 'vite.config.ts など src 外の設定ファイルは process を使ってよい(許される)',
    path: 'vite.config.ts',
    code: `export const target = process.env.LORELEY_DEV_API_TARGET\n`,
  },

  // ── タイマーは window.setTimeout / window.setInterval で書く(戻り値の型を number にそろえる)
  {
    title: 'src の lib が素の setTimeout を使う',
    path: 'src/admin/lib/sample.ts',
    code: `export const timer = setTimeout(() => {}, 1)\n`,
    violation: violates('タイマー', GLOBALS, 'window.setTimeout'),
  },
  {
    title: 'src の composables が素の setInterval を使う',
    path: 'src/admin/composables/sample.ts',
    code: `export const timer = setInterval(() => {}, 1)\n`,
    violation: violates('タイマー', GLOBALS, 'window.setTimeout'),
  },
  {
    title: 'src の features の .vue が素の setTimeout を使う',
    path: 'src/admin/features/jobs/pages/SampleJobPage.vue',
    code: vueFile(`const timer = setTimeout(() => {}, 1)\nvoid timer`),
    violation: violates('タイマー', GLOBALS, 'window.setTimeout'),
  },
  {
    title: 'main.ts が素の setTimeout を使う',
    path: 'src/main.ts',
    code: `export const timer = setTimeout(() => {}, 1)\n`,
    violation: violates('タイマー', GLOBALS, 'window.setTimeout'),
  },
  {
    title: 'src の lib が globalThis.setTimeout を使う',
    path: 'src/admin/lib/sample.ts',
    code: `export const timer = globalThis.setTimeout(() => {}, 1)\n`,
    violation: violates('タイマー', PROPERTIES, 'window.setTimeout'),
  },
  {
    title: 'src の lib が globalThis.setInterval を使う',
    path: 'src/admin/lib/sample.ts',
    code: `export const timer = globalThis.setInterval(() => {}, 1)\n`,
    violation: violates('タイマー', PROPERTIES, 'window.setTimeout'),
  },
  {
    title: 'window.setTimeout は使ってよい(許される)',
    path: 'src/admin/lib/sample.ts',
    code: `export const timer = window.setTimeout(() => {}, 1)\n`,
  },
  {
    title: 'window.setInterval は使ってよい(許される)',
    path: 'src/admin/composables/sample.ts',
    code: `export const timer = window.setInterval(() => {}, 1)\n`,
  },
  {
    title: 'テストは素の setTimeout を使ってよい(許される)',
    path: 'src/admin/lib/sample.test.ts',
    code: `export const timer = setTimeout(() => {}, 1)\n`,
  },
  {
    title: 'tests/ は素の setTimeout を使ってよい(許される)',
    path: 'tests/support/sample.ts',
    code: `export const timer = setTimeout(() => {}, 1)\n`,
  },

  // ── テストの相対 import: admin/api の中身は禁止(公開口そのものは可)
  {
    title: 'テストが admin/api/errors を相対パスで import',
    path: 'tests/support/sample.ts',
    code: importing('../../src/admin/api/errors/toApiError'),
    violation: violates('R2', IMPORT, '相対パス'),
  },
  {
    title: 'テストが admin/api/index を相対パスで import',
    path: 'tests/support/sample.ts',
    code: importing('../../src/admin/api/index'),
    violation: violates('R2', IMPORT, '相対パス'),
  },
  {
    title: 'テストが公開口 admin/api 自身を相対パスで import(許される)',
    path: 'tests/support/sample.ts',
    code: importing('../../src/admin/api'),
  },

  // ── tests/support/shared/ の依存の制限(F 6 章の注記。R 番号なし): admin 固有のものに依存しない
  {
    title: 'shared が tests/support/admin/ を相対パスで import',
    path: 'tests/support/shared/sample.ts',
    code: importing('../admin/mount'),
    violation: violates(SHARED_SUPPORT, IMPORT, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が tests/support/admin/ の型を相対パスで import',
    path: 'tests/support/shared/sample.ts',
    code: importingType('../admin/fixtures/jobs'),
    violation: violates(SHARED_SUPPORT, IMPORT, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が tests/support/admin/ から re-export',
    path: 'tests/support/shared/sample.ts',
    code: `export { x } from '../admin/mount'\n`,
    violation: violates(SHARED_SUPPORT, IMPORT, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が tests/e2e/admin/ を相対パスで import',
    path: 'tests/support/shared/sample.ts',
    code: importing('../../e2e/admin/jobs/jobsHelpers'),
    violation: violates(SHARED_SUPPORT, IMPORT, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が shared の中の admin ディレクトリを import',
    path: 'tests/support/shared/sample.ts',
    code: importing('./admin/x'),
    violation: violates(SHARED_SUPPORT, IMPORT, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が src/admin/ を相対パスで import',
    path: 'tests/support/shared/sample.ts',
    code: importing('../../../src/admin/lib/viewState'),
    violation: violates(SHARED_SUPPORT, IMPORT, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が src/admin/api(公開口)の型を相対パスで import',
    path: 'tests/support/shared/sample.ts',
    code: importingType('../../../src/admin/api'),
    violation: violates(SHARED_SUPPORT, IMPORT, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が @/admin/** を import',
    path: 'tests/support/shared/sample.ts',
    code: importing('@/admin/lib/viewState'),
    violation: violates(SHARED_SUPPORT, IMPORT, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が @/admin を import',
    path: 'tests/support/shared/sample.ts',
    code: importing('@/admin'),
    violation: violates(SHARED_SUPPORT, IMPORT, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が公開口 @/admin/api の型だけを import',
    path: 'tests/support/shared/sample.ts',
    code: importingType('@/admin/api'),
    violation: violates(SHARED_SUPPORT, IMPORT, '公開口 @/admin/api の型も使えません'),
  },
  {
    title: 'shared の *.test.ts が @/admin/** を import',
    path: 'tests/support/shared/sample.test.ts',
    code: importing('@/admin/lib/viewState'),
    violation: violates(SHARED_SUPPORT, IMPORT, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が tests/support/admin/ を動的 import',
    path: 'tests/support/shared/sample.ts',
    code: `export const load = () => import('../admin/mount')\n`,
    violation: violates(SHARED_SUPPORT, SYNTAX, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が src/admin/ を相対パスで動的 import',
    path: 'tests/support/shared/sample.ts',
    code: `export const load = () => import('../../../src/admin/lib/viewState')\n`,
    violation: violates(SHARED_SUPPORT, SYNTAX, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が @/admin/** を動的 import',
    path: 'tests/support/shared/sample.ts',
    code: `export const load = () => import('@/admin/lib/viewState')\n`,
    violation: violates(SHARED_SUPPORT, SYNTAX, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が @/admin を動的 import',
    path: 'tests/support/shared/sample.ts',
    code: `export const load = () => import('@/admin')\n`,
    violation: violates(SHARED_SUPPORT, SYNTAX, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: "shared が文字列 '/api/admin/v1' を持つ",
    path: 'tests/support/shared/sample.ts',
    code: `export const base = '/api/admin/v1/jobs'\n`,
    violation: violates(SHARED_SUPPORT, SYNTAX, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: "shared がテンプレートリテラルに '/api/admin/v1' を持つ",
    path: 'tests/support/shared/sample.ts',
    code: 'export const url = `/api/admin/v1/${1}`\n',
    violation: violates(SHARED_SUPPORT, SYNTAX, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: "shared がテンプレートリテラルの途中に '/api/admin/v1' を持つ",
    path: 'tests/support/shared/sample.ts',
    code: 'export const url = `http://localhost:15173/api/admin/v1/${1}`\n',
    violation: violates(SHARED_SUPPORT, SYNTAX, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared がモックのパス(**/api/admin/v1/**)を持つ',
    path: 'tests/support/shared/sample.ts',
    code: `export const pattern = '**/api/admin/v1/**'\n`,
    violation: violates(SHARED_SUPPORT, SYNTAX, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が型の位置の import() で @/admin/api を参照',
    path: 'tests/support/shared/sample.ts',
    code: `export type Status = import('@/admin/api').JobStatus\n`,
    violation: violates(SHARED_SUPPORT, SYNTAX, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が typeof import() で tests/support/admin/ を参照',
    path: 'tests/support/shared/sample.ts',
    code: `export type MountModule = typeof import('../admin/mount')\n`,
    violation: violates(SHARED_SUPPORT, SYNTAX, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が typeof import() で @/admin を参照',
    path: 'tests/support/shared/sample.ts',
    code: `export type AdminModule = typeof import('@/admin')\n`,
    violation: violates(SHARED_SUPPORT, SYNTAX, SHARED_SUPPORT_MESSAGE),
  },
  // tests の規則の引き継ぎ(shared の新しい規則の報告で通らないよう、R 番号を含むメッセージで判定する)
  {
    title: 'shared が生成コードを @/ で import(tests の規則を引き継ぐ)',
    path: 'tests/support/shared/sample.ts',
    code: importing('@/admin/api/generated/client.gen'),
    violation: violates('R2', IMPORT, '依存ルール(R2)'),
  },
  {
    title: 'shared が admin/api の中身を相対パスで import(tests の規則を引き継ぐ)',
    path: 'tests/support/shared/sample.ts',
    code: importing('../../../src/admin/api/errors/toApiError'),
    violation: violates('R2', IMPORT, '依存ルール(R2)'),
  },
  {
    title: 'shared が生成コードを動的 import(tests の規則を引き継ぐ)',
    path: 'tests/support/shared/sample.ts',
    code: `export const load = () => import('../../../src/admin/api/generated/client.gen')\n`,
    violation: violates('R2', SYNTAX, '依存ルール(R2)'),
  },
  {
    title: 'shared が @hey-api/* を import(tests の規則を引き継ぐ)',
    path: 'tests/support/shared/sample.ts',
    code: importing('@hey-api/client-fetch'),
    violation: violates('R3', IMPORT, '依存ルール(R3)'),
  },
  {
    title: 'shared が fetch を呼ぶ(tests の規則を引き継ぐ)',
    path: 'tests/support/shared/sample.ts',
    code: `export const response = fetch('/x')\n`,
    violation: violates('R3', GLOBALS, '依存ルール(R3)'),
  },
  {
    title: 'shared が XMLHttpRequest を使う(tests の規則を引き継ぐ)',
    path: 'tests/support/shared/sample.ts',
    code: `export const request = new XMLHttpRequest()\n`,
    violation: violates('R3', GLOBALS, '依存ルール(R3)'),
  },
  {
    title: 'shared が e2eServer.ts と同じ形の /admin/ を含む URL を持つ(許される)',
    path: 'tests/support/shared/sample.ts',
    code: "export const E2E_HOST = 'localhost:15173'\nexport const E2E_BASE_URL = `http://${E2E_HOST}/admin/`\n",
  },
  {
    title: 'shared が Admin API 以外の /admin/ を含む URL を持つ(許される)',
    path: 'tests/support/shared/sample.ts',
    code: `export const url = 'http://localhost:15173/admin/src/admin/api/index.ts'\n`,
  },
  {
    title: 'shared が shared の中を相対パスで import(許される)',
    path: 'tests/support/shared/sample.ts',
    code: importing('./unmockedApi'),
  },
  {
    title: 'shared が名前に admin を含むだけのファイルを import(許される)',
    path: 'tests/support/shared/sample.ts',
    code: importing('./adminLikeName'),
  },
  {
    title: 'shared が admin で終わるだけのディレクトリを import(許される)',
    path: 'tests/support/shared/sample.ts',
    code: importing('./sysadmin/x'),
  },
  {
    title: 'shared が shared の中を動的 import(許される)',
    path: 'tests/support/shared/sample.ts',
    code: `export const load = () => import('./unmockedApi')\n`,
  },
  {
    title: 'shared が外部パッケージを import(許される)',
    path: 'tests/support/shared/sample.ts',
    code: `import { test } from '@playwright/test'\nimport { QueryClient } from '@tanstack/vue-query'\nexport { test, QueryClient }\n`,
  },
  {
    title: 'shared が fetch を差し替える(許される)',
    path: 'tests/support/shared/sample.ts',
    code: `globalThis.fetch = (() => Promise.resolve(new Response())) as typeof fetch\n`,
  },
  {
    title: 'tests/support/admin/ が shared を import(許される)',
    path: 'tests/support/admin/sample.ts',
    code: importing('../shared/unmockedApi'),
  },
  {
    title: 'tests/support/admin/ は公開口の型とモックのパスを使ってよい(許される)',
    path: 'tests/support/admin/sample.ts',
    code: `${importingType('@/admin/api')}export const pattern = '**/api/admin/v1/**'\n`,
  },

  // tests/support/shared/ は search にも依存しない(Admin と対称。Search の依存の制限)
  {
    title: 'shared が @/search/** の型を import',
    path: 'tests/support/shared/sample.ts',
    code: importingType('@/search/api/generated/types.gen'),
    violation: violates(SHARED_SUPPORT, IMPORT, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が公開口 @/search/api の型だけを import',
    path: 'tests/support/shared/sample.ts',
    code: importingType('@/search/api'),
    violation: violates(SHARED_SUPPORT, IMPORT, '公開口 @/search/api の型も使えません'),
  },
  {
    title: 'shared が @/search を import',
    path: 'tests/support/shared/sample.ts',
    code: importing('@/search'),
    violation: violates(SHARED_SUPPORT, IMPORT, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が tests/support/search/ を相対パスで import',
    path: 'tests/support/shared/sample.ts',
    code: importing('../search/fixtures'),
    violation: violates(SHARED_SUPPORT, IMPORT, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が src/search/ の型を相対パスで import',
    path: 'tests/support/shared/sample.ts',
    code: importingType('../../../src/search/api'),
    violation: violates(SHARED_SUPPORT, IMPORT, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が tests/e2e/search/ を相対パスで import',
    path: 'tests/support/shared/sample.ts',
    code: importing('../../e2e/search/searchHelpers'),
    violation: violates(SHARED_SUPPORT, IMPORT, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が tests/support/search/ から re-export',
    path: 'tests/support/shared/sample.ts',
    code: `export { x } from '../search/mount'\n`,
    violation: violates(SHARED_SUPPORT, IMPORT, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が tests/support/search/ を動的 import',
    path: 'tests/support/shared/sample.ts',
    code: `export const load = () => import('../search/mount')\n`,
    violation: violates(SHARED_SUPPORT, SYNTAX, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が @/search/** を動的 import',
    path: 'tests/support/shared/sample.ts',
    code: `export const load = () => import('@/search/lib/keyword')\n`,
    violation: violates(SHARED_SUPPORT, SYNTAX, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が型の位置の import() で @/search/api を参照',
    path: 'tests/support/shared/sample.ts',
    code: `export type Item = import('@/search/api').DocumentSearchItem\n`,
    violation: violates(SHARED_SUPPORT, SYNTAX, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: 'shared が typeof import() で tests/support/search/ を参照',
    path: 'tests/support/shared/sample.ts',
    code: `export type MountModule = typeof import('../search/mount')\n`,
    violation: violates(SHARED_SUPPORT, SYNTAX, SHARED_SUPPORT_MESSAGE),
  },
  {
    title: "shared が文字列 '/api/search/v1' を持つ",
    path: 'tests/support/shared/sample.ts',
    code: `export const base = '/api/search/v1/documents'\n`,
    violation: violates(SHARED_SUPPORT, SYNTAX, "Search API のパス '/api/search/v1'"),
  },
  {
    title: "shared がテンプレートリテラルに '/api/search/v1' を持つ",
    path: 'tests/support/shared/sample.ts',
    code: 'export const url = `/api/search/v1/${1}`\n',
    violation: violates(SHARED_SUPPORT, SYNTAX, "Search API のパス '/api/search/v1'"),
  },
  {
    title: "shared がテンプレートリテラルの途中に '/api/search/v1' を持つ",
    path: 'tests/support/shared/sample.ts',
    code: 'export const url = `http://localhost:15174/api/search/v1/${1}`\n',
    violation: violates(SHARED_SUPPORT, SYNTAX, "Search API のパス '/api/search/v1'"),
  },
  {
    title: 'shared がモックのパス(**/api/search/v1/**)を持つ',
    path: 'tests/support/shared/sample.ts',
    code: `export const pattern = '**/api/search/v1/**'\n`,
    violation: violates(SHARED_SUPPORT, SYNTAX, "Search API のパス '/api/search/v1'"),
  },
  {
    title: 'shared が e2eServer.ts と同じ形の /search/ を含む URL を持つ(許される)',
    path: 'tests/support/shared/sample.ts',
    code: 'export const E2E_SEARCH_PORT = 15174\nexport const E2E_SEARCH_BASE_URL = `http://localhost:${E2E_SEARCH_PORT}/search/`\n',
  },
  {
    title: 'shared が Search API 以外の /search/ を含む URL を持つ(許される)',
    path: 'tests/support/shared/sample.ts',
    code: `export const url = 'http://localhost:15174/search/src/search/api/index.ts'\n`,
  },
  {
    title: 'shared が名前に search を含むだけのファイルを import(許される)',
    path: 'tests/support/shared/sample.ts',
    code: importing('./searchLikeName'),
  },
  {
    title: 'shared が search で終わるだけのディレクトリを import(許される)',
    path: 'tests/support/shared/sample.ts',
    code: importing('./research/x'),
  },
  {
    title: 'tests/support/search/ は公開口の型とモックのパスを使ってよい(許される)',
    path: 'tests/support/search/sample.ts',
    code: `${importingType('@/search/api')}export const pattern = '**/api/search/v1/**'\n`,
  },

  // ── 未所属: ts 以外の拡張子も対象(scss・css・画像などは対象外)
  {
    title: '未所属の .mts',
    path: 'src/admin/foo/sample.mts',
    code: `export const a = 1\n`,
    violation: violates('未所属', SYNTAX, 'ゾーン'),
  },
  {
    title: '未所属の .js',
    path: 'src/admin/lib/sample.js',
    code: `export const a = 1\n`,
    violation: violates('未所属', SYNTAX, 'ゾーン'),
  },

  // ══ Search(SFE 13 章)。F の R1・R3・R13・R15 の文言の変更(13.1)と SR-1〜10(13.2)
  // ── R1: shared は search/ も import しない
  {
    title: 'shared/lib が search/lib を import',
    path: 'src/shared/lib/sample.ts',
    code: importing('@/search/lib/a'),
    violation: violates('R1', IMPORT, '依存ルール(R1)'),
  },
  {
    title: 'shared/ui の .vue が search/assets の画像を import',
    path: 'src/shared/ui/SampleTag.vue',
    code: vueFile(`import url from '@/search/assets/mascot/x.jpg'\nvoid url`),
    violation: violates('R1', IMPORT, '依存ルール(R1)'),
  },
  {
    title: 'shared/api が公開口 @/search/api の型を import',
    path: 'src/shared/api/sample.ts',
    code: importingType('@/search/api'),
    violation: violates('R1', IMPORT, '依存ルール(R1)'),
  },

  // ── R3: HTTP の入口に search/api を足した。'/api/search/v1' は search/api の中だけ
  {
    title: 'search/lib が fetch を呼ぶ',
    path: 'src/search/lib/sample.ts',
    code: `export const response = fetch('/x')\n`,
    violation: violates('R3', GLOBALS),
  },
  {
    title: 'search/components の .vue が window.fetch を参照',
    path: 'src/search/components/SampleRow.vue',
    code: vueFile(`const request = window.fetch\nvoid request`),
    violation: violates('R3', PROPERTIES),
  },
  {
    title: 'search/queries が XMLHttpRequest を使う',
    path: 'src/search/queries/sample.ts',
    code: `export const request = new XMLHttpRequest()\n`,
    violation: violates('R3', GLOBALS),
  },
  {
    title: 'search/queries が @hey-api/* を import',
    path: 'src/search/queries/sample.ts',
    code: importing('@hey-api/client-fetch'),
    violation: violates('R3', IMPORT),
  },
  {
    title: "search/lib が文字列 '/api/search/v1' を持つ",
    path: 'src/search/lib/sample.ts',
    code: `export const base = '/api/search/v1/documents'\n`,
    violation: violates('R3', SYNTAX, '/api/search/v1'),
  },
  {
    title: "search/composables がテンプレートリテラルに '/api/search/v1' を持つ",
    path: 'src/search/composables/sample.ts',
    code: 'export const url = `/api/search/v1/${1}`\n',
    violation: violates('R3', SYNTAX, '/api/search/v1'),
  },
  {
    title: "shared/api が文字列 '/api/search/v1' を持つ",
    path: 'src/shared/api/sample.ts',
    code: `export const base = '/api/search/v1'\n`,
    violation: violates('R3', SYNTAX, '/api/search/v1'),
  },
  {
    title: "admin/api が文字列 '/api/search/v1' を持つ",
    path: 'src/admin/api/sample.ts',
    code: `export const base = '/api/search/v1'\n`,
    violation: violates('R3', SYNTAX, '/api/search/v1'),
  },
  {
    title: "search/api が文字列 '/api/admin/v1' を持つ",
    path: 'src/search/api/sample.ts',
    code: `export const base = '/api/admin/v1'\n`,
    violation: violates('R3', SYNTAX, '/api/admin/v1'),
  },
  {
    title: "search/api が fetch・@hey-api/*・文字列 '/api/search/v1' を使う(許される)",
    path: 'src/search/api/sample.ts',
    code: `import { x } from '@hey-api/client-fetch'\nexport { x }\nexport const response = fetch('/api/search/v1')\nexport const url = \`/api/search/v1/\${1}\`\n`,
  },
  {
    title: 'テストが Search API のモックのパスを書く(許される)',
    path: 'src/search/api/sample.test.ts',
    code: `export const pattern = '**/api/search/v1/**'\n`,
  },

  // ── R13: createVuetify は search/app/setupVuetify.ts でも可。Search の部品(vuetify)は components の .vue だけ
  {
    title: 'search/app/setupVuetify.ts が createVuetify を import(許される)',
    path: 'src/search/app/setupVuetify.ts',
    code: importing('vuetify'),
  },
  {
    title: 'search/app の setupVuetify.ts 以外が createVuetify を import',
    path: 'src/search/app/router.ts',
    code: importing('vuetify'),
    violation: violates('R13', IMPORT),
  },
  {
    title: 'search/app/App.vue が vuetify の部品を import(SFE 13.3 に無い)',
    path: 'src/search/app/App.vue',
    code: vueFile(`import { VApp } from 'vuetify/components'\nvoid VApp`),
    violation: violates('R13', IMPORT),
  },
  {
    title: 'search/components の .vue が vuetify の部品を import(許される)',
    path: 'src/search/components/SampleRow.vue',
    code: vueFile(`import { VBtn } from 'vuetify/components'\nvoid VBtn`),
  },
  {
    title: 'search/components の .vue が createVuetify を import',
    path: 'src/search/components/SampleRow.vue',
    code: vueFile(`import { createVuetify } from 'vuetify'\nvoid createVuetify`),
    violation: violates('R13', IMPORT, 'search/app/setupVuetify.ts'),
  },
  {
    title: 'search/components の .vue が vuetify/styles を import',
    path: 'src/search/components/SampleRow.vue',
    code: vueFile(`import 'vuetify/styles'`),
    violation: violates('R13', IMPORT),
  },
  {
    title: 'search/components の .ts が vuetify の値を import',
    path: 'src/search/components/sample.ts',
    code: importing('vuetify/components'),
    violation: violates('R13', IMPORT),
  },
  {
    title: 'search/components の .ts が vuetify の型を import(許される)',
    path: 'src/search/components/sample.ts',
    code: importingType('vuetify/components'),
  },
  {
    title: 'search/pages の .vue が vuetify の部品を import(SFE 13.3 に無い)',
    path: 'src/search/pages/SearchPage.vue',
    code: vueFile(`import { VBtn } from 'vuetify/components'\nvoid VBtn`),
    violation: violates('R13', IMPORT),
  },
  {
    title: 'search/main.ts が vuetify/styles を import(許される)',
    path: 'src/search/main.ts',
    code: `import 'vuetify/styles'\n`,
  },
  {
    title: 'search/main.ts が vuetify の部品を import',
    path: 'src/search/main.ts',
    code: importing('vuetify/components'),
    violation: violates('R13', IMPORT),
  },

  // ── R15: admin/app を import するのは Admin の src/main.ts だけ(search/main.ts は SR-1 で止まる)
  {
    title: 'search/main.ts が admin/app を import',
    path: 'src/search/main.ts',
    code: importing('@/admin/app/App.vue'),
    violation: violates('R15', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'Admin の main.ts が search/app を import',
    path: 'src/main.ts',
    code: importing('@/search/app/App.vue'),
    violation: violates('R15', IMPORT, SR1_MESSAGE),
  },

  // ── SR-1: admin/ と search/ は互いに import しない(型・MODULES に無い配下・相対 import も)
  {
    title: 'admin/lib が search/lib を import',
    path: 'src/admin/lib/sample.ts',
    code: importing('@/search/lib/a'),
    violation: violates('SR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'admin/components が公開口 @/search/api の型を import',
    path: 'src/admin/components/sample.ts',
    code: importingType('@/search/api'),
    violation: violates('SR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'admin/features の .vue が search/components を import',
    path: 'src/admin/features/jobs/pages/SampleJobPage.vue',
    code: vueFile(`import SearchForm from '@/search/components/SearchForm.vue'\nvoid SearchForm`),
    violation: violates('SR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'admin/components の .vue が search/assets の画像を import',
    path: 'src/admin/components/SampleCard.vue',
    code: vueFile(`import url from '@/search/assets/mascot/x.jpg'\nvoid url`),
    violation: violates('SR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'admin/app が @/search を import',
    path: 'src/admin/app/setupRouter.ts',
    code: importing('@/search'),
    violation: violates('SR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'Admin の main.ts が公開口 @/search/api を import',
    path: 'src/main.ts',
    code: importing('@/search/api'),
    violation: violates('SR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'search/components が admin/components を import',
    path: 'src/search/components/sample.ts',
    code: importing('@/admin/components/a'),
    violation: violates('SR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'search/lib が公開口 @/admin/api の型を import',
    path: 'src/search/lib/sample.ts',
    code: importingType('@/admin/api'),
    violation: violates('SR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'search/app が admin/app を import',
    path: 'src/search/app/router.ts',
    code: importing('@/admin/app/setupRouter'),
    violation: violates('SR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'search/api が admin/api の生成コードを import',
    path: 'src/search/api/sample.ts',
    code: importing('@/admin/api/generated/client.gen'),
    violation: violates('SR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'search/lib が admin/ を相対パスで import',
    path: 'src/search/lib/sample.ts',
    code: importing('../../admin/lib/a'),
    violation: violates('SR-1', IMPORT, '親ディレクトリ'),
  },
  {
    title: 'admin/lib が search/ を相対パスで import',
    path: 'src/admin/lib/sample.ts',
    code: importing('../../search/lib/a'),
    violation: violates('SR-1', IMPORT, '親ディレクトリ'),
  },
  {
    title: 'search/components の .vue が shared/ui の部品を import(許される)',
    path: 'src/search/components/SampleState.vue',
    code: vueFile(`import StateBlock from '@/shared/ui/StateBlock.vue'\nvoid StateBlock`),
  },

  // src/admin/・src/search/ の中のテストにも SR-1 を掛ける(テストはソースのゾーンに属さないので、別のゾーンで止める)
  {
    title: 'src/search/ のテストが @/admin/** を import',
    path: 'src/search/lib/sample.test.ts',
    code: importing('@/admin/lib/a'),
    violation: violates('SR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'src/search/ のテストが公開口 @/admin/api の型を import',
    path: 'src/search/queries/sample.test.ts',
    code: importingType('@/admin/api'),
    violation: violates('SR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'src/search/ のテストが tests/support/admin/ を相対パスで import',
    path: 'src/search/lib/sample.test.ts',
    code: importing('../../../tests/support/admin/mount'),
    violation: violates('SR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'src/search/ のテストが @/admin/** を動的 import',
    path: 'src/search/lib/sample.test.ts',
    code: `export const load = () => import('@/admin/lib/a')\n`,
    violation: violates('SR-1', SYNTAX, SR1_MESSAGE),
  },
  {
    title: 'src/admin/ のテストが @/search/** を import',
    path: 'src/admin/lib/sample.test.ts',
    code: importing('@/search/lib/a'),
    violation: violates('SR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'src/admin/ のテストが公開口 @/search/api の型を import',
    path: 'src/admin/api/sample.test.ts',
    code: importingType('@/search/api'),
    violation: violates('SR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'src/admin/ のテストが tests/support/search/ を相対パスで import',
    path: 'src/admin/lib/sample.test.ts',
    code: importing('../../../tests/support/search/mount'),
    violation: violates('SR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'src/admin/ のテストが型の位置の import() で @/search/** を参照',
    path: 'src/admin/lib/sample.test.ts',
    code: `export type A = import('@/search/lib/a').A\n`,
    violation: violates('SR-1', SYNTAX, SR1_MESSAGE),
  },
  {
    title: 'src/search/ のテストが admin/api の生成コードを import(tests の規則を引き継ぐ)',
    path: 'src/search/lib/sample.test.ts',
    code: importing('@/admin/api/generated/client.gen'),
    violation: violates('R2', IMPORT, '依存ルール(R2)'),
  },
  {
    title:
      'src/search/ のテストが自分・shared・tests/support/search/・公開口 @/search/api を使う(許される)',
    path: 'src/search/lib/sample.test.ts',
    code: [
      `import { a } from './keyword'`,
      `import { b } from '@/shared/lib/datetime'`,
      `import { c } from '../../../tests/support/search/mount'`,
      `import type { D } from '@/search/api'`,
      `export { a, b, c }`,
      `export type E = D`,
      '',
    ].join('\n'),
  },
  {
    title: 'src/admin/ のテストが名前に search を含むだけのファイルを import(許される)',
    path: 'src/admin/lib/sample.test.ts',
    code: importing('./searchParamsStub'),
  },

  // ── SR-2: search/api/generated は search/api の中だけ。外は公開口 @/search/api から
  {
    title: 'search/queries が search/api の generated を import',
    path: 'src/search/queries/sample.ts',
    code: importing('@/search/api/generated'),
    violation: violates('SR-2', IMPORT),
  },
  {
    title: 'search/queries が公開口以外の深い import(client)をする',
    path: 'src/search/queries/sample.ts',
    code: importing('@/search/api/client'),
    violation: violates('SR-2', IMPORT),
  },
  {
    title: 'search/lib が生成コードの型を import',
    path: 'src/search/lib/sample.ts',
    code: importingType('@/search/api/generated/types.gen'),
    violation: violates('SR-2', IMPORT),
  },
  {
    title: 'search/components が生成コードの型を import',
    path: 'src/search/components/sample.ts',
    code: importingType('@/search/api/generated/types.gen'),
    violation: violates('SR-2', IMPORT),
  },
  {
    title: 'search/app が生成コードを import',
    path: 'src/search/app/router.ts',
    code: importing('@/search/api/generated/sdk.gen'),
    violation: violates('SR-2', IMPORT),
  },
  {
    title: 'search/api の中での ./generated と @/search/api/generated の import(許される)',
    path: 'src/search/api/sample.ts',
    code: `import { a } from './generated/sdk.gen'\nimport { b } from '@/search/api/generated'\nexport { a, b }\n`,
  },
  {
    title: 'search/queries が公開口 @/search/api を import(許される)',
    path: 'src/search/queries/sample.ts',
    code: importing('@/search/api'),
  },
  // テストにも SR-2 を掛ける(F の R2 の Search 版)
  {
    title: 'search/queries のテストが生成コードを @/ で import',
    path: 'src/search/queries/sample.test.ts',
    code: importing('@/search/api/generated/sdk.gen'),
    violation: violates('SR-2', IMPORT, '依存ルール(SR-2)'),
  },
  {
    title: 'tests/support/search/ が生成コードの型を @/ で import',
    path: 'tests/support/search/sample.ts',
    code: importingType('@/search/api/generated/types.gen'),
    violation: violates('SR-2', IMPORT, '依存ルール(SR-2)'),
  },
  {
    title: 'tests/e2e/search/ が生成コードを @/ で import',
    path: 'tests/e2e/search/sample.ts',
    code: importing('@/search/api/generated/client.gen'),
    violation: violates('SR-2', IMPORT, '依存ルール(SR-2)'),
  },
  {
    title: 'テストが search/api の中身(client)を @/ で import',
    path: 'tests/support/sample.ts',
    code: importing('@/search/api/client'),
    violation: violates('SR-2', IMPORT, '依存ルール(SR-2)'),
  },
  {
    title: 'テストが生成コードを相対パスで import',
    path: 'tests/support/sample.ts',
    code: importing('../../src/search/api/generated/client.gen'),
    violation: violates('SR-2', IMPORT, '依存ルール(SR-2)'),
  },
  {
    title: 'テストが生成コードを動的 import',
    path: 'tests/support/sample.ts',
    code: `export const load = () => import('../../src/search/api/generated/client.gen')\n`,
    violation: violates('SR-2', SYNTAX, '依存ルール(SR-2)'),
  },
  {
    title: 'search/api の中のテストが ./generated を import(許される)',
    path: 'src/search/api/sample.test.ts',
    code: importing('./generated/client.gen'),
  },
  {
    title: 'テストが公開口 @/search/api を import(許される)',
    path: 'src/search/queries/sample.test.ts',
    code: importing('@/search/api'),
  },
  {
    title: 'tests/support/search/ が公開口 @/search/api の型を import(許される)',
    path: 'tests/support/search/sample.ts',
    code: importingType('@/search/api'),
  },

  // アプリ内の親ディレクトリへの相対パス(`../api/…`)でも、API の中身は import できない(SR-2 の相対パス版)
  {
    title: 'src/search/ のテストが親ディレクトリの api/generated を相対パスで import',
    path: 'src/search/queries/sample.test.ts',
    code: importing('../api/generated/client.gen'),
    violation: violates('SR-2', IMPORT, '依存ルール(SR-2)'),
  },
  {
    title: 'src/search/ のテストが親ディレクトリの api/generated を動的 import',
    path: 'src/search/queries/sample.test.ts',
    code: `export const load = () => import('../api/generated/sdk.gen')\n`,
    violation: violates('SR-2', SYNTAX, '依存ルール(SR-2)'),
  },
  {
    title: 'src/search/ のテストが 2 つ上の api/ の中身を相対パスで import',
    path: 'src/search/queries/mutations/sample.test.ts',
    code: importing('../../api/errors/toApiError'),
    violation: violates('SR-2', IMPORT, '依存ルール(SR-2)'),
  },
  {
    title: 'src/search/ のテストが同じ階層の api/ の中身を相対パスで動的 import',
    path: 'src/search/sample.test.ts',
    code: `export const load = () => import('./api/generated/sdk.gen')\n`,
    violation: violates('SR-2', SYNTAX, '依存ルール(SR-2)'),
  },
  {
    title: 'src/search/ のテストが公開口 ../api を相対パスで import(許される)',
    path: 'src/search/queries/sample.test.ts',
    code: importing('../api'),
  },
  {
    title: 'src/search/ のテストが公開口 ../api/index を相対パスで import(許される)',
    path: 'src/search/queries/sample.test.ts',
    code: importing('../api/index'),
  },
  {
    title: 'src/search/ のテストが公開口 ../api を動的 import(許される)',
    path: 'src/search/queries/sample.test.ts',
    code: `export const load = () => import('../api')\n`,
  },
  {
    title: 'src/search/api/ のテストが ../generated を import(許される)',
    path: 'src/search/api/errors/sample.test.ts',
    code: importing('../generated/types.gen'),
  },
  {
    title: 'src/search/api/ のテストが ./generated を動的 import(許される)',
    path: 'src/search/api/sample.test.ts',
    code: `export const load = () => import('./generated/client.gen')\n`,
  },

  // アプリ内の親ディレクトリへの相対パス(`../api/…`)でも、API の中身は import できない(R2 の相対パス版)
  {
    title: 'src/admin/ のテストが親ディレクトリの api/generated を相対パスで import',
    path: 'src/admin/queries/sample.test.ts',
    code: importing('../api/generated/client.gen'),
    violation: violates('R2', IMPORT, '依存ルール(R2)'),
  },
  {
    title: 'src/admin/ のテストが親ディレクトリの api/generated を動的 import',
    path: 'src/admin/queries/sample.test.ts',
    code: `export const load = () => import('../api/generated/sdk.gen')\n`,
    violation: violates('R2', SYNTAX, '依存ルール(R2)'),
  },
  {
    title: 'src/admin/ のテストが 2 つ上の api/ の中身を相対パスで import',
    path: 'src/admin/queries/mutations/sample.test.ts',
    code: importing('../../api/errors/toApiError'),
    violation: violates('R2', IMPORT, '依存ルール(R2)'),
  },
  {
    title: 'src/admin/ のテストが同じ階層の api/ の中身を相対パスで動的 import',
    path: 'src/admin/sample.test.ts',
    code: `export const load = () => import('./api/generated/sdk.gen')\n`,
    violation: violates('R2', SYNTAX, '依存ルール(R2)'),
  },
  {
    title: 'src/admin/ のテストが公開口 ../api を相対パスで import(許される)',
    path: 'src/admin/queries/sample.test.ts',
    code: importing('../api'),
  },
  {
    title: 'src/admin/ のテストが公開口 ../api/index を相対パスで import(許される)',
    path: 'src/admin/queries/sample.test.ts',
    code: importing('../api/index'),
  },
  {
    title: 'src/admin/ のテストが公開口 ../api を動的 import(許される)',
    path: 'src/admin/queries/sample.test.ts',
    code: `export const load = () => import('../api')\n`,
  },
  {
    title: 'src/admin/api/ のテストが ../generated を import(許される)',
    path: 'src/admin/api/errors/sample.test.ts',
    code: importing('../generated/types.gen'),
  },
  {
    title: 'src/admin/api/ のテストが ./generated を動的 import(許される)',
    path: 'src/admin/api/sample.test.ts',
    code: `export const load = () => import('./generated/client.gen')\n`,
  },
  {
    title: 'src/admin/ のテストが ../../api/client を相対パスで import',
    path: 'src/admin/queries/mutations/sample.test.ts',
    code: importing('../../api/client'),
    violation: violates('R2', IMPORT, '依存ルール(R2)'),
  },
  {
    title: 'src/search/ のテストが ../../api/client を相対パスで import',
    path: 'src/search/queries/mutations/sample.test.ts',
    code: importing('../../api/client'),
    violation: violates('SR-2', IMPORT, '依存ルール(SR-2)'),
  },

  // ── SR-3: vue-query は search/queries と search/app/setupQuery.ts だけ
  {
    title: 'search/composables が vue-query を import',
    path: 'src/search/composables/sample.ts',
    code: importing('@tanstack/vue-query'),
    violation: violates('SR-3', IMPORT),
  },
  {
    title: 'search/pages の .vue が vue-query を import',
    path: 'src/search/pages/SearchPage.vue',
    code: vueFile(`import { useQuery } from '@tanstack/vue-query'\nvoid useQuery`),
    violation: violates('SR-3', IMPORT),
  },
  {
    title: 'search/components が vue-query の型を import',
    path: 'src/search/components/sample.ts',
    code: importingType('@tanstack/vue-query'),
    violation: violates('SR-3', IMPORT),
  },
  {
    title: 'search/api が vue-query を import',
    path: 'src/search/api/sample.ts',
    code: importing('@tanstack/vue-query'),
    violation: violates('SR-3', IMPORT),
  },
  {
    title: 'search/app の setupQuery.ts 以外が vue-query を import',
    path: 'src/search/app/router.ts',
    code: importing('@tanstack/vue-query'),
    violation: violates('SR-3', IMPORT),
  },
  {
    title: 'search/queries が vue-query を import(許される)',
    path: 'src/search/queries/sample.ts',
    code: importing('@tanstack/vue-query'),
  },
  {
    title: 'search/app/setupQuery.ts が vue-query を import(許される)',
    path: 'src/search/app/setupQuery.ts',
    code: importing('@tanstack/vue-query'),
  },

  // ── SR-4: search/lib は純粋(vue は型も不可。型は @/search/api から import type で可)
  {
    title: 'search/lib が vue の値を import',
    path: 'src/search/lib/sample.ts',
    code: importing('vue'),
    violation: violates('SR-4', IMPORT),
  },
  {
    title: 'search/lib が vue の型を import',
    path: 'src/search/lib/sample.ts',
    code: importingType('vue'),
    violation: violates('SR-4', IMPORT),
  },
  {
    title: 'search/lib が vue-router を import',
    path: 'src/search/lib/sample.ts',
    code: importing('vue-router'),
    violation: violates('SR-4', IMPORT),
  },
  {
    title: 'search/lib が vuetify の型を import',
    path: 'src/search/lib/sample.ts',
    code: importingType('vuetify/components'),
    violation: violates('SR-4', IMPORT, 'R13'),
  },
  {
    title: 'search/lib が .vue を import',
    path: 'src/search/lib/sample.ts',
    code: importing('@/shared/ui/StateBlock.vue'),
    violation: violates('SR-4', IMPORT),
  },
  {
    title: 'search/lib が queries を import',
    path: 'src/search/lib/sample.ts',
    code: importing('@/search/queries/documents'),
    violation: violates('SR-4', IMPORT),
  },
  {
    title: 'search/lib が composables を import',
    path: 'src/search/lib/sample.ts',
    code: importing('@/search/composables/useSearchConditions'),
    violation: violates('SR-4', IMPORT),
  },
  {
    title: 'search/lib が components の型を import',
    path: 'src/search/lib/sample.ts',
    code: importingType('@/search/components/types'),
    violation: violates('SR-4', IMPORT),
  },
  {
    title: 'search/lib が公開口の値を import',
    path: 'src/search/lib/sample.ts',
    code: importing('@/search/api'),
    violation: violates('SR-4', IMPORT),
  },
  {
    title: 'search/lib が公開口の型と shared/lib を import(許される)',
    path: 'src/search/lib/sample.ts',
    code: `${importingType('@/search/api')}import { y } from '@/shared/lib/datetime'\nexport { y }\n`,
  },

  // ── SR-5: search/app を import するのは search/main.ts だけ。main.ts は app・@/search/api・vuetify/styles・global.css だけ
  {
    title: 'search/pages が search/app を import',
    path: 'src/search/pages/SearchPage.vue',
    code: vueFile(`import { router } from '@/search/app/router'\nvoid router`),
    violation: violates('SR-5', IMPORT),
  },
  {
    title: 'search/components が search/app を import',
    path: 'src/search/components/sample.ts',
    code: importing('@/search/app/router'),
    violation: violates('SR-5', IMPORT, 'import できない'),
  },
  {
    title: 'search/main.ts が pages を import',
    path: 'src/search/main.ts',
    code: importing('@/search/pages/SearchPage.vue'),
    violation: violates('SR-5', IMPORT),
  },
  {
    title: 'search/main.ts が lib を import',
    path: 'src/search/main.ts',
    code: importing('@/search/lib/searchParams'),
    violation: violates('SR-5', IMPORT),
  },
  {
    title: 'search/main.ts が shared/ui を import',
    path: 'src/search/main.ts',
    code: importing('@/shared/ui/useSnackbar'),
    violation: violates('SR-5', IMPORT),
  },
  {
    title: 'search/main.ts が search/api の深い import をする',
    path: 'src/search/main.ts',
    code: importing('@/search/api/client'),
    violation: violates('SR-5', IMPORT, 'SR-2'),
  },
  {
    title: 'search/main.ts が app・@/search/api・vuetify/styles・global.css を import(許される)',
    path: 'src/search/main.ts',
    code: [
      `import 'vuetify/styles'`,
      `import '@/shared/theme/global.css'`,
      `import { createApp } from 'vue'`,
      `import { configureSearchApiClient } from '@/search/api'`,
      `import App from '@/search/app/App.vue'`,
      `import { router } from '@/search/app/router'`,
      `import { setupVuetify } from '@/search/app/setupVuetify'`,
      `export { createApp, configureSearchApiClient, App, router, setupVuetify }`,
      '',
    ].join('\n'),
  },
  {
    title: 'search/app の .vue が pages を import(許される)',
    path: 'src/search/app/App.vue',
    code: vueFile(`import SearchPage from '@/search/pages/SearchPage.vue'\nvoid SearchPage`),
  },

  // ── SR-6: tests/support/search/ と tests/support/admin/ は、互いと相手のアプリの src を import しない
  {
    title: 'tests/support/search/ が tests/support/admin/ を相対パスで import',
    path: 'tests/support/search/sample.ts',
    code: importing('../admin/mount'),
    violation: violates('SR-6', IMPORT, '依存ルール(SR-6)'),
  },
  {
    title: 'tests/support/search/ が src/admin/ を相対パスで import',
    path: 'tests/support/search/sample.ts',
    code: importing('../../../src/admin/lib/viewState'),
    violation: violates('SR-6', IMPORT, '依存ルール(SR-6)'),
  },
  {
    title: 'tests/support/search/ が公開口 @/admin/api の型を import',
    path: 'tests/support/search/fixtures/sample.ts',
    code: importingType('@/admin/api'),
    violation: violates('SR-6', IMPORT, '依存ルール(SR-6)'),
  },
  {
    title: 'tests/support/search/ が tests/support/admin/ を動的 import',
    path: 'tests/support/search/sample.ts',
    code: `export const load = () => import('../admin/mount')\n`,
    violation: violates('SR-6', SYNTAX, '依存ルール(SR-6)'),
  },
  {
    title: 'tests/support/search/ が typeof import() で @/admin を参照',
    path: 'tests/support/search/sample.ts',
    code: `export type AdminApi = typeof import('@/admin/api')\n`,
    violation: violates('SR-6', SYNTAX, '依存ルール(SR-6)'),
  },
  {
    title: 'tests/support/admin/ が tests/support/search/ を相対パスで import',
    path: 'tests/support/admin/sample.ts',
    code: importing('../search/mount'),
    violation: violates('SR-6', IMPORT, '依存ルール(SR-6)'),
  },
  {
    title: 'tests/support/admin/ が src/search/ の型を相対パスで import',
    path: 'tests/support/admin/fixtures/sample.ts',
    code: importingType('../../../../src/search/api'),
    violation: violates('SR-6', IMPORT, '依存ルール(SR-6)'),
  },
  {
    title: 'tests/support/admin/ が公開口 @/search/api を import',
    path: 'tests/support/admin/sample.ts',
    code: importing('@/search/api'),
    violation: violates('SR-6', IMPORT, '依存ルール(SR-6)'),
  },
  {
    title: 'tests/support/admin/ が @/search/** を動的 import',
    path: 'tests/support/admin/sample.ts',
    code: `export const load = () => import('@/search/lib/searchParams')\n`,
    violation: violates('SR-6', SYNTAX, '依存ルール(SR-6)'),
  },
  {
    title: 'tests/support/admin/ が型の位置の import() で tests/support/search/ を参照',
    path: 'tests/support/admin/sample.ts',
    code: `export type Mount = import('../search/mount').Mount\n`,
    violation: violates('SR-6', SYNTAX, '依存ルール(SR-6)'),
  },
  // tests の規則の引き継ぎ(SR-6 の報告で通らないよう、R 番号を含むメッセージで判定する)
  {
    title: 'tests/support/search/ が admin/api の生成コードを import(tests の規則を引き継ぐ)',
    path: 'tests/support/search/sample.ts',
    code: importing('@/admin/api/generated/client.gen'),
    violation: violates('R2', IMPORT, '依存ルール(R2)'),
  },
  {
    title: 'tests/support/search/ が fetch を呼ぶ(tests の規則を引き継ぐ)',
    path: 'tests/support/search/sample.ts',
    code: `export const response = fetch('/x')\n`,
    violation: violates('R3', GLOBALS, '依存ルール(R3)'),
  },
  {
    title: 'tests/support/admin/ が @hey-api/* を import(tests の規則を引き継ぐ)',
    path: 'tests/support/admin/sample.ts',
    code: importing('@hey-api/client-fetch'),
    violation: violates('R3', IMPORT, '依存ルール(R3)'),
  },
  {
    title:
      'tests/support/search/ が shared・自分の中・公開口 @/search/api・モックのパスを使う(許される)',
    path: 'tests/support/search/sample.ts',
    code: [
      `import { a } from '../shared/unmockedApi'`,
      `import { b } from './fixtures/documents'`,
      `import type { C } from '@/search/api'`,
      `export { a, b }`,
      `export type D = C`,
      `export const pattern = '**/api/search/v1/**'`,
      `globalThis.fetch = (() => Promise.resolve(new Response())) as typeof fetch`,
      '',
    ].join('\n'),
  },
  {
    title: 'tests/support/admin/ が名前に search を含むだけのファイルを import(許される)',
    path: 'tests/support/admin/sample.ts',
    code: importing('./searchParamsStub'),
  },
  {
    title: 'tests/ の直下(setup.ts など)は Admin と Search の両方を import してよい(許される)',
    path: 'tests/support/sample.ts',
    code: `${importingType('@/admin/api')}import { configureSearchApiClient } from '@/search/api'\nexport { configureSearchApiClient }\n`,
  },

  // ── SR-7: search/queries は components・pages・app・vue-router・vuetify を import しない
  {
    title: 'search/queries が components を import',
    path: 'src/search/queries/sample.ts',
    code: importing('@/search/components/types'),
    violation: violates('SR-7', IMPORT),
  },
  {
    title: 'search/queries が pages を import',
    path: 'src/search/queries/sample.ts',
    code: importing('@/search/pages/x'),
    violation: violates('SR-7', IMPORT),
  },
  {
    title: 'search/queries が app を import',
    path: 'src/search/queries/sample.ts',
    code: importing('@/search/app/router'),
    violation: violates('SR-7', IMPORT),
  },
  {
    title: 'search/queries が vue-router を import',
    path: 'src/search/queries/sample.ts',
    code: importing('vue-router'),
    violation: violates('SR-7', IMPORT),
  },
  {
    title: 'search/queries が vuetify を import',
    path: 'src/search/queries/sample.ts',
    code: importing('vuetify/components'),
    violation: violates('SR-7', IMPORT, 'R13'),
  },
  {
    title: 'search/queries が composables(同じ層)を import',
    path: 'src/search/queries/sample.ts',
    code: importing('@/search/composables/useSearchConditions'),
    violation: violates('SR-7', IMPORT),
  },
  {
    title: 'search/queries が公開口・lib・shared/api・vue を import(許される)',
    path: 'src/search/queries/sample.ts',
    code: [
      `import { a } from '@/search/api'`,
      `import { b } from '@/search/lib/searchParams'`,
      `import { c } from '@/shared/api/apiError'`,
      `import { d } from 'vue'`,
      `export { a, b, c, d }`,
      '',
    ].join('\n'),
  },

  // ── SR-8: search/components は queries・@/search/api(値)・pages・app を import しない(型は可)
  {
    title: 'search/components が queries を import',
    path: 'src/search/components/sample.ts',
    code: importing('@/search/queries/documents'),
    violation: violates('SR-8', IMPORT),
  },
  {
    title: 'search/components の .vue が公開口の値を import',
    path: 'src/search/components/SampleRow.vue',
    code: vueFile(
      `import { configureSearchApiClient } from '@/search/api'\nvoid configureSearchApiClient`,
    ),
    violation: violates('SR-8', IMPORT),
  },
  {
    title: 'search/components が pages を import',
    path: 'src/search/components/sample.ts',
    code: importing('@/search/pages/x'),
    violation: violates('SR-8', IMPORT),
  },
  {
    title:
      'search/components が公開口の型・composables・lib・shared/ui・自分の中を import(許される)',
    path: 'src/search/components/sample.ts',
    code: [
      `import type { A } from '@/search/api'`,
      `import { b } from '@/search/composables/useSearchConditions'`,
      `import { c } from '@/search/lib/externalLink'`,
      `import { d } from '@/shared/ui/statusMaps'`,
      `import { e } from '@/search/components/types'`,
      `export { b, c, d, e }`,
      `export type F = A`,
      '',
    ].join('\n'),
  },

  // ── SR-9: search/composables は components・pages・app を import しない。vue・vue-router・lib・queries は可
  {
    title: 'search/composables が components を import',
    path: 'src/search/composables/sample.ts',
    code: importing('@/search/components/types'),
    violation: violates('SR-9', IMPORT),
  },
  {
    title: 'search/composables が pages を import',
    path: 'src/search/composables/sample.ts',
    code: importing('@/search/pages/x'),
    violation: violates('SR-9', IMPORT),
  },
  {
    title: 'search/composables が app を import',
    path: 'src/search/composables/sample.ts',
    code: importing('@/search/app/router'),
    violation: violates('SR-9', IMPORT),
  },
  {
    title: 'search/composables が vue・vue-router・lib・queries を import(許される)',
    path: 'src/search/composables/sample.ts',
    code: [
      `import { a } from 'vue'`,
      `import { b } from 'vue-router'`,
      `import { c } from '@/search/lib/searchParams'`,
      `import { d } from '@/search/queries/documents'`,
      `export { a, b, c, d }`,
      '',
    ].join('\n'),
  },

  // ── SR-10: search/api は shared/api と自分の generated だけ
  {
    title: 'search/api が search/lib を import',
    path: 'src/search/api/sample.ts',
    code: importing('@/search/lib/searchParams'),
    violation: violates('SR-10', IMPORT),
  },
  {
    title: 'search/api が search/queries を import',
    path: 'src/search/api/sample.ts',
    code: importing('@/search/queries/documents'),
    violation: violates('SR-10', IMPORT),
  },
  {
    title: 'search/api が shared/lib を import',
    path: 'src/search/api/sample.ts',
    code: importing('@/shared/lib/datetime'),
    violation: violates('SR-10', IMPORT),
  },
  {
    title: 'search/api が shared/api を import(許される)',
    path: 'src/search/api/sample.ts',
    code: importing('@/shared/api/fetchWithTimeout'),
  },

  // ── SFE-U-13: 部品から assets の画像を import してよい(ゾーンの規則で拒否されない)
  {
    title: 'shared/ui の .vue が shared/assets の画像を import(許される。SFE-U-13)',
    path: 'src/shared/ui/MascotImage.vue',
    code: `<script setup lang="ts">\nimport jumpUrl from '@/shared/assets/mascot/mascot-jump.jpg'\n</script>\n<template><img :src="jumpUrl" alt="" /></template>\n`,
  },

  // ── CR-1: admin・search・chat は互いに import しない
  {
    title: 'chat が search を import',
    path: 'src/chat/components/Sample.vue',
    code: vueFile(importing('@/search/lib/keyword').replace('export', '//')),
    violation: violates('CR-1', IMPORT),
  },
  {
    title: 'chat が admin を import',
    path: 'src/chat/lib/sample.ts',
    code: importing('@/admin/lib/viewState'),
    violation: violates('CR-1', IMPORT),
  },
  {
    title: 'search が chat を import',
    path: 'src/search/lib/sample.ts',
    code: importing('@/chat/lib/history'),
    violation: violates('SR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'shared が chat を import',
    path: 'src/shared/lib/sample.ts',
    code: importing('@/chat/lib/history'),
    violation: violates('R1', IMPORT, 'R1'),
  },
  {
    title: 'chat のテストが search を import',
    path: 'src/chat/lib/sample.test.ts',
    code: importing('@/search/lib/keyword'),
    violation: violates('CR-1', IMPORT, SR1_MESSAGE),
  },
  {
    title: 'tests/support/chat/ が search を import',
    path: 'tests/support/chat/sample.ts',
    code: importing('@/search/api'),
    violation: violates('CR-1', IMPORT, 'SR-6'),
  },

  // ── CR-2: chat/api の中身は公開口から
  {
    title: 'chat/lib が chat/api の中身を import',
    path: 'src/chat/lib/sample.ts',
    code: importingType('@/chat/api/events'),
    violation: violates('CR-2', IMPORT),
  },
  {
    title: 'chat/composables が chat/api の中身を相対パスで動的 import',
    path: 'src/chat/composables/sample.test.ts',
    code: `export const load = () => import('../api/answerStream')\n`,
    violation: violates('CR-2', SYNTAX),
  },

  // ── CR-3・CR-4: 層
  {
    title: 'chat/lib が vue の型を import',
    path: 'src/chat/lib/sample.ts',
    code: importingType('vue'),
    violation: violates('CR-3', IMPORT),
  },
  {
    title: 'chat/components が chat/api の値を import',
    path: 'src/chat/components/sample.ts',
    code: importing('@/chat/api'),
    violation: violates('CR-4', IMPORT),
  },
  {
    title: 'chat/composables が components を import',
    path: 'src/chat/composables/sample.ts',
    code: importing('@/chat/components/ChatShell.vue'),
    violation: violates('CR-4', IMPORT),
  },
  {
    title: 'chat が vue-router を import',
    path: 'src/chat/app/sample.ts',
    code: importing('vue-router'),
    violation: violates('CR-4', IMPORT, 'vue-router'),
  },

  // ── CR-5: markdown-it・eventsource-parser は決めた 1 ファイルだけ
  {
    title: 'chat/components が markdown-it を import',
    path: 'src/chat/components/sample.ts',
    code: importing('markdown-it'),
    violation: violates('CR-5', IMPORT),
  },
  {
    title: 'chat/composables が eventsource-parser を import',
    path: 'src/chat/composables/sample.ts',
    code: importing('eventsource-parser'),
    violation: violates('CR-5', IMPORT),
  },
  {
    title: 'search/lib が markdown-it を import',
    path: 'src/search/lib/sample.ts',
    code: importing('markdown-it'),
    violation: violates('CR-5', IMPORT),
  },
  {
    title: 'chat/lib/markdown.ts が markdown-it を import(許される)',
    path: 'src/chat/lib/markdown.ts',
    code: importing('markdown-it'),
  },

  // ── CR-6: Chat API のパスは chat/api と shared/api だけ。Search API のパス(一覧の取得)は chat/api にも書ける
  {
    title: 'chat/api に Search API のパスを書く(許される)',
    path: 'src/chat/api/sample.ts',
    code: `export const path = '/api/search/v1/sources'\n`,
  },
  {
    title: 'chat/lib に Search API のパスを書く',
    path: 'src/chat/lib/sample.ts',
    code: `export const path = '/api/search/v1/sources'\n`,
    violation: violates('CR-6', SYNTAX, '/api/search/v1'),
  },
  {
    title: 'chat/components に Search API のパスを書く',
    path: 'src/chat/components/sample.ts',
    code: `export const path = '/api/search/v1/sources'\n`,
    violation: violates('CR-6', SYNTAX, '/api/search/v1'),
  },
  {
    title: 'chat/composables に API のパスを書く',
    path: 'src/chat/composables/sample.ts',
    code: `export const path = '/api/chat/v1/status'\n`,
    violation: violates('CR-6', SYNTAX, '/api/chat/v1'),
  },
  {
    title: 'search/queries に Chat API のパスを書く',
    path: 'src/search/queries/sample.ts',
    code: `export const path = '/api/chat/v1/status'\n`,
    violation: violates('CR-6', SYNTAX, '/api/chat/v1'),
  },
  {
    title: 'shared/api に Chat API のパスを書く(許される)',
    path: 'src/shared/api/sample.ts',
    code: `export const path = '/api/chat/v1/status'\n`,
  },

  // ── Search の未所属: 11 章に無い置き場
  {
    title: '未所属のディレクトリ(search/foo)',
    path: 'src/search/foo/sample.ts',
    code: `export const a = 1\n`,
    violation: violates('未所属', SYNTAX, 'ゾーン'),
  },
  {
    title: 'search 直下の main.ts 以外のファイル',
    path: 'src/search/sample.ts',
    code: `export const a = 1\n`,
    violation: violates('未所属', SYNTAX, 'ゾーン'),
  },
  {
    title: 'search/assets の .ts(assets は TS・Vue を持たない)',
    path: 'src/search/assets/sample.ts',
    code: `export const a = 1\n`,
    violation: violates('未所属', SYNTAX, 'ゾーン'),
  },
  {
    title: 'search/lib の .vue',
    path: 'src/search/lib/Sample.vue',
    code: vueFile(`const a = 1\nvoid a`),
    violation: violates('未所属', SYNTAX, 'ゾーン'),
  },
  {
    title: 'search/composables の .vue',
    path: 'src/search/composables/Sample.vue',
    code: vueFile(`const a = 1\nvoid a`),
    violation: violates('未所属', SYNTAX, 'ゾーン'),
  },
]

async function lintText(sample: Sample) {
  const [result] = await eslint.lintText(sample.code, { filePath: join(WEB_DIR, sample.path) })
  return result?.messages ?? []
}

describe('依存ルール(R1〜R17・SR-1〜10・CR-1〜6)の違反サンプル', () => {
  beforeAll(async () => {
    // ESLint の初期化(config の読み込みとパーサー)を、最初のテストの前に済ませる。
    await eslint.lintText('export const warmup = 1\n', {
      filePath: join(WEB_DIR, 'src/shared/lib/warmup.ts'),
    })
  })

  const violations = SAMPLES.filter((sample) => sample.violation)
  const allowed = SAMPLES.filter((sample) => !sample.violation)

  it.each(violations)('$violation.rule: $title', async (sample) => {
    const { ruleId, message } = sample.violation!

    const messages = await lintText(sample)

    expect(
      messages.some((m) => m.ruleId === ruleId && m.message.includes(message)),
      `${ruleId} / "${message}" が報告されるはず。実際: ${JSON.stringify(messages.map((m) => [m.ruleId, m.message]))}`,
    ).toBe(true)
  })

  it.each(allowed)('許される: $title', async (sample) => {
    const messages = await lintText(sample)

    expect(messages.map((m) => `${m.ruleId}: ${m.message}`)).toEqual([])
  })
})

const ZONE_KEY_PREFIX = 'loreley-zone:'
const zonesOf = async (path: string) => {
  const config = await eslint.calculateConfigForFile(join(WEB_DIR, path))
  const settings = (config?.settings ?? {}) as Record<string, unknown>
  return Object.keys(settings)
    .filter((key) => key.startsWith(ZONE_KEY_PREFIX))
    .map((key) => key.slice(ZONE_KEY_PREFIX.length))
}

// 代表的なパスごとに、ちょうど 1 つのゾーンに属すること(ゾーンが重ならない・抜けない)を確認する。
describe('ゾーンの所属', () => {
  const EXPECTED_ZONE: [path: string, zone: string][] = [
    ['src/shared/theme/icons.ts', 'shared-theme-icons'],
    ['src/shared/theme/tokens.ts', 'shared-theme'],
    ['src/shared/theme/Sample.vue', 'shared-theme'],
    ['src/shared/ui/StatusTag.vue', 'shared-ui-vue'],
    ['src/shared/ui/statusMaps.ts', 'shared-ui-ts'],
    ['src/shared/api/apiError.ts', 'shared-api'],
    ['src/shared/lib/datetime.ts', 'shared-lib'],
    ['src/admin/api/client.ts', 'admin-api'],
    ['src/admin/api/errors/errorTable.ts', 'admin-api'],
    ['src/admin/lib/viewState.ts', 'admin-lib'],
    ['src/admin/lib/validation/rules.ts', 'admin-lib'],
    ['src/admin/lib/pagination.ts', 'admin-lib'],
    ['src/admin/queries/keys.ts', 'admin-queries'],
    ['src/admin/composables/useDebouncedRef.ts', 'admin-composables'],
    ['src/admin/queries/mutations/cancelJob.ts', 'admin-queries'],
    ['src/admin/composables/useListParams.ts', 'admin-composables'],
    ['src/admin/composables/useViewState.ts', 'admin-composables-use-view-state'],
    ['src/admin/components/data-table/AdminDataTable.vue', 'admin-components-vue'],
    ['src/admin/components/data-table/columns.ts', 'admin-components-ts'],
    ['src/admin/templates/ListPage.vue', 'admin-templates-vue'],
    ['src/admin/templates/sample.ts', 'admin-templates-ts'],
    ['src/admin/dialogs/crawl-start/CrawlStartDialog.vue', 'admin-dialogs-vue'],
    ['src/admin/dialogs/useOperationDialog.ts', 'admin-dialogs-ts'],
    ['src/admin/shell/AppShell.vue', 'admin-shell-vue'],
    ['src/admin/shell/externalLinks.ts', 'admin-shell-ts'],
    ['src/admin/features/dashboard/pages/DashboardPage.vue', 'admin-feature-dashboard-vue'],
    ['src/admin/features/sources/form/toRequest.ts', 'admin-feature-sources-ts'],
    ['src/admin/features/jobs/jobActions.ts', 'admin-feature-jobs-ts'],
    ['src/admin/features/documents/documentsParams.ts', 'admin-feature-documents-ts'],
    ['src/admin/features/opensearch/models/matrixModel.ts', 'admin-feature-opensearch-ts'],
    // フェーズ 4(D1・O1)で足したファイル
    ['src/admin/components/dashboard-parts/SummaryBand.vue', 'admin-components-vue'],
    ['src/admin/components/dashboard-parts/types.ts', 'admin-components-ts'],
    ['src/admin/components/auto-refresh-switch/AutoRefreshSwitch.vue', 'admin-components-vue'],
    ['src/admin/components/shard-matrix/ShardMatrix.vue', 'admin-components-vue'],
    ['src/admin/components/shard-matrix/columnsPerPage.ts', 'admin-components-ts'],
    ['src/admin/features/dashboard/models/dashboardViewModel.ts', 'admin-feature-dashboard-ts'],
    ['src/admin/features/dashboard/composables/useDashboardPage.ts', 'admin-feature-dashboard-ts'],
    ['src/admin/features/opensearch/models/indexFilter.ts', 'admin-feature-opensearch-ts'],
    [
      'src/admin/features/opensearch/composables/useOpenSearchPage.ts',
      'admin-feature-opensearch-ts',
    ],
    ['src/admin/features/opensearch/pages/OpenSearchPage.vue', 'admin-feature-opensearch-vue'],
    ['src/admin/router/routes.ts', 'admin-router'],
    ['src/admin/router/NotFoundPage.vue', 'admin-router'],
    // 型宣言(.d.ts)は、未所属の検査(unclassified)の例外だが、router の規則は適用される(`RouteMeta` の拡張)。
    ['src/admin/router/meta.d.ts', 'admin-router'],
    ['src/admin/router/guards.ts', 'admin-router'],
    ['src/admin/shell/navItems.ts', 'admin-shell-ts'],
    ['src/admin/shell/SideNav.vue', 'admin-shell-vue'],
    ['src/admin/composables/routeTitle.ts', 'admin-composables'],
    ['src/admin/templates/ViewStateBody.vue', 'admin-templates-vue'],
    ['src/admin/components/confirm-dialog/dialogLevel.ts', 'admin-components-ts'],
    ['src/shared/ui/useSnackbar.ts', 'shared-ui-ts'],
    ['src/admin/app/setupVuetify.ts', 'admin-app-setup-vuetify'],
    ['src/admin/app/setupQuery.ts', 'admin-app-setup-query'],
    ['src/admin/app/setupRouter.ts', 'admin-app'],
    ['src/admin/app/App.vue', 'admin-app'],
    ['src/main.ts', 'main'],
    // src/admin/・src/search/ の中のテストは、tests の規則に SR-1(相手のアプリの禁止)を足したゾーン。
    ['src/admin/lib/viewState.test.ts', 'tests-src-admin'],
    ['src/admin/api/errors/errorTable.contract.test.ts', 'tests-src-admin'],
    // SR-6 で tests/support/admin/・search/ は専用のゾーン(tests の規則を引き継ぐ)。
    ['tests/support/admin/mount.ts', 'tests-support-admin'],
    ['tests/support/admin/fixtures/jobs.ts', 'tests-support-admin'],
    ['tests/e2e/admin/shell/shell.spec.ts', 'tests'],
    ['tests/support/setup.ts', 'tests'],
    ['tests/support/shared/e2eTest.ts', 'tests-support-shared'],
    // `**/*.test.ts`(tests ゾーンの files)にも一致するが、tests ゾーンの ignores で除く。
    ['tests/support/shared/unmockedApi.test.ts', 'tests-support-shared'],
    // shared の下のサブディレクトリも新ゾーンに属する(tests ゾーンの ignores とずれると、どのゾーンにも属さなくなる)。
    ['tests/support/shared/sub/sample.ts', 'tests-support-shared'],
    ['tests/support/search/mount.ts', 'tests-support-search'],
    ['tests/e2e/search/smoke.spec.ts', 'tests'],
    ['src/search/lib/keyword.test.ts', 'tests-src-search'],
    ['src/search/api/client.test.ts', 'tests-src-search'],
    ['src/shared/api/chatStatus.ts', 'shared-api'],
    ['src/chat/main.ts', 'chat-main'],
    ['src/chat/app/App.vue', 'chat-app'],
    ['src/chat/app/setupVuetify.ts', 'chat-app-setup-vuetify'],
    ['src/chat/api/answerStream.ts', 'chat-api-answer-stream'],
    ['src/chat/api/events.ts', 'chat-api'],
    ['src/chat/api/index.ts', 'chat-api'],
    ['src/chat/api/sources.ts', 'chat-api'],
    ['src/chat/lib/markdown.ts', 'chat-lib-markdown'],
    ['src/chat/lib/conversation.ts', 'chat-lib'],
    ['src/chat/composables/useConversation.ts', 'chat-composables'],
    ['src/chat/components/QuestionForm.vue', 'chat-components-vue'],
    ['src/chat/components/types.ts', 'chat-components-ts'],
    ['src/chat/pages/ChatPage.vue', 'chat-pages'],
    ['src/chat/lib/history.test.ts', 'tests-src-chat'],
    ['tests/support/chat/events.ts', 'tests-support-chat'],
    ['tests/e2e/chat/chat.spec.ts', 'tests'],
    ['src/chat/foo/sample.ts', 'unclassified'],
    ['src/admin/foo/sample.ts', 'unclassified'],
    ['src/admin/features/sample.ts', 'unclassified'],
    ['src/admin/lib/Sample.vue', 'unclassified'],
    ['src/search/foo/sample.ts', 'unclassified'],
    ['src/search/assets/sample.ts', 'unclassified'],
  ]

  it.each(EXPECTED_ZONE)('%s は %s ゾーンだけに属する', async (path, zone) => {
    expect(await zonesOf(path)).toEqual([zone])
  })

  it('src の実ファイルは、すべてちょうど 1 つのゾーンに属し、未所属ではない', async () => {
    const srcDir = join(WEB_DIR, 'src')
    const files = (readdirSync(srcDir, { recursive: true }) as string[])
      .filter((file) => /\.(ts|vue)$/.test(file))
      .map((file) => relative(WEB_DIR, join(srcDir, file)))
    const targets = (
      await Promise.all(
        files.map(async (file) =>
          (await eslint.isPathIgnored(join(WEB_DIR, file))) || file.endsWith('.d.ts') ? null : file,
        ),
      )
    ).filter((file): file is string => file !== null)

    const zoneByFile = await Promise.all(targets.map(async (file) => [file, await zonesOf(file)]))

    expect(
      zoneByFile.filter(([, zones]) => zones.length !== 1 || zones[0] === 'unclassified'),
    ).toEqual([])
  })
})

// SFE 11 章(v0.1 と v0.2 の差分)の src/search/ の置き場が、どれかのゾーンに入る(未所属で lint が落ちない)こと。
// 実ファイルはタスク 2 で作るので、仮のパスで確かめる。ファイル名は 11 章の例。
describe('Search の置き場(SFE 11 章)のゾーン', () => {
  const UNCLASSIFIED_MESSAGE = 'どのゾーンにも属しません'
  /** ゾーンが null のものは lint の対象外(HTML・画像・生成コード・ビルドの出力)。 */
  const SEARCH_LAYOUT: [path: string, zone: string | null][] = [
    ['src/search/index.html', null],
    ['src/search/main.ts', 'search-main'],
    ['src/search/app/App.vue', 'search-app'],
    ['src/search/app/router.ts', 'search-app'],
    ['src/search/app/setupVuetify.ts', 'search-app-setup-vuetify'],
    ['src/search/app/setupQuery.ts', 'search-app-setup-query'],
    ['src/search/api/client.ts', 'search-api'],
    ['src/search/api/responseShapes.ts', 'search-api'],
    ['src/search/api/index.ts', 'search-api'],
    ['src/search/api/generated/sdk.gen.ts', null],
    ['src/search/queries/queryClient.ts', 'search-queries'],
    ['src/search/queries/documents.ts', 'search-queries'],
    ['src/search/queries/document.ts', 'search-queries'],
    ['src/search/queries/sources.ts', 'search-queries'],
    ['src/search/queries/placeholder.ts', 'search-queries'],
    ['src/search/lib/searchParams.ts', 'search-lib'],
    ['src/search/lib/keyword.ts', 'search-lib'],
    ['src/search/lib/pagination.ts', 'search-lib'],
    ['src/search/lib/errorView.ts', 'search-lib'],
    ['src/search/lib/title.ts', 'search-lib'],
    ['src/shared/lib/externalLink.ts', 'shared-lib'],
    ['src/search/queries/chatStatus.ts', 'search-queries'],
    ['src/search/composables/useSearchConditions.ts', 'search-composables'],
    ['src/search/composables/useOutOfRangeRedirect.ts', 'search-composables'],
    ...[
      'SearchShell',
      'SearchForm',
      'ChatLink',
      'ResultHeader',
      'ResultList',
      'ResultRow',
      'ResultPagination',
      'PreviewDialog',
      'PreviewBody',
    ].map((name): [string, string] => [
      `src/search/components/${name}.vue`,
      'search-components-vue',
    ]),
    ['src/search/components/types.ts', 'search-components-ts'],
    ['src/search/pages/SearchPage.vue', 'search-pages'],
    ['src/shared/ui/AppLogo.vue', 'shared-ui-vue'],
    ['src/shared/ui/MascotImage.vue', 'shared-ui-vue'],
    ['src/shared/ui/SourceTag.vue', 'shared-ui-vue'],
    ['src/shared/ui/SourceFilter.vue', 'shared-ui-vue'],
    ['src/shared/ui/SourceMenu.vue', 'shared-ui-vue'],
    ['src/shared/ui/SourceTagList.vue', 'shared-ui-vue'],
    ['src/shared/lib/sourceFilter.ts', 'shared-lib'],
    ['src/shared/assets/mascot/mascot-jump.jpg', null],
    ['src/shared/assets/mascot/mascot-face-smile.jpg', null],
    ['dist-search/assets/index-abc123.js', null],
  ]

  const placeholderCode = (path: string) => {
    if (path.endsWith('.vue')) return vueFile(`const a = 1\nvoid a`)
    if (/\.(ts|js)$/.test(path)) return `export const a = 1\n`
    return ''
  }

  it.each(SEARCH_LAYOUT)('%s は %s ゾーンに属し、未所属にならない', async (path, zone) => {
    const messages = await lintText({ title: path, path, code: placeholderCode(path) })

    expect(messages.filter((m) => m.message.includes(UNCLASSIFIED_MESSAGE))).toEqual([])
    if (zone === null) {
      expect(await eslint.isPathIgnored(join(WEB_DIR, path))).toBe(true)
      return
    }
    expect(await zonesOf(path)).toEqual([zone])
    expect(messages.map((m) => `${m.ruleId}: ${m.message}`)).toEqual([])
  })

  // SFE-U-13: 依存ルール(no-restricted-*)とゾーンで拒否されない。
  // X は 1 語の部品名(vue/multi-word-component-names)になるので、依存ルールの報告だけを見る。
  it('search/components から shared/assets の画像を import しても拒否されない(SFE-U-13)', async () => {
    const messages = await lintText({
      title: 'SFE-U-13',
      path: 'src/search/components/X.vue',
      code: `<script setup lang="ts">\nimport imageUrl from '@/shared/assets/mascot/x.jpg'\n</script>\n<template><img :src="imageUrl" alt="" /></template>\n`,
    })

    expect(
      messages
        .filter((m) => m.ruleId?.startsWith('no-restricted-'))
        .map((m) => `${m.ruleId}: ${m.message}`),
    ).toEqual([])
    expect(await zonesOf('src/search/components/X.vue')).toEqual(['search-components-vue'])
  })
})
