# フェーズ 8(前半): code-reviewer と対応(2026-12-13)

## レビュー結果(対象 `0174c2e..e950f6f`)

**Critical・Important なし。** 層と依存ルール、`form` を作り直さないこと、`v-html` 不使用、リンクの属性、Admin と共有テーマの不変、非同期の競合は問題なし。

| 区分 | 指摘 | 対応 |
| --- | --- | --- |
| Suggestion | 再試行が再試行できない失敗で終わると、フォーカスが body に落ちる | 対応した |
| Nitpick | 結果の領域の判定と `response` の取り出しが重複 | 対応した |
| Nitpick | `SearchForm` のテンプレート参照の型 | 対応した |
| Nitpick | ページ移動中のページングの文と番号の食い違い | **対応しない**(取得中だけで、UI 仕様に定めがない) |
| Nitpick | SFE-P-36 の「`useDisplay` は `fullscreen` だけ」と実装(`total-visible` でも使う)のずれ | フェーズ 9 で SFE を追記する |

## 対応の内容

- 同じ条件で「再試行できる失敗 → 再試行できない失敗」になり、フォーカスが body にあるときだけ件数行の見出しへ移す(400 `q` で見出しがなければキーワードの入力欄)。SEP-03 の行は `focusRemainingOperation` を使う(「選択を外す」は誤操作のおそれがあるので移動先にしない)
- `lib/resultState.ts` に `hasResultArea`・`shownResponse`
- UI 仕様 5.9・8 章に再試行できない失敗の場合の記述がないので、フェーズ 9 の追記に含める

## WebKit の素の Tab(0015)

ユーザーの決定(2026-12-13): **このままにする**。制限として記録する。

## 検証

メインエージェントが再実行: `typecheck`・`lint`・`format:check` 成功、`npm test` 234 ファイル・4074 件成功(+17)、E2E `search/` 60 件成功(+2)。Critical・Important がないので、code-reviewer の再レビューは行わない。

## 次にやること

web-ui-reviewer(ローカルのバックエンドは compose プロジェクト `loreley-uireview`)
