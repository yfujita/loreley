# 0038 PR-2 のレビュー(V1)と指摘への対応

日付: 2026-12-19
担当: test-reviewer・web-ui-reviewer(レビュー)、code-implementer(修正。コミット `98d0a23`)、メインエージェント(検証の再実行)

## レビューの結果

- code-reviewer: 0037 のとおり(Critical・Important なし)
- web-ui-reviewer(実バックエンド。結合テストの構成に Admin View と テスト用の Web サイトを足した環境): Critical・Important なし。登録、固定文の表示、クロール、詳細、編集の保存し直し、FS の回帰が期待どおり
- test-reviewer: Critical なし、Important 3 件、Suggestion 3 件、Nitpick 1 件

## 指摘への対応

| 指摘 | 重要度 | 対応 |
|---|---|---|
| 保存し直しのテストデータが、並び済み・正規形の URL だけ | Important | 直した。往復のテストを 6 件と「起点だけ」1 件にし、共有のフィクスチャも変えた |
| 詳細画面のラベルと値の対応が未検証 | Important | 直した |
| 登録画面に変更の注意が出ないことが未検証 | Important | 直した |
| 起点 0 行の出し分け、削除中の無効化、固定文を実際に通すテスト | Suggestion | 足した |
| 画面の検査がサーバーより厳しい入力がある(`\` を含む URL) | Nitpick | 直さない。値は変わらない。API で直接登録した場合に限り、編集画面でそのまま保存できない可能性がある(未確認) |
| 入力エラーが出る状態で「URL を追加」を押すと、1 回目のクリックが効かない | Suggestion(画面) | 直した(追加ボタンの `mousedown` の既定動作を止めた。FS の一覧も同じ部品) |
| URL の入力欄に `inputmode`・`autocapitalize` がない | Suggestion(画面) | 直した(URL の一覧だけ) |
| 閉じた「詳細な取得設定」にエラーが残ったまま送信しても開かない | Nitpick(画面) | 直した(UI 仕様 2.3.3) |
| 375px で折りたたみの行が 30px | Nitpick(画面) | 直さない(FS と同じ見た目) |
| 起点・範囲の変更の注意が、編集中の位置から見えない | Suggestion(画面) | 直さない。ユーザーの回答(2026-12-19): 「判断点は仕様通りで大丈夫」 |

test-reviewer の再レビュー(`24611c9..98d0a23`)は、Critical・Important・Suggestion なし。

## 検証(メインエージェントが `98d0a23` で再実行)

- `apps/web`: typecheck・lint・format 成功、Vitest 4275 件成功
- E2E(sources・cross-cutting・infrastructure): 363 件成功。1 回目は Mac のスリープ(2:01〜6:31)で `sourceWeb.spec.ts` の 5 件がタイムアウトし、`caffeinate` を付けて再実行した。admin の全体は実装担当が 758 件成功を確認。全件は CI
- 実バックエンドのスモーク: 10 件成功
- `apps/api` は `9ae3dd7` 以降変わっていない(5171 件成功。0037)

## その他

- サブエージェントが起動した待機シェル 3 本(自分のコマンド行に一致して終わらないループ)が残っていたので、PID を指定して止めた
- 行の削除ボタンにも、追加ボタンと同じクリックの空振りが起きる可能性がある(未確認。直していない)
- 追補 `connector-web-v0.5.md` に、PR #123 のマージで承認済みであることを追記した

## 次にやること

- V2(PR-2 の作成と CI)→ T1(task-reviewer)
