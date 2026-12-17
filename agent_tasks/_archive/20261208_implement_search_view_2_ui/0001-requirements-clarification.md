# 要件確認(2026-12-13)

## 実施した作業

`requirements-clarifier` で、要件定義・設計書(SF・UI・モック・SFE の v0.1+v0.2)・現行コード・Search API の実装を突き合わせた。

## 結果

- 着手条件は満たしている(タスク 1 は PR #114 でマージ済み)。
- 設計書に「案」やユーザー判断待ちは残っていない。要件定義・設計書・現行コード・Search API の間に、実装を止める食い違いはない。
  - 生成型(`apps/web/src/search/api/generated/types.gen.ts`)に、描画に使う項目がそろっている。
  - API の制約(`search/base/constants.py`: `MAX_RESULT_WINDOW=10_000`・`MAX_SOURCE_IDS=50`・`MAX_KEYWORD_LENGTH=256`・`DEFAULT_MAX_LENGTH=10_000`)は、フロントの前提と合う。
- 食い違ったときの正(UI v0.2 14 章の 10): 機能・構造・実装方法は SFE、値と見た目は UI。

## 確定した回答(ユーザー。2026-12-13)

| # | 質問 | 回答 |
| --- | --- | --- |
| Q1 | `src/shared` のテストに R1 を掛ける作業(Admin のテスト補助 `fetchStub`・`mountInLayout` を `tests/support/shared/` へ移す。9 ファイル)を本タスクで行うか | **別タスクに切り出す**(本タスクでは行わない) |
| Q2 | Safari・Firefox での表示の確認手段 | **ローカルの Playwright の WebKit・Firefox** で主な画面を一時的に確認し(スクリーンショット・フォーカスの表示)、作業記録に残す。常設の E2E のプロジェクトは足さない。WebKit は Safari そのものではないことを明記する |

## 判断不要だがプランで扱う事項

- HO-99(SFE-U-7)の実測: SEP-02 のモックから 1 万コードポイントずつ返し、50 回・175 回追記して計る。基準(50 回で 1 回の追記が 200 ms 超、またはスクロールの引っかかり)を超えたときだけ、上限の案をユーザーに確認する(SFE 5.8)。
- 確認結果の記録先: 作業記録と、A v0.9 の HO-99・HO-101 の状態欄(`docs/` の 1 表の更新。タスク 1 の前例に従う)。
- SFE-U-10(`str.isspace()` の一致): API 側の Python で全コードポイントを判定して実測する。
- `fetchDocument`: 公開口 `@/search/api` に足す方を推奨(`fetchDocumentOptions(...).queryFn` でもよい)。どちらでも `signal` を必ず渡す。
- SR-8 の理由欄と本文の食い違いは本文に従う(URL の同期は composables・pages)。
- 対象範囲の外に出る変更(申し送りに書かれたもの): 契約テストの共通ヘルパーの `tests/support/shared/` への切り出し、`eslint.config.js` の `sourceZones`、`tests/support/search/` の新設と `e2e-testing.md` との整合、`src/search/assets/mascot/` への画像の複製。
- PR はタスク全体で 1 本。依存パッケージは追加しない(ローカルの Node v25.2.1 は `npm ci` が `engines` で失敗するため、既存の `node_modules` を使う)。
- 起動順序のテスト(`configureSearchApiClient` が最初)、`responseShapes.ts` の補強と契約テスト、`signal` は `request.signal`、SEP-02 の分岐は `isFetchNextPageError` を先に判定、`form` を作り直さない、`--q-title` は `:root`、E2E の外部遷移は `context.route` で横取り。

## 未対応事項・次にやること

- R1 の別タスクは未作成(要件定義はユーザが書く)。
- `planner` で作業プランを作り、ユーザーの承認を得る。
