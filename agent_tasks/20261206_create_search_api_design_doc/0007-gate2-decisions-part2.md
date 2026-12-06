# 0007 ゲート2の判断(第 2 回: 骨子の確認)

- 日付: 2026-12-06
- 工程: ゲート2(骨子の確認)。0006 の表の項目を 1 問ずつユーザーに確認した
- 変更ファイル: 本記録、`STATUS.md`。設計書への反映はフェーズ2b で行う

## ユーザー回答(確定)

| ID | 論点 | 回答 |
|---|---|---|
| SG2-12a | エラー code | **`document_not_found`(404)の 1 つだけ**。他は共通 code(`invalid_request`・`not_found`・`method_not_allowed`・`unavailable`・`internal_error`)。`document_id` が 64 桁の小文字 16 進でなければ 400 `invalid_request`(`reason=format`)。`source_not_found` は設けない |
| SG2-12b | `source_ids` の渡し方 | **繰り返し指定**(`?source_ids=a&source_ids=b`) |
| SG2-12c / SG2-6 | OpenAPI | パス `/api/search/v1/openapi.json`、有効化は **Admin と共有の `LORELEY_API_OPENAPI_ENABLED`**。SC・SD' で再確認する(0006 の申し送り) |
| SG2-11 | `extract_failed` の応答値 | SEP-02: `content=null`・`offset`=要求値・`length=0`・`total_length=null`・`next_offset=null`・`truncated`=索引の値(Indexer は `false` を書く)。SEP-01: `digest=[]`・`summary=null` |
| SG2-14 | `truncated` の意味 | **常に索引に保存された値を返す**。`offset` が範囲外でも変えない。0005 D11 の `truncated=false` は「切り詰められていない文書の例」と読む。`total_length` は索引に保存された本文の長さ(元の文書の長さではない) |
| SG2-15 | 不正値 | **案どおり**: `q` は前後の空白(全角含む)を除き、空ならキーワードなし。256 の判定は除いた後。`limit=0`・`max_length=0`・負数は 400 `invalid_request`(`reason=range`)、非整数・空文字は 400(`reason=type`)、int64 超は `range` |
| SG2-13 | 検索語の解釈(G1-2・G1-3 の最終確認) | **確定**: 構文なし・全語必須(AND)+ フレーズ加点、`multi_match` は `cross_fields`(`title^3`・`summary^2`・`content`)。`digest` は `string[]`(強調の印なしのプレーン文字列)。V-6 の実測で裏付け(0004 B-6)。標準アナライザのときの解釈で、アナライザ変更の別タスクで見直す前提を明記する |
| SG2-16 | 数値 | **3 つとも確定**: `offset+limit` ≤ 10,000、`q` ≤ 256 コードポイント(フィールドを増やすと再検証が必要と明記)、`max_length` 既定 10,000・上限 100,000 コードポイント |

## フェーズ2b への指示事項(メインの判断)

- 並び順(0006 未対応事項 1): 0001 Q8 のとおり、キーワードありは `score` 降順 → `document_id` 昇順の 2 キーとする(ユーザー決定。`source_updated_at` を間に入れる変更は、SC で必要性が出た場合にユーザーへ確認する)
- 追加の技術検証 V-8(読み取り専用・使い捨て OpenSearch): (1) キーワードなし(match_all + filter)の検索で、`highlight` と `no_match_size` が `content` の先頭を返すか(SAPI-U-2)、(2) `q` が記号のみなどで解析後に 0 語になる場合の挙動(SAPI-U-4)。結果は 2b で S に反映する
- `_source` の実態(`title`・`source_updated_at` が null になりうるか。SAPI-U-12)は、Indexer の設計・実装を読んで 2b で確認する
- 区分の昇格: 上記の承認結果に限り、S 内の「案」「承認済みの案」を「承認済みの案(ゲート2)」または「確定(ゲート2)」に更新する。それ以外は昇格しない。昇格はメインの依頼で writer が行う

## 次にやること

1. フェーズ2b: S の本文化(JSON 例、入力検証、`field`/`reason` の対応表、承認結果の反映)を `document-writer` に依頼。並行して V-8 を `tech-advisor` に依頼
2. V-8 の結果を S に反映 → R1(document-reviewer)
