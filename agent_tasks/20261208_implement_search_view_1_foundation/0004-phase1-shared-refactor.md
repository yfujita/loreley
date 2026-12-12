# 0004 フェーズ 1: ST-5 `shared/` の見直し

- 日付: 2026-12-12
- 担当: `code-implementer`(実装)、メインエージェント(検証の再実行・記録)
- プラン: `0002-work-plan.md` のフェーズ 1

## 実施した作業

SFE v0.1 12.1 の表のとおりに HTTP の汎用処理を `admin/api` から `shared/api` へ移し、`statusMaps`・`icons` に追記し、`StateBlock` に `illustration` スロットを足した。

## 変更したファイル(`apps/web/src/`)

- 新規 `shared/api/`
  - `fetchWithTimeout.ts`: `createFetchWithTimeout(timeoutMsFor)`。本体は旧 `admin/api/client.ts` の処理のまま、タイムアウトの値だけを引数の関数から取る
  - `validateResponseBody.ts`: 旧 `client.ts` から移動
  - `normalizeFetchError.ts`: `hasErrorName`・`isAbortError`・`isTimeoutError`・`normalizeFetchError`(旧 `toApiError` からパス値の判定を除いたもの)
  - `responseShape.ts`: `FieldKind`・`ResponseShape`・`findShapeProblem`・`ResponseShapeError`(旧 `admin/api/responseShapes.ts` から移動)
  - `fetchWithTimeout.test.ts`(3 件)・`normalizeFetchError.test.ts`(24 件): 移したテスト
- 変更
  - `admin/api/client.ts`: `export const fetchWithTimeout = createFetchWithTimeout(timeoutFor)`(45 秒・90 秒)。`READ_TIMEOUT_MS`・`WRITE_TIMEOUT_MS`・`timeoutFor`・`validateSuccessResponse`・`configureApiClient` はそのまま
  - `admin/api/errors/toApiError.ts`: `InvalidPathParamError`・`URIError` を先に判定し、それ以外は `normalizeFetchError`
  - `admin/api/responseShapes.ts`: `RESPONSE_SHAPES` の表だけを残し、型は `@/shared/api/responseShape` から import
  - `admin/api/client.test.ts`・`errors/toApiError.test.ts`: 移したテストを削除し import を修正
  - `admin/api/responseShapes.test.ts`・`responseShapes.contract.test.ts`: import 先だけを変更
  - `shared/api/apiError.ts`: 冒頭のコメント 1 行
  - `shared/ui/statusMaps.ts`: `document`(`extract_failed`: `tone: 'warning'`・`mdiAlertOutline`・「本文を抽出できませんでした」。DS v0.3 4.1。変数名は DOM の `document` を隠さないよう `documentIndexStatus`)
  - `shared/theme/icons.ts`: `mdiChevronUp`・`mdiMagnify`
  - `shared/ui/StateBlock.vue`: 名前付きスロット `illustration`(既定は今の枠とアイコン。枠ごと差し替える。UI v0.2 で顔には枠・背景を付けないため)。スロットの説明は `<script>` 側に置いた(テンプレートのコメントは開発ビルドで DOM に出て、スロットなしの DOM が変わるため)
  - `shared/ui/StateBlock.test.ts`: スロットなしの DOM が今と同じ・スロットで差し替わる、の 2 件

`@/admin/api/index.ts`(公開口)・`eslint.config.js`・`tests/support/` は変えていない。

## 判断・設計上の理由

- `fetchWithTimeout` は「タイムアウトを返す関数を受け、`(input, init)` の fetch を返す」形。生成クライアントの `fetch` 設定にそのまま渡せ、Search は `createFetchWithTimeout(() => 45_000)` と書ける。Admin は従来名で export するので「`client.getConfig().fetch` が `fetchWithTimeout` と同じ」の検査がそのまま通る。
- `toApiError` は判定の順が変わる(旧: 中断・タイムアウト → パス値、新: パス値 → 共通)が、`InvalidPathParamError`・`URIError` と中断・タイムアウトの名前は重ならないので結果は同じ。
- `findShapeProblem` のテスト(`responseShapes.test.ts` の 66 件)は Admin に残した。Admin の `RESPONSE_SHAPES` とフィクスチャを使うため、`shared` へ移すとテストの依存規則(R2)に反し、書き換えると「内容が一致」を満たせない。
- ゾーンの変更は不要だった(`shared-api` は元から `fetch` を使ってよく、`admin-api` は `sharedApi` を import できる)。

## テスト件数(移動の前後)

全体 3193 → 3196 件(増えた 3 件は StateBlock の 2 件と、statusMaps の `it.each(kinds)` に `document` が加わった 1 件)。

| ファイル | 前 | 後 |
| --- | --- | --- |
| `admin/api/client.test.ts` | 53 | 50(3 件を移動) |
| `admin/api/errors/toApiError.test.ts` | 38 | 14(24 件を移動) |
| `shared/api/fetchWithTimeout.test.ts` | — | 3 |
| `shared/api/normalizeFetchError.test.ts` | — | 24 |
| `shared/ui/StateBlock.test.ts` | 6 | 8 |
| `shared/ui/statusMaps.test.ts` | 10 | 11 |

`code-implementer` の報告: 移したテストの本文を元のテストと diff で比べ、fetch の 3 件は完全一致、正規化の 24 件は呼ぶ関数名と Prettier の折り返しだけが違い期待値は同じ。StateBlock のスロットなしの DOM は、一時ファイルで新旧をマウントして 4 通りで HTML が完全一致。

## 検証(メインエージェントが再実行)

- `npm run typecheck`・`npm run lint`・`npm run format:check`: 成功
- `npx vitest run`: 192 ファイル・3196 件成功
- E2E `npx playwright test tests/e2e/admin/ tests/e2e/infrastructure/`: 729 件成功(18.3 分。基準値は 729 件・19.4 分)

## 後のフェーズへの申し送り

- 提案(`code-implementer`): `shared/api/responseShape.ts` の `shared` 側の専用テストがない(Admin のテスト 66 件が間接的に確かめている)。Search の表を使ったテストはフェーズ 4 で足す予定。`statusMaps` の `document` の値を固定するテストもない。→ test-reviewer(フェーズ 7)の判断に委ねる。
- フェーズ 8 で確認: F v0.9(`ui-admin-frontend-module-structure-v0.9.md`)は RF-9〜11 を反映済みだが、「v0.9」「未作成」「未実施」「Search View の実装タスクの最初のフェーズ」と書いた予定の記述が残っている。実装後にこれらを実施済みに直すか(Q3 の「同じ版の中で更新」の範囲に含めるか)を判断する。E v0.7 も同様の注記がないか確認する。
