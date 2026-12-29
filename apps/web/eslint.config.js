// ESLint(flat config)。整形は Prettier だけが行うので、衝突する規則は eslint-config-prettier で無効にする。
//
// 依存ルール R1〜R17(docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.9.md 6 章)と
// Search の SR-1〜10(docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.1.md 13 章)、
// Chat の CR-1〜6(docs/v0.x/system-design/ui-chat/ui-chat-frontend-v0.1.md 3 章)と、同じ考え方の account/
// (ログイン・パスワード変更・API トークン。docs/v0.x/system-design/auth/auth-design-v0.1.md 11 章)は、
// `no-restricted-imports`・`no-restricted-globals`・`no-restricted-properties`・`no-restricted-syntax` で表す。
//
// flat config では、同じ規則を設定するブロックが複数あると、後のブロックのオプションが前のブロックを
// **置き換える**(マージされない)。そのため、ソースを「ゾーン」(ファイルの集合。互いに重ならない)に分け、
// 1 ファイルにつき規則を設定するブロックが 1 つだけになるようにしている。ゾーンを足すときは、
// 既存のゾーンと `files` が重ならないこと(重なるなら、既存側の `ignores` に足すこと)を守る。
import js from '@eslint/js'
import { defineConfig } from 'eslint/config'
import prettier from 'eslint-config-prettier'
import vue from 'eslint-plugin-vue'
import tseslint from 'typescript-eslint'

const FEATURES = ['dashboard', 'sources', 'jobs', 'documents', 'opensearch', 'users']

// `@/` は src の別名。`@/admin/lib` と `@/admin/lib/**` のように、モジュール名と配下を一組で扱う。
// 値の 2 番目の区切り(`shared`・`admin`・`search`・`chat`)が、モジュールの属するアプリ(appOfModule)。
const MODULES = {
  sharedTheme: '@/shared/theme',
  sharedUi: '@/shared/ui',
  sharedApi: '@/shared/api',
  sharedLib: '@/shared/lib',
  api: '@/admin/api',
  lib: '@/admin/lib',
  queries: '@/admin/queries',
  composables: '@/admin/composables',
  components: '@/admin/components',
  templates: '@/admin/templates',
  dialogs: '@/admin/dialogs',
  shell: '@/admin/shell',
  router: '@/admin/router',
  app: '@/admin/app',
  ...Object.fromEntries(FEATURES.map((name) => [`feature-${name}`, `@/admin/features/${name}`])),
  searchApi: '@/search/api',
  searchLib: '@/search/lib',
  searchQueries: '@/search/queries',
  searchComposables: '@/search/composables',
  searchComponents: '@/search/components',
  searchPages: '@/search/pages',
  searchApp: '@/search/app',
  chatApi: '@/chat/api',
  chatLib: '@/chat/lib',
  chatComposables: '@/chat/composables',
  chatComponents: '@/chat/components',
  chatPages: '@/chat/pages',
  chatApp: '@/chat/app',
  accountApi: '@/account/api',
  accountLib: '@/account/lib',
  accountComponents: '@/account/components',
  accountPages: '@/account/pages',
  accountApp: '@/account/app',
}
const ALL_MODULES = Object.keys(MODULES)
const appOfModule = (name) => MODULES[name].split('/')[1]
const SHARED_MODULES = ALL_MODULES.filter((name) => appOfModule(name) === 'shared')
const ADMIN_MODULES = ALL_MODULES.filter((name) => appOfModule(name) === 'admin')
const SEARCH_MODULES = ALL_MODULES.filter((name) => appOfModule(name) === 'search')
const CHAT_MODULES = ALL_MODULES.filter((name) => appOfModule(name) === 'chat')
const ACCOUNT_MODULES = ALL_MODULES.filter((name) => appOfModule(name) === 'account')
const ALL_FEATURES = FEATURES.map((name) => `feature-${name}`)

// アプリ(Admin・Search・Chat・account)は互いに import しない(SR-1・CR-1)。shared はどれも import しない(R1)。
// 相手のアプリは、MODULES にない配下(`@/search/assets` など)も含めて、アプリのディレクトリの丸ごとで止める。
const APP_ROOTS = { admin: '@/admin', search: '@/search', chat: '@/chat', account: '@/account' }
const FOREIGN_APP_MESSAGE =
  'admin/・search/・chat/・account/ は互いに import しません(共有するものは shared/ に置く)。'
const FOREIGN_APPS = {
  shared: {
    apps: ['admin', 'search', 'chat', 'account'],
    message: '依存ルール(R1): shared/ は admin/・search/・chat/・account/ を import しません。',
  },
  admin: {
    apps: ['search', 'chat', 'account'],
    message: `依存ルール(SR-1): ${FOREIGN_APP_MESSAGE}`,
  },
  search: {
    apps: ['admin', 'chat', 'account'],
    message: `依存ルール(SR-1): ${FOREIGN_APP_MESSAGE}`,
  },
  chat: {
    apps: ['admin', 'search', 'account'],
    message: `依存ルール(CR-1): ${FOREIGN_APP_MESSAGE}`,
  },
  account: {
    apps: ['admin', 'search', 'chat'],
    message: `依存ルール(CR-1): ${FOREIGN_APP_MESSAGE}`,
  },
}

// 公開口以外の深い import(生成コードを含む)の禁止。公開口を import してよいゾーンにだけ掛ける(R2・SR-2)。
const API_DEEP_IMPORT_RULES = [
  {
    module: 'api',
    message:
      '依存ルール(R2): 生成コードなど admin/api/ の中身は、外から直接 import しません。公開口 @/admin/api から。',
  },
  {
    module: 'searchApi',
    message:
      '依存ルール(SR-2): 生成コードなど search/api/ の中身は、外から直接 import しません。公開口 @/search/api から。',
  },
  {
    module: 'chatApi',
    message:
      '依存ルール(CR-2): chat/api/ の中身は、外から直接 import しません。公開口 @/chat/api から。',
  },
  {
    module: 'accountApi',
    message:
      '依存ルール(CR-2): account/api/ の中身は、外から直接 import しません。公開口 @/account/api から。',
  },
]

// API のパスの文字列は、そのアプリの api/ の中だけに書く(R3)。
const ADMIN_API_PATH = '/api/admin/v1'
const SEARCH_API_PATH = '/api/search/v1'
const CHAT_API_PATH = '/api/chat/v1'
const AUTH_API_PATH = '/api/auth/v1'
const API_PATH_PLACES = {
  [ADMIN_API_PATH]: 'admin/api/ と shared/api/',
  [SEARCH_API_PATH]: 'search/api/ と chat/api/',
  [CHAT_API_PATH]: 'chat/api/ と shared/api/',
  [AUTH_API_PATH]: 'shared/api/',
}
const HTTP_PLACES = 'admin/api/・search/api/・chat/api/・shared/api/'

const withChildren = (moduleName) => [moduleName, `${moduleName}/**`]

const TEST_FILES = ['**/*.test.ts', 'tests/**/*.ts']
const TESTS_SUPPORT_SHARED_DIR = 'tests/support/shared/'
const TESTS_SUPPORT_ADMIN_DIR = 'tests/support/admin/'
const TESTS_SUPPORT_SEARCH_DIR = 'tests/support/search/'
const TESTS_SUPPORT_CHAT_DIR = 'tests/support/chat/'
const TESTS_SUPPORT_ACCOUNT_DIR = 'tests/support/account/'
const ADMIN_SOURCE_TEST_FILES = 'src/admin/**/*.test.ts'
const SEARCH_SOURCE_TEST_FILES = 'src/search/**/*.test.ts'
const CHAT_SOURCE_TEST_FILES = 'src/chat/**/*.test.ts'
const ACCOUNT_SOURCE_TEST_FILES = 'src/account/**/*.test.ts'
const PARENT_RELATIVE_IMPORT = '(?:^|/)\\.\\.(?:/|$)'
// タイマーは `window.setTimeout`・`window.setInterval` で書く。`src/` の非テストには Node の型が効かないが、
// テストの型検査(tsconfig.test.json)では効くため、素の `setTimeout` は戻り値の型が環境で変わる(number と Timeout)。
const BARE_TIMER_NAMES = ['setTimeout', 'setInterval']
const BARE_TIMER_MESSAGE =
  'タイマーは window.setTimeout / window.setInterval で書きます(戻り値の型を number にそろえるため)。'
const SYNC_IMPORT_MESSAGE =
  '動的 import() と import.meta.glob は使いません(ルートはすべて同期 import。FMOD-P-17)。'
const GENERATED_DIRS = ['src/admin/api/generated/', 'src/search/api/generated/']
const GENERATED_FILES = GENERATED_DIRS.map((dir) => dir + '**')

// このパッケージを import してよいのは、ゾーンの定義で許した 1 ファイルだけ(CR-5)。
const RESTRICTED_PACKAGES = [
  {
    name: 'markdown-it',
    allowKey: 'allowMarkdownIt',
    message: '依存ルール(CR-5): markdown-it は chat/lib/markdown.ts だけで import します。',
  },
  {
    name: 'eventsource-parser',
    allowKey: 'allowEventSourceParser',
    message:
      '依存ルール(CR-5): eventsource-parser は chat/api/answerStream.ts だけで import します。',
  },
]

/**
 * ゾーンの定義から、規則のオプションを組み立てる。
 *
 * - allow: import してよいモジュール(自分自身を含む)。ここにない `@/` のモジュールは禁止
 * - allowTypeOnly: `import type` だけ許すモジュール
 * - allowSubpaths: 禁止したモジュールのうち、例外として許す配下。{ モジュール名: [配下の名前] }(`queries/meta` など)
 * - vuetify: 'none' 全面禁止 / 'types' 型の import だけ可 / 'any' 部品は可(createVuetify と vuetify/styles は不可)
 *            / 'setup' すべて可(setupVuetify.ts) / 'main' vuetify/styles だけ可(main.ts)
 * - vueQuery: 'none' 禁止 / 'types' 型の import だけ可 / 'any' 可
 * - vue: 'any' 可 / 'types' 型の import だけ可 / 'none' 禁止
 * - banVueRouter: vue-router の import を禁止する
 * - allowHttp: fetch・XMLHttpRequest・@hey-api/* を使ってよい(R3)
 * - allowApiPaths: 書いてよい API のパスの文字列(ADMIN_API_PATH・SEARCH_API_PATH・CHAT_API_PATH。R3・CR-6)
 * - allowMarkdownIt・allowEventSourceParser: そのパッケージを import してよい(CR-5)
 * - allowMdiJs: @mdi/js を import してよい(R12)
 * - banVueFiles: `.vue` の import を禁止する(純粋なモジュール)
 * - allowGenerated: 自分のアプリの公開口の中身(生成コードなど。`@/admin/api/**`・`@/search/api/**`)を import してよい(各 api の中だけ)
 * - vueMessage: `vue` を制限するゾーンのメッセージ
 * - app: ゾーンの属するアプリ('shared'・'admin'・'search'・'chat'・'account')。相手のアプリを丸ごと禁止する(R1・SR-1)。未所属は持たない
 * - rule: メッセージに出す依存ルールの番号(層の向きによる禁止の理由)
 * - unclassified: どのゾーンにも属さないファイル(ファイルがあること自体を違反にする)
 */
function buildRules(zone) {
  const {
    allow = [],
    allowTypeOnly = [],
    allowSubpaths = {},
    vuetify = 'none',
    vueQuery = 'none',
    vue: vueMode = 'any',
    banVueRouter = false,
    allowHttp = false,
    allowApiPaths = [],
    allowMdiJs = false,
    banVueFiles = false,
    allowGenerated = false,
    vueMessage,
    app,
    unclassified = false,
    rule = '層の向き',
  } = zone

  const isAllowed = (name) => allow.includes(name) || allowTypeOnly.includes(name)
  const foreign = app ? FOREIGN_APPS[app] : { apps: [] }
  // 相手のアプリのモジュールは下の丸ごとの禁止が報告するので、モジュールごとの禁止から外す(二重に報告しない)。
  const restrictedModules = ALL_MODULES.filter(
    (name) => !isAllowed(name) && !foreign.apps.includes(appOfModule(name)),
  )
  const patterns = []
  const paths = []

  if (foreign.apps.length > 0) {
    patterns.push({
      group: foreign.apps.flatMap((name) => withChildren(APP_ROOTS[name])),
      message: foreign.message,
    })
  }

  const fullyRestricted = restrictedModules.filter((name) => !(name in allowSubpaths))
  if (fullyRestricted.length > 0) {
    patterns.push({
      group: fullyRestricted.flatMap((name) => withChildren(MODULES[name])),
      message: `依存ルール(${rule}): このゾーンから import できないモジュールです(設計 F 6 章・SFE 13 章。層の向きは F 2.2・SFE 13.2)。`,
    })
  }
  // 配下の一部だけ許すモジュールは、否定のパターン(`!`)では書けない(親が除外されていると再許可されない)ので、
  // 「モジュール自身、または許す配下以外の配下」に一致する正規表現で書く。
  for (const [name, subpaths] of Object.entries(allowSubpaths)) {
    patterns.push({
      regex: `^${MODULES[name]}(?:/(?!(?:${subpaths.join('|')})(?:/|$)).*)?$`,
      message: `依存ルール(R9・R10): このゾーンは ${MODULES[name]} のうち ${subpaths.join('・')} だけ import できます。`,
    })
  }
  if (allowTypeOnly.length > 0) {
    patterns.push({
      group: allowTypeOnly.flatMap((name) => withChildren(MODULES[name])),
      allowTypeImports: true,
      message:
        '依存ルール(R5・R7・SR-4・SR-8・CR-3・CR-4): このモジュールからは型(import type)だけ import できます。',
    })
  }
  patterns.push({
    // `../x`・`./../x`・`..` のいずれも止める。
    regex: PARENT_RELATIVE_IMPORT,
    message:
      '層をまたぐ相対 import を避けるため、親ディレクトリへの相対 import は禁止です。`@/` を使ってください。',
  })
  if (banVueFiles) {
    patterns.push({
      group: ['**/*.vue'],
      message: '依存ルール(R5・R6・SR-4・SR-7): .vue は import できません。',
    })
  }
  // 公開口(`@/admin/api`・`@/search/api`)以外の深い import は禁止する(生成コードを含む。R2・SR-2・E 11.1)。
  // api を丸ごと禁止するゾーンは、上のグループが掛かる(二重に報告しない)。
  if (!allowGenerated) {
    for (const { module, message } of API_DEEP_IMPORT_RULES) {
      if (isAllowed(module)) patterns.push({ group: [`${MODULES[module]}/**`], message })
    }
  }
  if (!allowHttp) {
    patterns.push({
      group: ['@hey-api/*'],
      message: `依存ルール(R3): @hey-api/* は ${HTTP_PLACES} の中だけです。`,
    })
  }
  patterns.push({
    group: ['@mdi/font', '@mdi/font/**'],
    message:
      '依存ルール(R12): @mdi/font は使いません。アイコンは @mdi/js を shared/theme/icons.ts から。',
  })
  if (!allowMdiJs) {
    paths.push({
      name: '@mdi/js',
      message: '依存ルール(R12): @mdi/js は shared/theme/icons.ts だけで import します。',
    })
  }

  for (const { name, allowKey, message } of RESTRICTED_PACKAGES) {
    if (!zone[allowKey]) paths.push({ name, message })
  }

  if (banVueRouter) {
    paths.push({
      name: 'vue-router',
      message:
        '依存ルール(R1・R5・R6・R7・SR-4・SR-7): このゾーンは vue-router を import できません。',
    })
  }
  if (vueMode === 'types') {
    paths.push({
      name: 'vue',
      allowTypeImports: true,
      message: '依存ルール(R5): admin/lib は vue の型(import type)だけ import できます。',
    })
  }
  if (vueMode === 'none') {
    paths.push({
      name: 'vue',
      message:
        vueMessage ?? '依存ルール(SR-4): search/lib は vue を import しません(純粋。型も不可)。',
    })
  }
  if (vueQuery !== 'any') {
    paths.push({
      name: '@tanstack/vue-query',
      allowTypeImports: vueQuery === 'types',
      message:
        '依存ルール(R4・SR-3): @tanstack/vue-query は admin/queries/・admin/app/setupQuery.ts と search/queries/・search/app/setupQuery.ts だけで import します。',
    })
  }

  const vuetifyMessage = '依存ルール(R13): このファイルは vuetify の部品を import できません。'
  if (vuetify === 'none' || vuetify === 'types') {
    const allowTypeImports = vuetify === 'types'
    paths.push({ name: 'vuetify', allowTypeImports, message: vuetifyMessage })
    patterns.push({ group: ['vuetify/**'], allowTypeImports, message: vuetifyMessage })
  }
  if (vuetify === 'any') {
    paths.push({
      name: 'vuetify',
      importNames: ['createVuetify'],
      message:
        '依存ルール(R13): createVuetify を呼ぶのは admin/app/setupVuetify.ts・search/app/setupVuetify.ts・chat/app/setupVuetify.ts だけです。',
    })
    patterns.push({
      group: ['vuetify/styles'],
      message: '依存ルール(R13): vuetify/styles を import するのは各アプリの main.ts だけです。',
    })
  }
  if (vuetify === 'main') {
    paths.push({ name: 'vuetify', message: vuetifyMessage })
    patterns.push({ group: ['vuetify/**', '!vuetify/styles'], message: vuetifyMessage })
  }

  const rules = {
    'no-restricted-imports': ['error', { paths, patterns }],
  }
  rules['no-restricted-globals'] = [
    'error',
    ...(allowHttp
      ? []
      : [
          {
            name: 'fetch',
            message: `依存ルール(R3): fetch は ${HTTP_PLACES} の中だけで使います。`,
          },
          {
            name: 'XMLHttpRequest',
            message: `依存ルール(R3): XMLHttpRequest は ${HTTP_PLACES} の中だけで使います。`,
          },
        ]),
    {
      name: 'process',
      message:
        'src/ はブラウザで動く。Node の API(process)は使いません(型は vite/client だけ。tsconfig.app.json)。',
    },
    {
      name: 'Buffer',
      message:
        'src/ はブラウザで動く。Node の API(Buffer)は使いません(型は vite/client だけ。tsconfig.app.json)。',
    },
    ...BARE_TIMER_NAMES.map((name) => ({ name, message: BARE_TIMER_MESSAGE })),
    {
      name: 'localStorage',
      message: '依存ルール(R14): ユーザー設定を持たないので、localStorage は使いません。',
    },
    {
      name: 'sessionStorage',
      message: '依存ルール(R14): ユーザー設定を持たないので、sessionStorage は使いません。',
    },
  ]
  rules['no-restricted-properties'] = [
    'error',
    // `window.setTimeout` は許す(戻り値が number)。`globalThis.*` は、テストの型検査(Node の型が効く)では Timeout になる。
    ...BARE_TIMER_NAMES.map((property) => ({
      object: 'globalThis',
      property,
      message: BARE_TIMER_MESSAGE,
    })),
    ...['window', 'globalThis'].flatMap((object) => [
      ...(allowHttp
        ? []
        : [
            {
              object,
              property: 'fetch',
              message: `依存ルール(R3): fetch は ${HTTP_PLACES} の中だけで使います。`,
            },
            {
              object,
              property: 'XMLHttpRequest',
              message: `依存ルール(R3): XMLHttpRequest は ${HTTP_PLACES} の中だけで使います。`,
            },
          ]),
      { object, property: 'localStorage', message: '依存ルール(R14): localStorage は使いません。' },
      {
        object,
        property: 'sessionStorage',
        message: '依存ルール(R14): sessionStorage は使いません。',
      },
    ]),
  ]
  // 動的 import と import.meta.glob は使わない(ルートはすべて同期 import。FMOD-P-17)。
  const syntaxRules = [
    { selector: 'ImportExpression', message: SYNC_IMPORT_MESSAGE },
    {
      selector:
        "CallExpression > MemberExpression.callee[object.type='MetaProperty'][property.name=/^glob(Eager)?$/]",
      message: SYNC_IMPORT_MESSAGE,
    },
  ]
  for (const [apiPath, places] of Object.entries(API_PATH_PLACES)) {
    if (allowApiPaths.includes(apiPath)) continue
    const message = `依存ルール(R3): '${apiPath}' は ${places} の中だけに書きます。`
    // esquery の正規表現では `/` を `\/` にエスケープする。
    const pathRegex = `/${apiPath.replaceAll('/', '\\/')}/`
    syntaxRules.push(
      { selector: `Literal[value=${pathRegex}]`, message },
      { selector: `TemplateElement[value.raw=${pathRegex}]`, message },
    )
  }
  if (unclassified) {
    syntaxRules.push({
      selector: 'Program',
      message:
        'このファイルは eslint.config.js のどのゾーンにも属しません。新しいディレクトリ・ファイルは、依存ルールのゾーン(sourceZones)に足してください。',
    })
  }
  rules['no-restricted-syntax'] = ['error', ...syntaxRules]
  return rules
}

/** テストと tests/ に適用する規則(F 6 章): R2・SR-2 と、R3 のうち fetch・XMLHttpRequest の呼び出しと @hey-api/* の import の禁止だけ。 */
function buildTestRules() {
  return {
    'no-restricted-imports': [
      'error',
      {
        patterns: [
          {
            group: ['@/admin/api/**'],
            message:
              '依存ルール(R2): テストでも生成コードなど admin/api/ の中身を直接 import しません。型は @/admin/api(公開口)から。',
          },
          {
            // `../../src/admin/api/errors/…` や `…/generated/…` のような相対パスでの回避も止める(公開口 `…/admin/api` 自身は可)。
            // admin/api の中の `./generated` などは、`admin/api` を含まないので対象外。
            regex: '(?:^|/)admin/api/.',
            message:
              '依存ルール(R2): テストでも admin/api/ の中身を相対パスで直接 import しません。公開口 @/admin/api から。',
          },
          {
            group: ['@/search/api/**'],
            message:
              '依存ルール(SR-2): テストでも生成コードなど search/api/ の中身を直接 import しません。型は @/search/api(公開口)から。',
          },
          {
            // admin/api と同じ形(相対パスでの回避も止める。search/api の中の `./generated` などは対象外)。
            regex: '(?:^|/)search/api/.',
            message:
              '依存ルール(SR-2): テストでも search/api/ の中身を相対パスで直接 import しません。公開口 @/search/api から。',
          },
          {
            group: ['@/chat/api/**'],
            message:
              '依存ルール(CR-2): テストでも chat/api/ の中身を直接 import しません。型は @/chat/api(公開口)から。',
          },
          {
            regex: '(?:^|/)chat/api/.',
            message:
              '依存ルール(CR-2): テストでも chat/api/ の中身を相対パスで直接 import しません。公開口 @/chat/api から。',
          },
          {
            group: ['@/account/api/**'],
            message:
              '依存ルール(CR-2): テストでも account/api/ の中身を直接 import しません。型は @/account/api(公開口)から。',
          },
          {
            regex: '(?:^|/)account/api/.',
            message:
              '依存ルール(CR-2): テストでも account/api/ の中身を相対パスで直接 import しません。公開口 @/account/api から。',
          },
          {
            group: ['@hey-api/*'],
            message: '依存ルール(R3): テストでも @hey-api/* を import しません。',
          },
        ],
      },
    ],
    // 動的 import() は no-restricted-imports の対象外なので、生成コードへの直接 import だけ別に止める。
    'no-restricted-syntax': [
      'error',
      {
        selector: 'ImportExpression[source.value=/(^|\\/)admin\\/api\\//]',
        message:
          '依存ルール(R2): テストでも生成コードなど admin/api/ の中身を直接 import しません。',
      },
      {
        selector: 'ImportExpression[source.value=/(^|\\/)search\\/api\\//]',
        message:
          '依存ルール(SR-2): テストでも生成コードなど search/api/ の中身を直接 import しません。',
      },
      {
        selector: 'ImportExpression[source.value=/(^|\\/)chat\\/api\\//]',
        message: '依存ルール(CR-2): テストでも chat/api/ の中身を直接 import しません。',
      },
      {
        selector: 'ImportExpression[source.value=/(^|\\/)account\\/api\\//]',
        message: '依存ルール(CR-2): テストでも account/api/ の中身を直接 import しません。',
      },
    ],
    // fetch の差し替え(globalThis.fetch = …)は呼び出しではないので、プロパティは検査しない。
    'no-restricted-globals': [
      'error',
      {
        name: 'fetch',
        message: '依存ルール(R3): テストでも fetch を直接呼びません(差し替えは fetchStub)。',
      },
      {
        name: 'XMLHttpRequest',
        message: '依存ルール(R3): テストでも XMLHttpRequest を使いません。',
      },
    ],
  }
}

/** tests の規則のオプションに、パターンと構文の規則を足す(同じ規則のブロックが複数あると後が前を置き換えるため、1 ブロックにする)。 */
function extendTestRules({ patterns, syntaxRules }) {
  const testRules = buildTestRules()
  const [, testImportOptions] = testRules['no-restricted-imports']
  const [, ...testSyntaxRules] = testRules['no-restricted-syntax']
  return {
    ...testRules,
    'no-restricted-imports': [
      'error',
      { ...testImportOptions, patterns: [...testImportOptions.patterns, ...patterns] },
    ],
    'no-restricted-syntax': ['error', ...testSyntaxRules, ...syntaxRules],
  }
}

/**
 * テストの補助から、アプリ(`admin`・`search`)への依存を止める規則(静的・動的・型の位置の import)。
 * `@/<app>`・`@/<app>/**` と、`./`・`../` で始まり `<app>` という区切りを含む相対の指定を止める。型だけの import も止める。
 * tests/support/shared/(F 6 章の注記)と、tests/support/admin/・search/ の相互(SR-6)で使う。
 */
function appIsolationRules(appName, messages) {
  // esquery の正規表現(`/` を `\/` にエスケープする)。
  const specifierRegex = `/^(?:@\\/${appName}(?:\\/|$)|\\.{1,2}\\/(?:.*\\/)?${appName}(?:\\/|$))/`
  return {
    patterns: [
      { regex: `^\\.{1,2}/(?:.*/)?${appName}(?:/|$)`, message: messages.relative },
      // allowTypeImports は付けない(型だけの import も禁止)。
      { group: withChildren(`@/${appName}`), message: messages.alias },
    ],
    syntaxRules: [
      {
        selector: `ImportExpression[source.value=${specifierRegex}]`,
        message: messages.dynamicImport,
      },
      {
        // `type T = import('…').X` と `typeof import('…')`。typescript-eslint 8.74 では source が Literal そのもの。
        selector: `TSImportType[source.value=${specifierRegex}]`,
        message: messages.typeImport,
      },
    ],
  }
}

/**
 * tests/support/shared/ に適用する規則(F 6 章の注記「tests/support/shared/ の依存の制限」。Search・Chat にも同じ考え方を広げる)。
 * shared はどのアプリにも依存しない共通のテスト基盤なので、tests の規則に加えて、どのアプリへの依存(公開口の型を含む)も禁止する。
 */
function buildTestsSupportSharedRules() {
  const prefix = '依存ルール(tests/support/shared):'
  const apps = [
    { appName: 'admin', apiLabel: 'Admin', apiPath: '/api/admin/v1' },
    { appName: 'search', apiLabel: 'Search', apiPath: '/api/search/v1' },
    { appName: 'chat', apiLabel: 'Chat', apiPath: '/api/chat/v1' },
    // Auth API は全 View が使うので、パスは禁止しない。
    { appName: 'account' },
  ]
  const patterns = []
  const syntaxRules = []
  for (const { appName, apiLabel, apiPath } of apps) {
    const isolation = appIsolationRules(appName, {
      // tests/support/<app>/・src/<app>/ のほか、tests/e2e/<app>/ なども止める。
      relative: `${prefix} shared から ${appName} という名前のディレクトリへの相対 import はしません(shared は ${appName} に依存しない共通基盤)。`,
      alias: `${prefix} shared は @/${appName}・@/${appName}/** を import しません。shared では公開口 @/${appName}/api の型も使えません。`,
      dynamicImport: `${prefix} shared から ${appName}(@/${appName}/**・${appName} という名前のディレクトリ)を動的 import() しません。`,
      typeImport: `${prefix} shared は型の位置の import() でも ${appName}(@/${appName}/**・${appName} という名前のディレクトリ)を参照しません。shared では公開口 @/${appName}/api の型も使えません。`,
    })
    patterns.push(...isolation.patterns)
    syntaxRules.push(...isolation.syntaxRules)
    if (apiPath === undefined) continue

    const apiPathMessage = `${prefix} shared には ${apiLabel} API のパス '${apiPath}' を書きません(モックのパスも。${appName} 固有のものは tests/support/${appName}/ に置く)。`
    // esquery の正規表現では `/` を `\/` にエスケープする。
    const apiPathRegex = `/${apiPath.replaceAll('/', '\\/')}/`
    syntaxRules.push(
      { selector: `Literal[value=${apiPathRegex}]`, message: apiPathMessage },
      { selector: `TemplateElement[value.raw=${apiPathRegex}]`, message: apiPathMessage },
    )
  }
  return extendTestRules({ patterns, syntaxRules })
}

const otherAppsOf = (ownApp) => Object.keys(APP_ROOTS).filter((name) => name !== ownApp)

const mergeRules = (ruleSets) => ({
  patterns: ruleSets.flatMap((ruleSet) => ruleSet.patterns),
  syntaxRules: ruleSets.flatMap((ruleSet) => ruleSet.syntaxRules),
})

/**
 * tests/support/<app>/ に適用する規則(SR-6: 互いに、また相手のアプリの src を import しない)。
 * SR-1 をテストの補助に広げたもの。tests の規則に、相手のアプリへの依存の禁止を足す。
 */
function buildTestsSupportAppRules(ownApp) {
  const prefix = '依存ルール(SR-6):'
  const isolations = otherAppsOf(ownApp).map((otherApp) =>
    appIsolationRules(otherApp, {
      relative: `${prefix} tests/support/${ownApp}/ から ${otherApp} という名前のディレクトリ(tests/support/${otherApp}/・src/${otherApp}/ など)への相対 import はしません。`,
      alias: `${prefix} tests/support/${ownApp}/ は @/${otherApp}・@/${otherApp}/** を import しません(型も不可)。`,
      dynamicImport: `${prefix} tests/support/${ownApp}/ から ${otherApp}(@/${otherApp}/**・${otherApp} という名前のディレクトリ)を動的 import() しません。`,
      typeImport: `${prefix} tests/support/${ownApp}/ は型の位置の import() でも ${otherApp}(@/${otherApp}/**・${otherApp} という名前のディレクトリ)を参照しません。`,
    }),
  )
  return extendTestRules(mergeRules(isolations))
}

const API_RULE_NAMES = { admin: 'R2', search: 'SR-2', chat: 'CR-2', account: 'CR-2' }

/**
 * src/<app>/ の中に置いたテスト(`*.test.ts`)に適用する規則(SR-1・R2・SR-2・CR-2 の相対パス版)。
 * ソースのゾーンに属さない(テストは tests の規則になる)ので、次を tests の規則に足す。
 * - SR-1: 相手のアプリを import しない(素通りしないように)。
 * - R2・SR-2・CR-2: アプリ内の親ディレクトリへの相対パス(`../api/generated/…`)で API の中身を import しない。
 *   tests の規則の regex は、パスに `admin/api` などを含む場合だけ止まるので、これを補う。
 *   公開口(`../api`・`../api/index`)と、API の中のテストの `./generated`(`api/` を含まない)は許可する。
 */
function buildAppSourceTestRules(ownApp) {
  const prefix = '依存ルール(SR-1):'
  const isolations = otherAppsOf(ownApp).map((otherApp) =>
    appIsolationRules(otherApp, {
      relative: `${prefix} src/${ownApp}/ のテストから ${otherApp} という名前のディレクトリ(src/${otherApp}/・tests/support/${otherApp}/ など)への相対 import はしません。`,
      alias: `${prefix} src/${ownApp}/ のテストは @/${otherApp}・@/${otherApp}/** を import しません(型も不可。共有するものは shared/ に置く)。`,
      dynamicImport: `${prefix} src/${ownApp}/ のテストから ${otherApp}(@/${otherApp}/**・${otherApp} という名前のディレクトリ)を動的 import() しません。`,
      typeImport: `${prefix} src/${ownApp}/ のテストは型の位置の import() でも ${otherApp}(@/${otherApp}/**・${otherApp} という名前のディレクトリ)を参照しません。`,
    }),
  )
  const isolation = mergeRules(isolations)
  const apiMessage = `依存ルール(${API_RULE_NAMES[ownApp]}): テストでも ${ownApp}/api/ の中身を、親ディレクトリへの相対パス(../api/…)で直接 import しません。公開口 @/${ownApp}/api から。`
  // `api/` セグメントの下のうち、公開口(`api`・`api/index`)以外。`shared/api` などの無関係な `api/` を巻き込まないよう、
  // src/shared・tests のテストにはこの規則を掛けない。
  const apiInternalRegex = '^\\.{1,2}/(?:.*/)?api/(?!index(?:\\.ts)?$).+'
  // esquery の正規表現では `/` を `\/` にエスケープする。
  const apiInternalEsqueryRegex = `/${apiInternalRegex.replaceAll('/', '\\/')}/`
  return extendTestRules({
    patterns: [...isolation.patterns, { regex: apiInternalRegex, message: apiMessage }],
    syntaxRules: [
      ...isolation.syntaxRules,
      {
        selector: `ImportExpression[source.value=${apiInternalEsqueryRegex}]`,
        message: apiMessage,
      },
    ],
  })
}

/**
 * ゾーン: ソースのファイルの集合と、その規則。`files` は互いに重ならないようにする。
 * `.vue` と `.ts` で vuetify の扱いが違うゾーン(R13)は、2 つに分ける。
 */
// ゾーン名の先頭 → そのゾーンが他のモジュールを import できない理由の依存ルール番号(F 6 章・SFE 13.2)。
const RULE_BY_ZONE = [
  ['shared-', 'R1'],
  ['admin-api', 'R17'],
  ['admin-lib', 'R5'],
  ['admin-queries', 'R6'],
  ['admin-composables', 'R16'],
  ['admin-components', 'R7'],
  ['admin-templates', 'R7'],
  ['admin-dialogs', 'R9'],
  ['admin-shell', 'R10'],
  ['admin-feature-', 'R8'],
  ['admin-router', 'R11'],
  ['admin-app', 'R15'],
  ['main', 'R15'],
  ['search-api', 'SR-10'],
  ['search-lib', 'SR-4'],
  ['search-queries', 'SR-7'],
  ['search-composables', 'SR-9'],
  ['search-components', 'SR-8'],
  // pages が import できない search のモジュールは app だけ(search/app/ を import するのは search/main.ts だけ)。
  ['search-pages', 'SR-5'],
  ['search-app', 'SR-5'],
  ['search-main', 'SR-5'],
  ['chat-lib', 'CR-3'],
  ['chat-', 'CR-4'],
  ['account-lib', 'CR-3'],
  ['account-', 'CR-4'],
]

// ゾーン名の先頭からアプリを決める(`main` は Admin の src/main.ts)。
const appOfZone = (name) => {
  if (name.startsWith('shared-')) return 'shared'
  if (name.startsWith('search-')) return 'search'
  if (name.startsWith('chat-')) return 'chat'
  if (name.startsWith('account-')) return 'account'
  return 'admin'
}

function sourceZone(name, files, spec, ignores = []) {
  const rule = RULE_BY_ZONE.find(([prefix]) => name.startsWith(prefix))?.[1]
  return {
    name: `loreley/zone/${name}`,
    files,
    ignores: [...TEST_FILES, ...GENERATED_FILES, ...ignores],
    // ゾーンの所属を確認するテスト(dependencyRules.test.ts)が読む。重なると、印が複数付く。
    settings: { [`loreley-zone:${name}`]: true },
    rules: buildRules({ ...spec, app: appOfZone(name), rule }),
  }
}

const vueFiles = (dir) => [`${dir}/**/*.vue`]
const tsFiles = (dir) => [`${dir}/**/*.ts`]

// 層の向き(下の層だけを import する)。同じ層どうしは、規則に書いたもの以外は禁止。
const BELOW_COMPONENTS = ['lib', 'composables', ...SHARED_MODULES]

// vuetify の部品を import してよいのは、.vue(と shared/theme・app の一部)だけ(R13。Search は SFE 13.3)。
const vuetifyVueOnly = (name, dir, spec) => [
  sourceZone(`${name}-vue`, vueFiles(dir), { ...spec, vuetify: 'any' }),
  sourceZone(`${name}-ts`, tsFiles(dir), { ...spec, vuetify: 'types' }),
]

// app/ の 3 つのゾーン: setupVuetify.ts(R13: vuetify・createVuetify)・setupQuery.ts(R4・SR-3: vue-query)・その他。
// Chat は vue-query を使わないので setupQuery.ts のゾーンを持たない。
const appZones = (appName, dir, spec) => [
  sourceZone(`${appName}-app-setup-vuetify`, [`${dir}/setupVuetify.ts`], {
    ...spec,
    vuetify: 'setup',
  }),
  sourceZone(`${appName}-app-setup-query`, [`${dir}/setupQuery.ts`], { ...spec, vueQuery: 'any' }),
  sourceZone(`${appName}-app`, [`${dir}/**/*.{ts,vue}`], spec, [
    `${dir}/setupVuetify.ts`,
    `${dir}/setupQuery.ts`,
  ]),
]

const sourceZones = [
  // ── 層 0: shared(R1: admin/・search/・vue-router・vue-query・生成コードを import しない)
  sourceZone('shared-theme-icons', ['src/shared/theme/icons.ts'], {
    allow: SHARED_MODULES,
    vuetify: 'any',
    banVueRouter: true,
    allowMdiJs: true,
  }),
  sourceZone(
    'shared-theme',
    ['src/shared/theme/**/*.{ts,vue}'],
    { allow: SHARED_MODULES, vuetify: 'any', banVueRouter: true },
    ['src/shared/theme/icons.ts'],
  ),
  ...vuetifyVueOnly('shared-ui', 'src/shared/ui', { allow: SHARED_MODULES, banVueRouter: true }),
  sourceZone('shared-api', ['src/shared/api/**/*.ts'], {
    allow: ['sharedApi', 'sharedLib'],
    banVueRouter: true,
    allowHttp: true,
    allowApiPaths: [ADMIN_API_PATH, CHAT_API_PATH, AUTH_API_PATH],
    banVueFiles: true,
  }),
  sourceZone('shared-lib', ['src/shared/lib/**/*.ts'], {
    allow: ['sharedLib'],
    banVueRouter: true,
    banVueFiles: true,
  }),

  // ── 層 1: admin/api(R17: shared/api と自分の generated だけ。R3: HTTP の入口)
  sourceZone('admin-api', ['src/admin/api/**/*.ts'], {
    allow: ['api', 'sharedApi'],
    allowHttp: true,
    allowApiPaths: [ADMIN_API_PATH],
    allowGenerated: true,
    banVueFiles: true,
  }),
  // ── 層 1: admin/lib(R5: 純粋。型は公開口 @/admin/api から可)
  sourceZone('admin-lib', ['src/admin/lib/**/*.ts'], {
    allow: ['lib', ...SHARED_MODULES],
    allowTypeOnly: ['api'],
    vue: 'types',
    banVueRouter: true,
    banVueFiles: true,
  }),

  // ── 層 2: admin/queries(R6: UI を知らない)
  sourceZone('admin-queries', ['src/admin/queries/**/*.ts'], {
    allow: ['queries', 'api', 'lib', 'sharedApi', 'sharedLib'],
    vueQuery: 'any',
    banVueRouter: true,
    banVueFiles: true,
  }),
  // ── 層 2: admin/composables(R16。vue-query の型は useViewState.ts だけ)
  sourceZone(
    'admin-composables',
    ['src/admin/composables/**/*.ts'],
    { allow: ['composables', 'api', 'lib', ...SHARED_MODULES], banVueFiles: true },
    ['src/admin/composables/useViewState.ts'],
  ),
  sourceZone('admin-composables-use-view-state', ['src/admin/composables/useViewState.ts'], {
    allow: ['composables', 'api', 'lib', ...SHARED_MODULES],
    vueQuery: 'types',
    banVueFiles: true,
  }),

  // ── 層 3: admin/components・admin/templates(R7: データ取得を知らない。api は型だけ)
  ...vuetifyVueOnly('admin-components', 'src/admin/components', {
    allow: ['components', ...BELOW_COMPONENTS],
    allowTypeOnly: ['api'],
    banVueRouter: true,
  }),
  ...vuetifyVueOnly('admin-templates', 'src/admin/templates', {
    allow: ['templates', ...BELOW_COMPONENTS],
    allowTypeOnly: ['api'],
    banVueRouter: true,
  }),

  // ── 層 4: admin/dialogs(R9)・admin/shell(R10)
  // 設計 1.2 の「主な入力」と R9・R10 に合わせて絞っている(dialogs は queries(書き込み)・components・api・lib・composables、
  // shell は composables・queries/meta・lib と api の型)。R9・R10 が禁止を明記せず、層の向き(F 2.2)でも許されるものは許す。
  ...vuetifyVueOnly('admin-dialogs', 'src/admin/dialogs', {
    allow: ['dialogs', 'api', 'components', 'composables', 'lib', ...SHARED_MODULES],
    // R9: queries は mutations だけ。
    allowSubpaths: { queries: ['mutations'] },
  }),
  ...vuetifyVueOnly('admin-shell', 'src/admin/shell', {
    allow: ['shell', 'composables', 'lib', ...SHARED_MODULES],
    allowTypeOnly: ['api'],
    // R10: queries は meta だけ。
    allowSubpaths: { queries: ['meta'] },
  }),

  // ── 層 5: admin/features/<A>(R8: 他の features・router・app を import しない)
  ...FEATURES.flatMap((name) =>
    vuetifyVueOnly(`admin-feature-${name}`, `src/admin/features/${name}`, {
      allow: [
        `feature-${name}`,
        'queries',
        'api',
        'components',
        'templates',
        'dialogs',
        ...BELOW_COMPONENTS,
      ],
    }),
  ),

  // ── 層 6: admin/router(R11: features のページ・templates(404)・lib だけ。queries・shell・app は import しない)
  // vuetify は R13 の列挙に無いので、.vue も含めて import しない(404 ページは shared/ui の部品を使う)。
  sourceZone('admin-router', ['src/admin/router/**/*.{ts,vue}'], {
    // composables は、ガードのタイトル更新などで使う(FMOD-U-10)。R11 が禁止していない。
    allow: ['router', 'templates', 'composables', 'lib', ...ALL_FEATURES, ...SHARED_MODULES],
  }),

  // ── 層 7: admin/app(R4: vue-query は setupQuery.ts だけ。R13: vuetify・createVuetify は setupVuetify.ts だけ)
  ...appZones('admin', 'src/admin/app', { allow: [...ADMIN_MODULES, ...SHARED_MODULES] }),

  // ── main.ts(R15: admin/app を import するのは Admin の src/main.ts だけ。vuetify/styles は main.ts だけ)
  sourceZone('main', ['src/main.ts'], {
    allow: ['app', 'api', ...SHARED_MODULES],
    vuetify: 'main',
  }),

  // ── Search(SFE 13.2・13.3)。層は 1 api・lib → 2 queries・composables → 3 components → 4 pages → 5 app → 6 main.ts。
  // admin/ との相互の import は、ゾーンのアプリ(appOfZone)で丸ごと禁止する(SR-1)。
  // assets/(画像)は TS・Vue のファイルを持たないのでゾーンを作らない(SFE v0.2 11 章)。components からの画像の import は
  // モジュール(MODULES)に無いので、どの規則にも掛からない(SFE-U-13)。
  // 層 1: search/api(SR-10: shared/api と自分の generated だけ。R3: HTTP の入口)
  sourceZone('search-api', ['src/search/api/**/*.ts'], {
    allow: ['searchApi', 'sharedApi'],
    allowHttp: true,
    allowApiPaths: [SEARCH_API_PATH],
    allowGenerated: true,
    banVueFiles: true,
  }),
  // 層 1: search/lib(SR-4: 純粋。vue は型も不可。型は公開口 @/search/api から可)
  sourceZone('search-lib', ['src/search/lib/**/*.ts'], {
    allow: ['searchLib', ...SHARED_MODULES],
    allowTypeOnly: ['searchApi'],
    vue: 'none',
    banVueRouter: true,
    banVueFiles: true,
  }),
  // 層 2: search/queries(SR-7: components・pages・app・vue-router・vuetify を import しない。SR-3: vue-query は可。
  // composables は同じ層で、SR-7 に許可が無いので不可。shared/ui・shared/theme は UI なので不可(Admin の R6 と同じ))
  sourceZone('search-queries', ['src/search/queries/**/*.ts'], {
    allow: ['searchQueries', 'searchApi', 'searchLib', 'sharedApi', 'sharedLib'],
    vueQuery: 'any',
    banVueRouter: true,
    banVueFiles: true,
  }),
  // 層 2: search/composables(SR-9: components・pages・app を import しない。vue・vue-router・lib・queries は可)
  sourceZone('search-composables', ['src/search/composables/**/*.ts'], {
    allow: ['searchComposables', 'searchQueries', 'searchApi', 'searchLib', ...SHARED_MODULES],
    banVueFiles: true,
  }),
  // 層 3: search/components(SR-8: queries・@/search/api の値・pages・app を import しない。api は型だけ。データは props で受ける)
  ...vuetifyVueOnly('search-components', 'src/search/components', {
    allow: ['searchComponents', 'searchComposables', 'searchLib', ...SHARED_MODULES],
    allowTypeOnly: ['searchApi'],
  }),
  // 層 4: search/pages(app 以外の下の層を import してよい。vuetify は SFE 13.3 で components だけなので不可)
  sourceZone('search-pages', ['src/search/pages/**/*.{ts,vue}'], {
    allow: SEARCH_MODULES.filter((name) => name !== 'searchApp').concat(SHARED_MODULES),
  }),
  // 層 5: search/app(SR-3: vue-query は setupQuery.ts だけ。R13: vuetify・createVuetify は setupVuetify.ts だけ)
  ...appZones('search', 'src/search/app', { allow: [...SEARCH_MODULES, ...SHARED_MODULES] }),
  // 層 6: search/main.ts(SR-5: app・@/search/api(configureSearchApiClient)・vuetify/styles・shared/theme/global.css だけ)
  sourceZone('search-main', ['src/search/main.ts'], {
    allow: ['searchApp', 'searchApi', 'sharedTheme'],
    vuetify: 'main',
  }),

  // ── Chat(CFE 3 章)。層は 1 api・lib → 2 composables → 3 components → 4 pages → 5 app → 6 main.ts。
  // vue-router と vue-query はどのゾーンでも使わない。
  // 層 1: chat/api(shared/api と HTTP だけ)。eventsource-parser は answerStream.ts だけ(CR-5)
  ...[
    { name: 'chat-api-answer-stream', files: ['src/chat/api/answerStream.ts'], parser: true },
    { name: 'chat-api', files: ['src/chat/api/**/*.ts'], parser: false },
  ].map(({ name, files, parser }) =>
    sourceZone(
      name,
      files,
      {
        allow: ['chatApi', 'sharedApi'],
        allowHttp: true,
        // Search API は、データソースの一覧(SEP-03)だけを読む(CFE 3 章)。
        allowApiPaths: [CHAT_API_PATH, SEARCH_API_PATH],
        allowEventSourceParser: parser,
        allowGenerated: true,
        banVueRouter: true,
        banVueFiles: true,
      },
      parser ? [] : ['src/chat/api/answerStream.ts'],
    ),
  ),
  // 層 1: chat/lib(CR-3: 純粋。vue は型も不可。型は公開口 @/chat/api から可)。markdown-it は markdown.ts だけ(CR-5)
  ...[
    { name: 'chat-lib-markdown', files: ['src/chat/lib/markdown.ts'], markdown: true },
    { name: 'chat-lib', files: ['src/chat/lib/**/*.ts'], markdown: false },
  ].map(({ name, files, markdown }) =>
    sourceZone(
      name,
      files,
      {
        allow: ['chatLib', ...SHARED_MODULES],
        allowTypeOnly: ['chatApi'],
        allowMarkdownIt: markdown,
        vue: 'none',
        vueMessage: '依存ルール(CR-3): chat/lib は vue を import しません(純粋。型も不可)。',
        banVueRouter: true,
        banVueFiles: true,
      },
      markdown ? [] : ['src/chat/lib/markdown.ts'],
    ),
  ),
  // 層 2: chat/composables
  sourceZone('chat-composables', ['src/chat/composables/**/*.ts'], {
    allow: ['chatComposables', 'chatApi', 'chatLib', ...SHARED_MODULES],
    banVueRouter: true,
    banVueFiles: true,
  }),
  // 層 3: chat/components(api は型だけ。データは props で受ける)
  ...vuetifyVueOnly('chat-components', 'src/chat/components', {
    allow: ['chatComponents', 'chatComposables', 'chatLib', ...SHARED_MODULES],
    allowTypeOnly: ['chatApi'],
    banVueRouter: true,
  }),
  // 層 4: chat/pages
  sourceZone('chat-pages', ['src/chat/pages/**/*.{ts,vue}'], {
    allow: CHAT_MODULES.filter((name) => name !== 'chatApp').concat(SHARED_MODULES),
    banVueRouter: true,
  }),
  // 層 5: chat/app
  sourceZone('chat-app-setup-vuetify', ['src/chat/app/setupVuetify.ts'], {
    allow: [...CHAT_MODULES, ...SHARED_MODULES],
    vuetify: 'setup',
    banVueRouter: true,
  }),
  sourceZone(
    'chat-app',
    ['src/chat/app/**/*.{ts,vue}'],
    { allow: [...CHAT_MODULES, ...SHARED_MODULES], banVueRouter: true },
    ['src/chat/app/setupVuetify.ts'],
  ),
  // 層 6: chat/main.ts(app・shared/theme・vuetify/styles だけ)
  sourceZone('chat-main', ['src/chat/main.ts'], {
    allow: ['chatApp', 'sharedTheme'],
    vuetify: 'main',
    banVueRouter: true,
  }),

  // ── account(認証の設計 11 章)。層は 1 api・lib → 3 components → 4 pages → 5 app → 6 main.ts。
  // HTTP は shared/api/authApi.ts を通すので、fetch と API のパスは書かない。
  sourceZone('account-api', ['src/account/api/**/*.ts'], {
    allow: ['accountApi', 'sharedApi'],
    allowGenerated: true,
    banVueRouter: true,
    banVueFiles: true,
  }),
  sourceZone('account-lib', ['src/account/lib/**/*.ts'], {
    allow: ['accountLib', ...SHARED_MODULES],
    allowTypeOnly: ['accountApi'],
    vue: 'none',
    vueMessage: '依存ルール(CR-3): account/lib は vue を import しません(純粋。型も不可)。',
    banVueRouter: true,
    banVueFiles: true,
  }),
  // components は api の型だけ(データは props で受ける)。
  ...vuetifyVueOnly('account-components', 'src/account/components', {
    allow: ['accountComponents', 'accountLib', ...SHARED_MODULES],
    allowTypeOnly: ['accountApi'],
    banVueRouter: true,
  }),
  sourceZone('account-pages', ['src/account/pages/**/*.{ts,vue}'], {
    allow: ACCOUNT_MODULES.filter((name) => name !== 'accountApp').concat(SHARED_MODULES),
    banVueRouter: true,
  }),
  sourceZone('account-app-setup-vuetify', ['src/account/app/setupVuetify.ts'], {
    allow: [...ACCOUNT_MODULES, ...SHARED_MODULES],
    vuetify: 'setup',
    banVueRouter: true,
  }),
  sourceZone(
    'account-app',
    ['src/account/app/**/*.{ts,vue}'],
    { allow: [...ACCOUNT_MODULES, ...SHARED_MODULES], banVueRouter: true },
    ['src/account/app/setupVuetify.ts'],
  ),
  sourceZone('account-main', ['src/account/main.ts'], {
    allow: ['accountApp', 'sharedTheme'],
    vuetify: 'main',
    banVueRouter: true,
  }),
]

// どのゾーンにも属さない src のファイル(新しいディレクトリ・想定外の置き場所)は、最も厳しい規則(`allow: []`)を
// 適用したうえで、ファイルがあること自体を違反にする。ゾーンを足し忘れても、検査の抜けにならない。
// 意図的な例外: テスト・生成コード・型宣言(.d.ts)。
const unclassifiedZone = {
  name: 'loreley/zone/unclassified',
  files: ['src/**/*.{ts,tsx,mts,cts,js,mjs,cjs,vue}'],
  ignores: [
    ...sourceZones.flatMap((zone) => zone.files),
    ...TEST_FILES,
    ...GENERATED_FILES,
    '**/*.d.ts',
  ],
  settings: { 'loreley-zone:unclassified': true },
  rules: buildRules({
    allow: [],
    banVueRouter: true,
    banVueFiles: true,
    unclassified: true,
    rule: '未所属',
  }),
}

export default defineConfig([
  {
    name: 'loreley/ignores',
    ignores: [
      'dist/',
      'dist-search/',
      'dist-chat/',
      'dist-account/',
      ...GENERATED_DIRS,
      'openapi/',
      'test-results/',
      'playwright-report/',
    ],
  },
  js.configs.recommended,
  tseslint.configs.recommended,
  vue.configs['flat/recommended'],
  {
    name: 'loreley/base',
    files: ['**/*.vue'],
    languageOptions: { parserOptions: { parser: tseslint.parser } },
  },
  {
    name: 'loreley/base-rules',
    files: ['**/*.{ts,vue}'],
    rules: {
      // 型検査(vue-tsc)が未定義の識別子を検出する。
      'no-undef': 'off',
      // verbatimModuleSyntax: `import { type X } from '…'` は副作用 import(`import '…'`)として残る。
      '@typescript-eslint/no-import-type-side-effects': 'error',
      'vue/multi-word-component-names': ['error', { ignores: ['App'] }],
      // OpenSearch の応答の本文など、外部由来の文字列を HTML として描かない(O1 のリクエスト送信。XSS の入口を作らない)。
      'vue/no-v-html': 'error',
    },
  },
  ...sourceZones,
  unclassifiedZone,
  {
    name: 'loreley/zone/tests',
    files: TEST_FILES,
    ignores: [
      TESTS_SUPPORT_SHARED_DIR + '**',
      TESTS_SUPPORT_ADMIN_DIR + '**',
      TESTS_SUPPORT_SEARCH_DIR + '**',
      TESTS_SUPPORT_CHAT_DIR + '**',
      TESTS_SUPPORT_ACCOUNT_DIR + '**',
      ADMIN_SOURCE_TEST_FILES,
      SEARCH_SOURCE_TEST_FILES,
      CHAT_SOURCE_TEST_FILES,
      ACCOUNT_SOURCE_TEST_FILES,
    ],
    settings: { 'loreley-zone:tests': true },
    rules: buildTestRules(),
  },
  {
    name: 'loreley/zone/tests-src-admin',
    files: [ADMIN_SOURCE_TEST_FILES],
    settings: { 'loreley-zone:tests-src-admin': true },
    rules: buildAppSourceTestRules('admin'),
  },
  {
    name: 'loreley/zone/tests-src-search',
    files: [SEARCH_SOURCE_TEST_FILES],
    settings: { 'loreley-zone:tests-src-search': true },
    rules: buildAppSourceTestRules('search'),
  },
  {
    name: 'loreley/zone/tests-src-chat',
    files: [CHAT_SOURCE_TEST_FILES],
    settings: { 'loreley-zone:tests-src-chat': true },
    rules: buildAppSourceTestRules('chat'),
  },
  {
    name: 'loreley/zone/tests-src-account',
    files: [ACCOUNT_SOURCE_TEST_FILES],
    settings: { 'loreley-zone:tests-src-account': true },
    rules: buildAppSourceTestRules('account'),
  },
  {
    name: 'loreley/zone/tests-support-shared',
    files: [TESTS_SUPPORT_SHARED_DIR + '**/*.ts'],
    settings: { 'loreley-zone:tests-support-shared': true },
    rules: buildTestsSupportSharedRules(),
  },
  {
    name: 'loreley/zone/tests-support-admin',
    files: [TESTS_SUPPORT_ADMIN_DIR + '**/*.ts'],
    settings: { 'loreley-zone:tests-support-admin': true },
    rules: buildTestsSupportAppRules('admin'),
  },
  {
    name: 'loreley/zone/tests-support-search',
    files: [TESTS_SUPPORT_SEARCH_DIR + '**/*.ts'],
    settings: { 'loreley-zone:tests-support-search': true },
    rules: buildTestsSupportAppRules('search'),
  },
  {
    name: 'loreley/zone/tests-support-chat',
    files: [TESTS_SUPPORT_CHAT_DIR + '**/*.ts'],
    settings: { 'loreley-zone:tests-support-chat': true },
    rules: buildTestsSupportAppRules('chat'),
  },
  {
    name: 'loreley/zone/tests-support-account',
    files: [TESTS_SUPPORT_ACCOUNT_DIR + '**/*.ts'],
    settings: { 'loreley-zone:tests-support-account': true },
    rules: buildTestsSupportAppRules('account'),
  },
  prettier,
])
