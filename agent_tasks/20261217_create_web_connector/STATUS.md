# タスク状態

## 基本情報

- 状態: in_progress
- 現在工程: 設計フェーズ D3(詳細設計書 v0.4 の再レビュー中)。U2 の回答は 8 件 + 追加 3 件を受領済み
- 最終更新: 2026-12-18
- 最新作業記録: 0022-d5-review-and-fixes.md(D5 完了。指摘を反映済み。次は D6: 設計 PR の作成)

## 現在の状況

- 調査フェーズ(R1〜R6・R6b)と D1 は完了。U1 で確定した内容は 0008 を参照(I-40 は (a) Connector 内の上限付きリトライ、429 はペーシング扱い、I-44 は Connector が UTF-8 に変換して送る案 B)
- D2: `docs/v0.x/system-design/crawler/connector/connector-web-v0.4.md` を起草(0009)
- D3: document-reviewer の初回レビュー(0010。Critical 1 / Important 10 / Suggestion 10 / Nitpick 3)→ U2 の回答 8 件(0011。すべて推奨案)+ 外部情報 5 論点(`research/d2-followup-checks.md`)→ system-designer が v0.4 を修正(0012。947 → 1,187 行。確定 CW-K-14〜21、新しい案 CW-P-38〜49、未決 CW-U-26〜29)
- 再レビュー完了(0013。Critical 0 / Important 5 / Suggestion 11 / Nitpick 4)。現在: system-designer が 0013 の指摘と U2 追加回答を反映中。反映後の再々レビューは行わず、D5 で確認する(理由は 0013)

### U2 追加回答(2026-12-18。0013 に記録済み)

- CW-P-42: 認証値を含む URL を範囲外にした件数は「`Completed` に件数を載せ、`crawl` が warnings に記録」(interface・crawl・Admin View の変更を承認)
- CW-U-29: 固定拒否の `100.64.0.0/10` は固定のまま(設定で外せるようにしない)
- CW-U-27: 宣言のない EUC-JP の cp932 通過率は実測しない(既知の制約として設計書に残す)

## 次のアクション

0. D3 は完了(設計書 v0.4 の Critical / Important は解消。0013〜0016)。D4a〜D4d を並列で開始する(D4a: crawler 系設計書、D4b: indexer・search-index・admin-api・ui-admin 系設計書(ともに system-designer)、D4c: PD(document-writer)、D4d: UI 設計(web-ui-designer))
1. 案 CW-P-7〜58 の確認(高優先度は CW-P-57・58。ほか CW-P-42 の名前、50 の残り、52・54〜56)は、UI デザイン判断とあわせて U3 で行う
2. 残りの案 CW-P-7〜49 + 新しい案(I-A の起点の判定、`include_prefixes: []`、`key`・`auth` の扱い、`Last-Modified` の妥当性など)の高優先度分は、D4 の後の U3 でまとめて確認する
3. D4a〜D4d(関連文書の改訂。interface・architecture・module・documents・crawler-api・Indexer・admin-api・PD・UI 設計。`source_updated_at` の null 化、`Completed` の件数、`ConnectorInterrupted`、`content_hash` の注記を含む)→ U3(UI のデザイン判断)→ D5(全体レビュー)→ D6(設計書 PR)→ U4(マージ=承認)→ G2(実装の再プラン)→ U5 → 実装(0002 の4章のとおり)

## 未解決事項

- 案 CW-P-7〜49 のユーザー未確認分(17.2。再レビュー後に確認)。未決 CW-U-21〜28(実装で確かめる項目。ハンドシェイク中の `shutdown`、`_new_conn` の上書き、compose の既定サブネットなど)
- PR を分けるか、Admin API の変更の有無、I2 の分割(G2 で決める)
- Linux での `shutdown` の挙動は未検証(実装フェーズの IT で確認する)
- 補足(範囲外): Indexer の lock の lxml が 6.1.3 で、6.2.0 のセキュリティ修正を含まない可能性がある。Indexer・api の lock の urllib3 も 2.8.0。Crawler だけ 2.8.1 に上げると版がずれる(上げる範囲は G2 で決める)。完了報告でユーザーに伝える
- I-49(登録されていない connector_type の PUT が 500 になる見込み): ユーザー判断で別 Issue。設計書 15.1 の既知の制約に残す。完了報告で別 Issue 候補として伝える
- 0003 の I3 のテスト条件(URL 表記違いの重複)は、ユーザー承認で「RFC 3986 の正規化で同一になる URL とリダイレクトでまとまる URL」に限定した(G2 のプランに反映する)
- デプロイの順序: Indexer を先に、戻すときは Crawler を先に(古い Indexer は `source_updated_at` なしのバッチを 400 で拒否するため。設計書 15章)

## ユーザー判断待ち

- なし(再レビュー後に、残りの案の確認 U2 の続きがある見込み)
