# P13 PR 作成と P14 タスクレビュー

- PR: https://github.com/yfujita/loreley/pull/184
- task-reviewer: Critical 0、Important 2、Suggestion 4、Nitpick 2。
  - I-1(refresh・削除方式の評価が未実施であることが PR で分からない): PR 本文に明記した。要件 6 のこの部分は未達。
  - I-2(再確認の結果が記録にない): 下に記録し、未実施だった再確認を実施した。
  - Suggestion・Nitpick: PR 本文の条件・例外・確認の範囲を追記、性能報告に検索の測り方を追記、crawler README の結合テストの件数を更新。

## 再確認の結果(これまでの記録の補足)

- P3(設計): 反映後の限定再レビューで C-1 と Important 8 件はすべて解消。残った Important 1 件(R-1: 再開の準備中と `settle_documents` の欠落でも止める)と Suggestion 1 件は 0dc717b で設計書に反映した(レビュアーの判断で再々レビューは不要)。
- P12: code-reviewer(可)、test-reviewer(可。指摘はすべて解消)、document-reviewer(I-1〜I-6 解消)、web-ui-reviewer(可)。
- 結合テストの ID は、既存の Web テストと重複していたため CIT-70・71 から CIT-90・91 に変えた。
