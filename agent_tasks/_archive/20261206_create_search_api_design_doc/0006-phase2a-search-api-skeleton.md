# 0006 フェーズ2a: Search API 仕様書(S)の骨子

- 日付: 2026-12-06
- 工程: フェーズ2a(0002 の 6 章)
- 担当: `document-writer`
- 変更ファイル: `docs/v0.x/system-design/api/search/search-api-v0.1.md`(新規。660 行。コミット前)、本記録、`STATUS.md`
- 確認(メイン): `git status` は未追跡の `docs/v0.x/system-design/api/search/` とタスクディレクトリのみ。旧版・他の文書・コードの変更なし

## 概要

S の 0〜8 章の骨子を作成した(表・箇条書き中心。JSON の具体例と入力検証の詳細は 2b)。0002 の 3.3 の目次案に、2.7「数値の区分(契約 / 設定の仮値)」を追加し、すべての数値に区分・根拠・承認状況を付けた。

- 区分: `-K-` は 0001 の回答と、確定として書かれた Schema・SD・PD の引用のみ(SAPI-K-1〜18)。A の共通規約は A の凡例に合わせて承認済みの案(SAPI-P-1)
- 承認済み: `limit` 上限 100、`source_ids` 50 件・形式検査、`digest` を切らない、429 の扱い、範囲外 `offset`(0003・0005)
- 案: `offset+limit` ≤ 10,000、`q` ≤ 256、`max_length` 10,000 / 100,000(0003「ゲート2で確定するまで案扱い」。確認は SG2-16)
- ID: `SAPI-K-1〜18`、`SAPI-P-1〜32`(新規の案は P-20〜P-32)、`SAPI-U-1〜12`、`I-140〜149`(I-149 は新規: A 5.6 の 429 再試行との差)、`SEP-01〜03`、`SG1-1〜11`、`SG2-1〜16`(12 は a・b・c)、リスク R-1〜R-7(6.4)

## writer が出した案(すべて区分は「案」。ユーザー確認待ち)

| ID | 論点 | 案(推奨) | 代案 |
|---|---|---|---|
| SG2-12a | Search 固有のエラー code | `document_not_found`(404)の 1 つだけ。他は共通 code(`invalid_request`・`not_found`・`method_not_allowed`・`unavailable`・`internal_error`)。`reason` は `type`・`format`・`range`・`unknown_field`。`document_id` が 64 桁の小文字 16 進でなければ 400 `format`。`source_not_found` は設けない(存在しない `source_ids` は 0 件とした G1-6(a) と矛盾するため) | 共通 `not_found` を使う(A 5.2 は不在を各 API の固有 code とするため採らず) |
| SG2-12b | `source_ids` の渡し方 | 繰り返し(`source_ids=a&source_ids=b`)。FastAPI 標準、OpenAPI で配列型、MCP の `string[]` に対応 | カンマ区切り(URL が 50 件で約 600 バイト短い。自前パースが要り OpenAPI では文字列) |
| SG2-12c / SG2-6 | OpenAPI のパスと有効化変数 | パス `/api/search/v1/openapi.json`。変数は Admin と共有の `LORELEY_API_OPENAPI_ENABLED`(A 4 の共通設定。公開判断が 1 つで済む。欠点は片方だけ公開できない) | 別変数(例 `LORELEY_API_SEARCH_OPENAPI_ENABLED`)。独立公開できるが変数が 2 つになり、既存名が Admin 専用に見える(I-155)。compose・README の更新も要る。SC・SD' で再確認 |
| SG2-11 | `extract_failed` の応答値 | SEP-02: `content=null`・`offset`=要求値・`length=0`・`total_length=null`・`next_offset=null`・`truncated=false`。SEP-01: `digest=[]`・`summary=null`。`truncated=false` は Indexer が書く値(`search_document.py:80`)。`total_length=null` は本文なしと空の本文(0)を区別するため | `offset`・`length`・`total_length` をすべて null(nullable が 3 項目になる) |
| SG2-14 | SEP-02 の項目と `truncated` | 項目は 0001 の 12 項目のまま(`source_updated_at` は見送り。追加は互換)。`total_length` は索引に保存された本文の長さ。`truncated` は索引の値をそのまま返す。0005 D11 の `truncated=false` は「切り詰められていない文書の例」と読む | 範囲外 `offset` では `truncated=false` 固定(索引の `truncated=true` の情報を失い、意味が応答ごとに変わる) |
| SG2-15 | 不正値 | `q` は前後の空白(全角含む)を除き、空ならキーワードなし。256 の判定は除いた後。`limit=0`・`max_length=0` は 400 `range`。負数は 400 `range`、非整数・空文字は 400 `type`、int64 超は `range` | `limit=0` を許して `total` だけ返す |
| SG2-13 | G1-2・G1-3 の最終確認 | `digest` は `string[]`、検索語は AND + フレーズ加点 + `cross_fields`(V-6 で裏付け) | — |
| SG2-16 | 数値の確定 | `offset+limit` ≤ 10,000、`q` ≤ 256、`max_length` 10,000 / 100,000 | — |

## 判断・設計上の注意(writer の報告)

- 429: A 5.6 は「429 は 2 回再試行」。Search は 0005 D3 で再試行しないため、不整合 I-149・SAPI-U-1 に記録した(A の記述を直すか、Search の例外として SC に書くかは申し送り)
- 本文は NFC に正規化されているため、クエリも NFC にするか(SAPI-U-3。推測。SC で決める)
- 6.4 R-1「100 件 × 3 断片 × 約 1,500 文字 ≒ 45 万文字(日本語で約 1.3 MB)」は導出であり実測ではない(区分は「導出」)
- D6(OpenAPI の有効化変数)は 0005 で SC・SD' に回したが、骨子に案を書いたため SG2-6 と SG2-12c の両方に載せ、SC・SD' で再確認する

## 未対応事項・要確認(writer の報告 + メインの確認)

1. 並び順: 0001 Q8 は「キーワードありはスコア降順、同点は `document_id`」。0004 の検証クエリは `_score → source_updated_at → document_id` の 3 キー。S は 0001 に従い 2 キー(`score` → `document_id`)にした。`source_updated_at` を間に入れるかは SC で確認する
2. キーワードなしのときの `digest`(SAPI-U-2): 本文の先頭を返す想定(0001 Q-A)だが、クエリなしで `no_match_size` が効くかは未検証。効かなければ `digest=[]` とするか決める(2b で `_source`・挙動を確認する。必要なら追加の検証を行う)
3. `truncated` の文言(SG2-14)
4. `source_updated_at`・`title` の欠落時の null の可否は推測(SAPI-U-12)。2b で `_source` の実態を確認する
5. `q` が解析後に 0 語になる場合(記号のみ等)の挙動は未確認(SAPI-U-4)
6. 申し送り候補は 0004 A-3(HO-73〜82・85)のまま S 8.8 に載せた。追加: A 5.6 の 429 再試行の記述、A v0.9 の 2.2・5.4、NFC 正規化

## 次にやること

- 骨子の確認(ゲート2の残り): 上表の SG2-12a/b/c(+6)・11・14・15・13・16 をユーザーに 1 問ずつ確認する
- 回答を記録 → フェーズ2b(S の本文化、承認結果の反映、案から承認済みの案への昇格はメインの依頼で行う)→ R1
