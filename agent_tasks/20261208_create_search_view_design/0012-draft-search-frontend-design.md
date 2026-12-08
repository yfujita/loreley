# 0012 P3 フロントエンド設計書の起草

## 実施した作業

- system-designer に P3 を依頼し、`docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.1.md`(新規、716 行)を受け取った。報告の STATUS は NEEDS_USER_INPUT(ゲート 3 の確認待ち)。
- 書き込みはこの 1 ファイルだけであることを `git status` で確認した。
- 設計書が前提とする外部仕様(Vite・vite-plugin-vuetify・Hey API・TanStack Query・Playwright)の確認を web-researcher に依頼した(R3。出力先 `research/search-frontend-external-specs.md`)。ゲート 3 の前に結果で案を確かめるため。Vuetify 4.3.4 の a11y 挙動(UI 11.3)は実装時に実物で確かめる方針(設計書 8 章)のため調査に含めない。

## 文書の構成

- 第 I 部 アーキテクチャ(1〜10 章): Admin と共有するもの・違うもの、ビルド・配信、起動とルーター、データ取得層、エラーの写像、状態管理、a11y と Vuetify、テスト方針
- 第 II 部 モジュール構成(11〜15 章): ディレクトリ、`shared/` の見直し、依存ルール SR-1〜10 と ESLint のゾーン、画面 → route → ページ → composable → SEP の対応表、テストの配置
- 第 III 部(16〜20 章): 前提タスク ST-1〜8、他文書への反映点 RF-1〜16、申し送りの案(申送-F-1〜7)、提案、確認状況(SFE-K-1〜9、SFE-P-1〜26、SFE-U-1〜10、I-170〜175)

## ゲート 3 の判断事項(すべて案)

1. `shared/` の範囲(SFE-P-9): 推奨 (B) HTTP の汎用処理(`fetchWithTimeout`・`validateResponseBody`・`toApiError` の汎用部・`findShapeProblem`)を `admin/api` から `shared/api` へ移す。Admin の公開口・振る舞いは変えない。代替 (A) Search 側に複製。`statusMaps.ts` への `document`、`icons.ts` への `mdiChevronUp` の追加はどちらでも行う
2. HO-91 の (2)(3)(SFE-P-7): `openapi-ts.config.ts` を配列に、`gen-api.sh`・`gen-api-check.sh` に 1 行ずつ、`openapi/search-v1.json` と生成コードをコミット。ci.yml・ci_changes.py は変えない
3. Nginx と前提タスク(SFE-P-4・5・26): Admin と同じ型の location(`= /search` 301、`/search/` は SPA フォールバック・no-cache、`/search/assets/` は immutable、`= /` は 302 で `/search/`)。HEALTHCHECK は `/admin/` のまま。前提タスクは「土台」(ST-3〜8。apps/web 内、配信しない。Search 実装タスクの最初のフェーズ)と「配信」(ST-1・2。Nginx・Dockerfile・`/` の切り替え。Issue #99 が先)の 2 つ
4. テスト方針(SFE-P-21・22): Vitest は既存の 1 設定で両方。E2E は `tests/e2e/search/`、Playwright プロジェクト `search-chromium`(15174、`dev:search`)。実バックエンドのスモークは作らない
5. 反映点 RF-1〜16(A 2.2・9.2・10.4、E 1.3・3.3・3.5・5.2・5.3・10.2・11.x、F 1.2・2.x・3.x・6 章・7.1、e2e-testing.md・README、SF 4.3・8.3、UI 5.8・5.9・6.4・6.5・14 章、DS は変更なし、SD' 8 章は P4 で判断)
6. 案の一括承認(SFE-P-1〜26)。影響が大きいもの: SFE-P-10(タイムアウト 45 秒)、SFE-P-11(通信断と Nginx の 502〜504 だけ 1 秒後に 1 回自動再試行。JSON の 503 は再試行しない。Admin と違う)、SFE-P-13(前の結果を残すのは同じ条件内のページ移動だけ)、SFE-P-16(キーワードの空白の集合を API(Python の `isspace`)と揃える)、SFE-P-17(クライアントのタイムアウトは 504 と同じ表示。I-175)

## 既存設計との不整合

- I-170〜174: 既存設計書の未決・暫定の記述の更新や注記の不一致(A・E・F の置き場の未決、F の R13・R15・R3、E2E 規約、`openapi_export.py` の docstring、SD' 8 章)。P4 で扱う
- I-175: SF 4.3・UI 5.9・6.5 にクライアントのタイムアウトの行がない(SFE-P-17 で 504 と同じ表示を推奨)

## 申し送りの案(HO 番号は P4)

- 申送-F-1 土台の前提タスク、F-2 配信の前提タスクと `/` の切り替え(Issue #99 が先)、F-3 `openapi_export.py` の docstring、F-4 SF-U-3 の描画の実測、F-5 429 の実測で Search の再試行を見直す、F-6 外部仕様の確認、F-7 Admin → Search の導線(既存の申送案-e)

## 提案(設計に含めない)

- Search の HTML に `<meta name="referrer" content="no-referrer">` を置くと Referer に `q` が入らない。採否は Issue #99 の設計で決める

## 次にやること

- R3 の調査結果で案を確かめ、必要なら system-designer に修正させる
- ゲート 3 でユーザーの承認を得る
