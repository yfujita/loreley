# 0016 D3 の最終修正(確定 3 件・CW-U-30 の反映)と D4 の対象文書

日付: 2026-12-18
担当: system-designer(報告をメインエージェントが保存)、web-researcher(`research/cw-u-30-checks.md`)

## 作業の概要

`docs/v0.x/system-design/crawler/connector/connector-web-v0.4.md` を、0015 の確定 3 件と CW-U-30 の外部確認の結果に合わせて修正した(版は v0.4 のまま。1,248 → 1,282 行)。変更ファイルは設計書のみ。編集は Edit のみ(前回の Bash 書き換えの再発なし)。

- 確定 3 件を **CW-K-25〜27**(元の CW-P-51・53・50 の一部)として 17.1 に移した。17.1 は CW-K-14〜27。起点以外の「その他の 4xx は文書にしない」は現行のまま受け入れ、既知のリスクとして 8.1・8.2・README の記載事項に書いた。`key`・`auth` を外したことで残るリスク(`?key=`・`?auth=` の秘密が索引・ジョブ記録に残りうる)を 10.1 と README の記載事項に書いた。`sid`・`session` の誤併合のリスクは 10.1・14章・README に書いた
- CW-U-30 は「確認済み(要約経由。転記前に原文で再確認)」。残る未確認事項を 18.4 に列挙した
- 19.3 を追加(0015 以降の対応表)。冒頭・凡例・18.3 は「CW-P-7〜58」「CW-K-6〜27」に更新

## 外部確認の結果の要点(`research/cw-u-30-checks.md`)

- `168.63.129.16`(Azure の virtual public IP): IANA の特別用途に載らない公開アドレス空間で、プライベート・グローバル判定では弾けない可能性が高い(解釈。Python 未実行)。`192.0.0.0/24`: IANA の IETF Protocol Assignments(Globally Reachable は False)。Oracle の旧 Compute Classic のメタデータ `192.0.0.192` を含む。現行 OCI は `169.254.169.254` と `fd00:c1::a9fe:a9fe`。IPv6 の GCP `fd20:ce::254` は `fd00::/16` に含まれない。AWS の `fd00:ec2::253`・`::123` は未確認
- WHATWG: special URL で `\` を `/` として扱うのは authority・host・path の部分だけ。query・fragment の `\` は変換しない。Python の `urllib.parse` は `\` を区切りとして扱わない(区切りは `/?#`)。検証側と接続側の解釈が食い違う危険がある

## 新しい案(すべてユーザー未確認)

- CW-P-57(高)固定の拒否に足す範囲(固定拒否を増やすこと自体は CW-K-17 で確定、範囲は案)。推奨: IPv4 は `168.63.129.16/32` と `192.0.0.0/24` を足す。IPv6 は (i) 個別の `/128`(`fd00:ec2::254`・`fd20:ce::254`・`fd00:c1::a9fe:a9fe`)。代案 (ii): `fd00::/16` を一括拒否し `fd20:ce::254/128` を個別に足す(AWS・OCI の将来のアドレスも防げるが、`fd00::/64` などを手で割り当てた社内網に届かなくなり、CW-K-23 により設定でも外せない)
- CW-P-58(高)URL の `\` の扱い。推奨: 「置き換える」。リンクを解決する前に、最初の `?`・`#` より前の `\` を `/` に置き換え、クエリ・フラグメントの中は変えない。正規化した URL を 1 回だけ分解し、範囲の照合・接続先の検査・接続のすべてに同じ結果を使う。範囲外にする案を採らない理由は、Windows で作った社内ページの `href="..\a.html"` が黙って列挙から外れるため。置き換えを解決の後にすると `urljoin` がブラウザと違う URL に解決する
- CW-P-50(中): セッション ID の残りの名前(`session_id`・`cfid`・`cftoken` を含む)。ユーザーが確定したのは「`sid`・`session` を含める」と「一覧は固定」まで。0015 の一覧(5 つ)に `session_id`・`cfid`・`cftoken` は入っていない。これらは案のまま残す(食い違いではなく、確定の範囲を超えないための扱い)
- ほか、案のままの CW-P-42(項目名・コード名)・52・54・55・56 と、17.2 の CW-P-7〜49

## 確認できなかった点

- 外部調査がまだ必要なもの: AWS の `fd00:ec2::253`・`::123`、WHATWG がクエリの中の `\` をパーセント符号化するか、IANA の表の列の値と `url.bs` の query state の原文再確認
- 実装時の単体テストで確かめるもの: `urlsplit` に `\` を含む URL を渡したときの挙動
- Crawler API の種別の注記の改訂は「導出」として載せた。D4 でユーザーの承認が要るかは判断していない(メイン判断: 種別の説明文を `web` が実装済みになる事実に合わせる軽微な改訂で、`connector_type` の仕様や契約は変えないので承認不要。変えるなら U3 で確認)

## D4 の対象文書(設計書 16章と一致。system-designer が Glob と grep で確認済み)

| 対象 | ファイル(最新版) | 改訂する節 |
|---|---|---|
| connector-interface | `crawler/connector/connector-interface-v0.3.md` | 3.1・3.2・3.3(`Completed`)・4章・5.4・7章・9章・10章・11章 |
| connector-filesystem | `crawler/connector/connector-file-system-v0.3.md` | 1.3・9.1・10章(`interrupt` 引数と件数 0)。5.4 は変えない |
| crawler-architecture | `crawler/crawler-architecture-v0.6.md` | 3.2(212 行)・3.3.1(270 行の警告コード)・4.5・4.6・4.7・6.1・6.2・6.3・11章・13.8 |
| crawler-module-structure | `crawler/crawler-module-structure-v0.7.md` | 2.2・3章・4.5・4.7・4.10・5.5・6章 |
| crawler-design-decisions | `crawler/crawler-design-decisions-v0.5.md` | 3章・5章・8章 |
| crawler-api | `crawler/crawler-api-v0.6.md` | 4.4.1(416 行)・4.4.3(509 行) |
| indexer-api | `indexer/indexer-api-v0.10.md` | 4.3 と文書の項目の表 |
| Indexer 設計 | `indexer/indexer-architecture-v0.11.md` | `source_updated_at` の扱いと文字コードの前提 |
| search-index | `opensearch/schema/search-index-v0.10.md` | `source_updated_at` を任意にする |
| admin-api | `api/admin/admin-api-v0.6.md` | 830 行(warnings の例)・907・909 行(EP-11)・`connector_type` |
| ui-admin | `ui-admin/ui-admin-functions-v0.4.md`(3.1・3.3 AF-8)、`ui-admin/frontend/ui-admin-frontend-architecture-v0.7.md`、`ui-admin/frontend/ui-admin-frontend-module-structure-v0.9.md`(503・968 行) | Web の設定、警告の表、`expectedFields` |
| PD | `product-design/product-design-v0.22.md` | 4.1・8.4 |
| UI 設計 | `ui-design/admin/sources-v0.3.md`(1.4・2.x)、`documents-v0.2.md`(更新日の表は v0.1 の 136・160 行)、`jobs-v0.2.md`(警告の表は v0.1 の 203 行) | Web の設定画面、更新日「なし」、警告 `secret_urls_excluded` |
| README・compose | ルート README・`deploy/compose/README.md`・Crawler の README、`deploy/compose/compose.yaml`、`tests/integration/crawler/compose.test.yaml`、CI(`ci_changes.py`) | 既知の制約(CW-K-23〜27・CW-P-57)、サブネット、テスト用サーバ(README・compose・CI は実装フェーズの I5 で行い、D4 の対象外) |

`system-design/system-design-v0.10.md` は Connector の種別に触れていないので対象外。

## 変更したファイル

- 本作業記録、`STATUS.md`

## 未対応事項・次にやること

- D4a〜D4d(関連文書の改訂)を並列で実施する(分担は STATUS.md を参照)
- 案 CW-P-7〜58 のうち、設計に影響する高優先度分(CW-P-57・58 など)は、U3 で UI デザイン判断とまとめて確認する
- D5(全体レビュー)で、設計書 v0.4 と改訂した関連文書の整合を確認する
