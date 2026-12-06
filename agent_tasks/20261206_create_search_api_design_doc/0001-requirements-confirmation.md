# 0001 要件確認の結果(確定した要件)

- 日付: 2026-12-06
- 工程: 要件確認(`requirements-clarifier` 2 回呼び出し + ユーザーへの質問 10 問)
- 変更ファイル: なし(本記録と `STATUS.md` のみ)

## 概要

`0000-requirements-definition.md` に対し、`requirements-clarifier` が既存設計・実装との食い違いと未確定の重要判断を洗い出した。ユーザー判断が必要な点(Q1〜Q8、Q-A、Q-B)をユーザーに確認し、回答を得た。無回答は承認として扱っていない。Q5〜Q8 は、ユーザーが質問の明確化を求めたため、1 問ずつ聞き直した。

## ユーザー回答(確定)

| ID | 論点 | 確定内容 |
|---|---|---|
| Q1 | 日本語アナライザ・マッピング | Search API はアナライザ非依存で設計する。対象フィールドと重みは差し替え可能にする。アナライザ選定・n-gram・独自イメージ・reindex は別タスクへ申し送る |
| Q2 | URL・メソッド | `/api/search/v1` に全て GET。`GET /documents`(検索)、`GET /documents/{document_id}`(取得)、`GET /sources`(データソース一覧) |
| Q3 | `extract_failed` | 検索に含め `index_status` で区別。取得は 200 + `content=null`。`document_count` は全状態(Admin と同定義) |
| Q4 | ページング | `limit` + `offset`。`offset+limit` に仕様上の上限を設ける |
| Q5 | 分割取得の整合性 | 保証しない(注意書きのみ)。`text_hash`・`expected_text_hash`・409 は設けない |
| Q6 | 空クエリ | `q` 未指定・空文字は絞り込みのみで一覧を返す(エラーにしない)。`source_ids` も未指定なら全文書の一覧 |
| Q7 | `list_sources` | 項目を絞り、`deleting` も返す。返す: `source_id`・`connector_type`・`description`(未設定は null)・`document_count`・`last_crawl`(`status`/`started_at`/`finished_at` のみ)・`last_completed_at`・`status`。返さない: `job_id`・`failure_reason`・cron・TTL・`connector_config`・認証情報 |
| Q8 | 並び順 | キーワードありはスコア降順、キーワードなしは `source_updated_at` 降順。同点は `document_id`。`sort` パラメータは設けない |
| Q-A | `digest` | 本文(`content`)のハイライト断片から作る。当たりがなければ本文の先頭、本文もなければ空配列(`no_match_size` を想定) |
| Q-B | 検索結果の項目 | 各結果: `document_id`・`source_id`・`title`・`digest`・`summary`(なければ null)・`url`・`path`・`index_status`・`source_updated_at`・`score`(キーワードなしは null)。応答全体: `total`・`limit`・`offset`。`mime_type`・`truncated`・`indexed_at` などは将来拡張 |

## ユーザーの追加方針(確定)

1. OpenSearch へのクエリは Python コード上で dict として組み立てる(サーバー側。任意 DSL は受け付けない)
2. MVP は必要最小限。絞り込みは `source_ids` のみ(複数指定は OR)。`mime_types`・`updated_after`・`updated_before` は将来拡張として申し送る
3. 検索レスポンスの必須項目は `title`・`digest`(= ハイライト/関連箇所)・`summary` 全文。`digest` は既存設計にない用語のため、設計書で用語定義する
4. 今後の機能追加ができるよう、拡張性を重視して構成を設計する(ただし将来のためだけの過度な抽象化はしない。0000 §4)

## 既存設計で確定済みの事項(再質問しない)

- 成果物は `docs/v0.x/system-design/api/search/` の 3 文書(v0.1)。全体の SD には書き戻さない
- 本文の正本は `_source.content`。`loreley-texts` と SD v0.10 の旧仕様(`pending_index`・突合ジョブ・`summary_embedding` 等)は引き継がず、申し送りに書く(Issue #88)
- 取得は ID で `_source` を取り、アプリ側で範囲を切り出す(`offset`・`max_length` はコードポイント単位。SD §5.4)。Indexer に API は追加しない
- OpenSearch へはエイリアス経由の読み取りのみ(`LORELEY_API_SEARCH_INDEX_NAME`、既定 `loreley-documents`)。書き込み・スクリプト・scroll・PIT は使わない(`ReadOnlyOpenSearch` の許可リスト方針)
- 1 文書 = 1 レコード、BM25 でタイトル・要約・本文を検索。ハイライトは unified ハイライタとオフセット(plain ハイライタは使わない)。本文を解析上限で切り詰めない
- `index_status` は `indexed` / `extract_failed`(途中状態なし)。削除された文書は索引から消え、取得は 404(存在しない文書と区別しない)
- api 共通基盤(api-base-design-v0.8)の規約に従う: エラー形式と共通 code、`snake_case`、null を省略しない、UTC ISO 8601 ミリ秒、未知パラメータは 400、アクセスログにクエリ・本文を出さない、`LORELEY_API_` 設定、OpenSearch のタイムアウト・再試行方針、OpenAPI は機能ごとに分離し実行時公開は既定で無効
- 機能パッケージどうしは依存しない(`search` は `admin` を import しない)。共通部品は `common`・`infrastructure`。Admin の HTTP エンドポイントは呼ばない
- 認証なし・信頼環境の前提を引き継ぐ。BAPI-U-3・HO-49・#12 との関係を整理するだけ
- MCP は Search API を使う側。接続方式・実装は MCP のタスクへ委ねる

## 前提として置く事項(clarifier 提案。プランで確認する)

- `source_ids` に存在しない ID を指定しても 400 にせず、0 件として返す
- 削除中のソースの文書も、削除が終わるまでは検索に含める
- 数値(`limit`・`offset+limit` の上限、`max_length` の既定と上限、`digest` の断片の長さ・数)は「仕様上の上限」と「設定の既定値(仮の値)」に分けて書く。根拠なく確定せず、プランで根拠とともに提示して承認を得る
- 取得の応答項目: `document_id`・`title`・`source_id`・`url`・`path`・`content`・`offset`・`length`・`total_length`・`next_offset`・`truncated`・`index_status`(過不足は設計レビューで確認)
- Origin 検査・CORS は入れない(Admin API と同じ受け入れ済みリスク)。MCP の Origin 検証は MCP の設計で扱う

## 申し送りに書く事項

- 絞り込みの縮小(PD v0.21 §4.4、SD v0.10 §5.1・§5.3、0000 §2 との差分)。`mime_types`・`updated_after`・`updated_before` は将来拡張
- アナライザ・マッピング・独自イメージ・reindex(別タスク。評価データセットとあわせて)
- SD の旧記述(#88)、HO-16(エイリアス名)、HO-49(認証)、#12、#72
- indexer-architecture C-11(分割取得中の本文変更)は「保証しない」で閉じたこと(Q5)
- PD §4.4 の「関連箇所」と本タスクの `digest` の用語対応

## 食い違い・メモ

- 要件定義の見出しが `20261206_create_search_api_design` で、ディレクトリ名(`..._doc`)と異なる。要件定義はユーザー記載のため書き換えない
- 追加方針 2(絞り込みは `source_ids` のみ)は 0000 §2 の「データソース・文書形式・更新日による絞り込み」を縮小する。ユーザー指示を優先する。0000 は書き換えないため、この記録を正とする
- `requirements-clarifier` は Q-A・Q-B の回答で `REQUIREMENTS_READY` にできる見込みと報告した。3 回目の呼び出しは行わず、プラン作成(`planner`)に進む。`planner` が不明点を返した場合はそこで確認する

## 次にやること

1. `planner` で作業プランを作る(`0002-work-plan.md` として保存)
2. ユーザーの承認を得てから実施に進む
