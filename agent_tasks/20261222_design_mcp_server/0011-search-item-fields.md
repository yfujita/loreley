# 検索結果の項目の絞り込みの反映

- `search_documents` の items を 5 項目にした(MCP 側で絞る。Search API の契約は不変)。MCP 設計書 3 本、search-api v0.4、SD v0.11(system-designer)、PD v0.25(メイン)。残っていた「案」は承認により確定にした。
- document-reviewer の確認: Critical / Important なし。指摘 2 件(PD の改訂履歴の節と参照先)は反映した。
- 影響(ユーザーへ報告する): 更新日時はどの Tool でも得られない。URL・パスは `get_document` で得る。
- system-designer が Description に「URL だけが要るときは `max_length=1`」の案内を足した(指示外の追加。下限は 1 で有効。不要なら削れる)。

## 次にやること

P6(task-reviewer → コミット・push・PR)。
