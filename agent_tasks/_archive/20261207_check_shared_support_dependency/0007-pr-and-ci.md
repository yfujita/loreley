# 0007 PR と CI(フェーズ 6)

## 実施した作業

- 実装と作業記録をコミットした(`4822e61`。設計書 v0.8 と 0001〜0003 は `491f02e`)。
- ブランチ `task/check-shared-support-dependency` を push し、PR #104 を作成した(https://github.com/yfujita/loreley/pull/104、`Closes #62`)。
- PR の CI を確認した。

## CI の結果(`4822e61`)

- `ci-result`: pass
- 内訳: `changes`・`web`・`openapi`・`it (api)`・`e2e (shard 1〜4)`・`e2e-report` が pass。`ci-scripts`・`python` は変更検知により skipping
- E2E の全件(4 シャード)は CI で成功した

## 完了チェックリスト

- [x] プランが作業記録(0002)として残り、ユーザーの承認を得ている(承認の記録は 0003)
- [x] すべての作業に作業記録がある(0001〜0007)
- [x] プランで指定されたレビューを実施した(設計書: document-reviewer(0003)、コード・テスト: code-reviewer・test-reviewer(0005)、タスク: task-reviewer(0006))。省略したレビュー(web-ui-reviewer、README の document-reviewer)の理由はプラン 0002 の 6 章
- [x] 未対応事項を最新の作業記録に書いている(下記)
- [x] `STATUS.md` が最新の作業記録と一致している
- [x] PR の CI(`ci-result`)が成功している

## 0001 の完了条件

- [x] `shared/` に admin への依存を追加すると失敗する(依存の追加は lint が止め、検査が弱まったことは回帰テストが止める。解釈は 0006)
- [x] 現在の `shared/` が検査を通り、例外が明示されている
- [x] `dependencyRules.test.ts` に違反・許される・ゾーン所属の行が追加され、既存の行を消していない
- [x] 検査の内容と例外が `apps/web/README.md` に書かれている
- [x] module-structure v0.8 が作られ、document-reviewer のレビューを経ている
- [x] `npm run lint` と `npm run test` が成功する(PR の `ci-result` も成功)

## 未対応事項

- PR #104 のマージ(ユーザーが行う)
- 対応しないと判断したもの(理由は 0005):
  - 静的 import と動的・型の位置の `import()` で大文字小文字の扱いが違う(code-reviewer の Nitpick)
  - `describe('依存ルール(R1〜R17)の違反サンプル')` の名前(test-reviewer の N-2)
- E(architecture v0.6:176)・A(api-base-design v0.9:96)の F の版参照は v0.7 のまま(0003 の判断。版番号が最大のものが最新の規約で読む)
