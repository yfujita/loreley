# 0012 PR #44 の Copilot レビューへの対応

作成日: 2026-12-03

## 指摘(1 件・Medium)

`apps/web/src/admin/features/sources/models/settingsView.ts`: EP-02 の応答の実行時検査(`responseShapes.ts`)に `description` がなく、キー欠落・型違いの 200 応答で `.trim()` が例外になり S2 が描画できない(S4 の `fromSettings.ts` も同様)。

## 判断: 妥当。対応した

- `description` は OpenAPI の `SourceDetailResponse` で必須の `string | null`
- S2・S4 は `=== null` と文字列を分けて読むため、`responseShapes.ts` の方針(「画面が null と undefined を区別して使うもの」を検査する)に該当する
- 保存値が文字列でない場合、API は `description: null` + `unavailable.description=malformed` を返す(キーは必ずある)ので、検査を足しても正常系は変わらない

## 変更

- `apps/web/src/admin/api/responseShapes.ts`: `GET /sources/{source_id}` に `description: 'string|null'` を追加
- `apps/web/src/admin/api/responseShapes.test.ts`: キー欠落・数値の 2 ケースを追加(`invalid_response` になる)

## 検証(メインエージェントが実行)

- `src/admin/api` 448 passed(`responseShapes.contract.test.ts` を含み、OpenAPI の required・null 許容と一致)
- typecheck・lint・format:check 通過、Web 単体 184 ファイル 2936 passed
- E2E(sources・sourceForm・apiClient・shell の 4 ファイル)187 passed。全件の再実行はしていない(変更は応答検査の 1 項目で、他の画面の応答には影響しない)

## 未対応事項

なし
