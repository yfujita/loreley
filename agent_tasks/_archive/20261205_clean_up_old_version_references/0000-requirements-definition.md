# 20261205_clean_up_old_version_references

## 背景・目的

Issue #48「設計書の旧版参照・未改版の文書を整理する(crawler-design-decisions・README・docstring・test-results)」を対応する。

#11 は新版ファイル方式で設計書を更新したため、一部の文書・コードコメントが旧版を指したままになっている(document-reviewer が別タスクとした項目。#11 / PR #44)。

## 要件

### 現状(As-Is)

- `docs/v0.x/system-design/crawler/crawler-design-decisions-v0.4.md` の新版がない。参照先が crawler-architecture v0.4・crawler-api v0.4・module-structure v0.5 のままである(決定を持たない要約文書)。
- 旧版を参照する次の箇所がある(節番号は新版でも成り立つので、版の追従のみ)。
  - `apps/web/README.md:105`
  - `apps/web/eslint.config.js:3`
  - `apps/api/README.md:104`
  - `tests/integration/api/*.py` の docstring
- `docs/v0.x/test-results/` の結合テスト実行結果文書が、現状(Crawler 結合 13→17 件、API 結合 26 件)に追従していない。

### あるべき姿(To-Be)

- 上記の参照が最新版を指している。
- test-results の更新方針(更新するか)が決まり、対応している。

### 具体的にやること

- crawler-design-decisions の新版を作り、参照先を最新版に直す
- README・eslint.config.js・docstring の旧版参照を最新版に直す(版の追従のみ)
- test-results を更新するかを判断し、更新する場合は実行結果を反映する(要判断)

## 対象範囲

- 上記の文書・ソースコメント・docstring
- `docs/v0.x/test-results/`(更新する場合)

## スコープ外

- 設計内容そのものの変更
- 古い記述の修正(Issue #54。別タスク `20261205_fix_stale_design_doc_descriptions`)
- コードの動作変更

## 制約・前提条件

- 設計書の改版は、版番号を上げた新版ファイルを作る既存の運用に従う。
- コード側は参照する版の文字列だけを変える。変更に対応する検証(リント・テストなど)を行う。
- #54 と合わせて対応してよい(要判断)。

## 完了条件

- [ ] 上記の旧版参照が最新版を指している
- [ ] test-results の扱いが決まり、対応している
- [ ] リント・テストなど変更に対応する検証が通っている
- [ ] document-reviewer(必要なら code-reviewer)のレビューを通っている

## 成果物

- crawler-design-decisions の新版
- 参照を直した README・eslint.config.js・docstring
- (更新する場合)test-results

## 補足・参考情報

- Issue #48
- 関連: #11 / PR #44(`agent_tasks/_archive/20261202_add_datasource_description/0011-task-review-and-closing.md` の「未対応事項」)
- 関連 Issue: #54
