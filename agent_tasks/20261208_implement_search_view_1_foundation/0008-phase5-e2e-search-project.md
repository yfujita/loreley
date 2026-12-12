# 0008 フェーズ 5: ST-7 E2E の 2 つ目のプロジェクト

- 日付: 2026-12-12
- 担当: `code-implementer`(実装)、メインエージェント(E2E の実行・記録)
- プラン: `0002-work-plan.md` のフェーズ 5

## 実施した作業

Playwright に Search のプロジェクトと開発サーバーを足し、`globalSetup` を 2 つのサーバーを温める形にし、スモークの spec を 1 本置き、規約と README の E2E の範囲の表を更新した(SFE v0.1 9.2・SFE-P-22、v0.2 8 章、SFE-U-11)。

## 変更したファイル

- `apps/web/tests/support/shared/e2eServer.ts`: `E2E_SEARCH_PORT`(15174)・`E2E_SEARCH_BASE_URL`(`http://localhost:15174/search/`)。手動確認のポートのコメントを 5173・5174 に
- `apps/web/playwright.config.ts`: Admin の `chromium` に `testIgnore: '**/tests/e2e/search/**'`(名前・`use` は不変)。`search-chromium`(`testDir: 'tests/e2e/search'`、`baseURL` 明示)。`webServer` を配列に(Admin の要素は不変。Search は `npm run dev:search -- --port 15174 --strictPort`、`reuseExistingServer: false`、`LORELEY_DEV_API_TARGET=http://127.0.0.1:1`)。トップレベルの `use.baseURL` は Admin の値のまま
- `apps/web/tests/e2e/globalSetup.ts`: `config.projects[0]` 前提をやめ、`e2eServer.ts` の定数 2 つを `warmUp(browser, baseURL, 待つ要素)` で並行に温める。待つ要素は Admin が従来どおり `heading level 1`、Search が `heading level 1, name '文書を検索'`
- `apps/web/tests/e2e/search/smoke.spec.ts`(新規、2 件): (1) `./` が開き h1「文書を検索」が `toBeVisible`、(2) `foo/bar?x=1&source=a&source=b` を開くと `/search/?x=1&source=a&source=b` に置き換わり、`goBack()` で `/search/` に戻る(push なら戻った先で再び置き換わるので replace を確かめられる)。`tests/support/shared/e2eTest`(未モックの `/api/` の検出)を使用。`tests/support/search/` は作っていない(`shared/` の部品で足りた)
- `.claude/rules/e2e-testing.md`: 題名の「(Admin View)」を削除、構成に `tests/e2e/search/`・`tests/support/search/`、開発サーバーが 2 つ(15173・15174)で Admin の E2E だけでも Search のサーバーが起動することを追記、ポート、抜粋に Search の行、全件の行に `vite.shared.ts` と `search/`
- `apps/web/README.md`(正本): 前提・実行上の注意のポート、Playwright の説明(開発サーバー 2 つ)、spec の置き場の表に `search/`、project の説明、`tests/support/search/` の説明、範囲の表に Search の 3 行、全件の行(`vite.shared.ts` と `+ search/`)、ディレクトリ構成

## 判断・設計上の理由

1. スモークは `tests/e2e/search/smoke.spec.ts` に直接置いた(Search は 1 ページで、SFE 9.2 の置き場が `tests/e2e/search/`)。
2. 温めは Admin と Search が別プロセスなので並行にした。
3. 「全件」の行のローカルの範囲を `admin/ + infrastructure/ + search/` にし、規約の「方針」の行と README の本文も合わせた(共通基盤の変更は Search にも影響するため。プランの「全件の行への追記」より少し広い解釈で、document-reviewer の確認対象)。
4. README の範囲の表の Admin の行「`openapi/` の生成物 → `admin/`」は変えていない(和集合で読めば過大だが誤りではない)。`openapi/admin-v1.json` に絞るかはフェーズ 8 の文書レビューで検討する。

## 実機での確認

- **SFE-U-11**: Playwright は `.sr-only` の `h1` を**表示と見なした**。`globalSetup` の `waitFor`(既定の `state: 'visible'`)と spec の `toBeVisible()` の両方で通ったので、`state: 'attached'` への切り替えは不要で、待つ要素も h1 のままでよい(設計書の代替案のキーワード入力欄は要らない)。`.sr-only` が 1px の大きさを持ち、Playwright は `clip` を見ないためと考えられる。**タスク 2 への申し送り**: 視覚的に隠した要素も `toBeVisible` が通るので、見た目で隠れていることの検証には使えない。h1 を待つ `globalSetup` はタスク 2 でも変えずに済む(入力欄に替えてもよい)。
- `npx playwright test --list`: 全体 731 件・36 ファイル。`--project chromium` は 729 件・35 ファイル(基準と同じ。`admin/` 715・`infrastructure/` 14)、`--project search-chromium` は 2 件・1 ファイル(`search/smoke.spec.ts`)。`chromium` に `search/` の spec は 0 件、`search-chromium` は `search/smoke.spec.ts` だけ。
- **SFE-U-5(ローカル)**: `npx playwright test tests/e2e/admin/ tests/e2e/infrastructure/ tests/e2e/search/` は **731 件成功、18.5 分**(基準は 729 件・19.4 分)。Search の開発サーバーが増えた影響は見えない。Admin の E2E 全体を `tests/e2e/admin/` を含めて回しており、プランのリスク表の「`admin/` 単独」は `infrastructure/` を含む実行で兼ねた(globalSetup は絞っても Search の h1 を待つので、Search のサーバーが起動することも確認済み)。
- E2E の出力の `[WebServer] http proxy error: /api/admin/v1/meta` は、Admin の温め中に転送先 `127.0.0.1:1` に届かないことの想定どおりのログ(以前から)。

## 検証

- `code-implementer`: `--project search-chromium` 2 件成功(2 回)、`infrastructure/` 14 件成功(`test.fail` の 1 件は想定どおり)、lint・format:check・typecheck・Vitest 3432 件成功。終了後に残ったプロセスなし
- メインエージェント: 上の E2E(731 件成功)。終了後に `ps` で vite・playwright のプロセスが残っていないことを確認

## 採らなかった提案(test-reviewer の判断に委ねる)

- spec の replace の検査(`goBack`)の変異確認はしていない(Vue Router の初回の移動は常に replace なので、push にする変異を簡単には作れない)

## 次にやること

- フェーズ 6(ST-8 の確認・総合検証)の記録(0009)
