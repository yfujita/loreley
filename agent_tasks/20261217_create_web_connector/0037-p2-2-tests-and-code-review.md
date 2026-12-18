# 0037 P2-2(テスト)と、PR-2 のコードレビューへの対応

日付: 2026-12-19
担当: code-implementer(P2-2)、code-reviewer(レビュー)、メインエージェント(検証の再実行・修正)

## P2-2(コミット `9ae3dd7`)

- テストの追加だけで、本体は変えていない。本体の不具合は見つからなかった
- Admin API: web の登録・更新が中身を変えずに中継されること、EP-11 で `source_updated_at` のない文書が null で返ること
- モック E2E: `sourceWeb.spec.ts`(新規 11 件)、更新日の「なし」、`secret_urls_excluded` の警告と JOB-P-2 の文言、横断テストに web の S2・S4 の状態
- 実バックエンドのスモーク: Web のソースの登録・復元・保存(クロールなし)
- ジョブの `warnings` の中継は、既存のテストで足りるため追加していない

### 検証(メインエージェントが再実行)

- `apps/api`: pytest 5171 件成功、ruff check・format 成功
- `apps/web`: typecheck・lint・format 成功、Vitest 成功
- E2E(sources・documents・jobs・cross-cutting・infrastructure): 582 件成功。ほかの admin の機能と search は変更がないので実行していない(全件は CI)
- 実バックエンドのスモーク: 9 件成功

## 気づいた食い違い(直していない)

- `documents-v0.3.md` 6.2 は「日時として読めない値は『読み取れません』」とするが、Admin API は読めない値も `unavailable` なしの null で返すので、画面は「なし」になる。Indexer は日時かキーの省略しか書かないので、実際にはまず起きない

## コードレビュー(V1(PR-2)の code-reviewer)

比較基準 `a8e556f`。Critical・Important はなし。

| 指摘 | 重要度 | 対応 |
|---|---|---|
| 起点の「範囲の外にある」のエラーが、範囲の指定を直しても消えない | Suggestion | 直した。起点の行の値に加えて、巡回する範囲・除外する URL を編集したときも消す |
| 登録画面で種別を切り替えても、前の種別の上部アラートが残る | Suggestion | 直した。取得設定に由来するアラート(`config-message`・`unexpected-response`)を閉じる。結果不明などは残す |
| 種別の選択部品が UI 仕様(ネイティブの `<select>`)と違う | Nitpick | 変えない。UI 仕様への反映は、完了報告でユーザーに伝える |
| 種別の説明文が編集画面の読み取り専用の欄の下にも出る | Nitpick | 変えない(害がない) |
| `listDisplay` を 1 つの一覧につき 3 回呼ぶ | Nitpick | 変えない(影響が小さい) |

上の 2 件の修正は、UI 仕様に書かれていない挙動。

- 変更: `useSourceForm.ts`、`serverErrors.ts` とテスト(3 件追加)
- 検証: `features/sources` の Vitest 503 件成功(修正前のコードでは、追加した 2 件が失敗する)。typecheck・lint・format 成功。`tests/e2e/admin/sources` 127 件成功

## 次にやること

- test-reviewer と web-ui-reviewer のレビュー
