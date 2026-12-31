# PR と CI

PR: https://github.com/yfujita/loreley/pull/180 (`Closes #178`)。マージはユーザー。

CI(作業記録以外の変更がそろった時点): `ci-result` を含む全必須ジョブが成功。e2e 4 シャード、結合テスト(api・crawler・indexer・mcp・chat)、実バックエンドのテストも実行され成功。`ci-scripts` は対象外で skip。

`sourceDetail.spec.ts:210` は CI の e2e でも失敗しなかった。
