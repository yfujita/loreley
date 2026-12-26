# PR と CI(フェーズ 7)

## 実施した作業

- 変更をコミットして push し、PR を作った: https://github.com/yfujita/loreley/pull/155(Issue #154)
- CI は、`ci-result` を含む実行対象のジョブがすべて成功した(E2E は 4 シャード。`ci-scripts`・`python` は対象外で skip)。

## 次にやること

- ユーザーが PR をマージする。
- 範囲外とした不具合 2 件の扱いを、ユーザーが決める(0010)。
