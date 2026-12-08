# 0009 フェーズ2b: Search API 仕様書(S)の本文化と V-8 の反映

- 日付: 2026-12-06
- 工程: フェーズ2b(0002 の 6 章)
- 担当: `document-writer`(2 回の依頼: 本文化 → V-8 とユーザー回答の反映)
- 変更ファイル: `docs/v0.x/system-design/api/search/search-api-v0.1.md`(骨子 660 行 → 1079 行。未コミット)、本記録、`STATUS.md`
- 確認(メイン): `git status` は未追跡の設計書ディレクトリとタスクディレクトリのみ。旧版・他の文書・コードの変更なし

## 概要

骨子(0006)を本文にした。入力検証の `field`/`reason` の対応表(3.6・4.5)、JSON の具体例 15 ブロック(3.7・4.6・5.4)、整数の表記と `errors[]` の並び(2.4)、失敗時の振る舞い、OpenAPI の決定事項(7 章)、確認状況(8 章)を書いた。0007 の承認結果と、V-8(0008)の結果・ユーザー回答を反映した。

## 0007 の記録の訂正(メインの記録ミス)

0007 の SG2-13 行に「`digest` は `string[]`」を含めて「確定」と書いたが、ユーザーが確定を確認したのは検索語の解釈(AND + フレーズ加点 + `cross_fields`)だけである。`digest` の形は、ゲート1 G1-2 の「承認済みの案」までしか確認していない。writer が 0007 に従って `digest` を SAPI-K-19(確定)に上げたため、取り下げて SAPI-P-2(承認済みの案。ゲート1)に戻した。`digest` の形の最終確認は SG3(ゲート3)で取る。0007 は書き換えず、本記録で訂正する(0007 の SG2-13 の `digest` の記述は無効)。

## 区分の変更

| 対象 | 変更 | 根拠 |
|---|---|---|
| SAPI-P-2(`digest` は `string[]`)| 承認済みの案(ゲート1)のまま。K-19 は欠番 | 上記の訂正 |
| SAPI-P-4・12・13・16 | → SAPI-K-20〜23(確定。ゲート2)| 0007 SG2-13・SG2-16(ユーザーが確定を確認) |
| SAPI-P-20〜26 | 案 → 承認済みの案(ゲート2) | 0007 SG2-11・12a・12b・12c/6・14・15 |
| SAPI-U-2(キーワードなしの `digest`)| 解決(実装で確認した事実。V-8a)| 0008 |
| SAPI-U-3(`q` の NFC)| 解決。SAPI-P-34 を新設(承認済みの案。ゲート2) | ユーザー回答 + V-8d |
| SAPI-U-4(解析後 0 語)| 一部解決。SAPI-P-35 を新設(承認済みの案。ゲート2)。`max_clause_count` の部分は U-4 に残す | ユーザー回答 + V-8b |
| SAPI-U-12(b)(`_source` の欠落・null)| 解決(V-8c)。SAPI-P-37 を新設(案) | 0008 |

## 新規 ID

- SAPI-P-33(案): 入力検証の細目(整数の表記 `^-?[0-9]+$`、`errors[]` の並び、`source_ids` の `field`、要素数は重複を除かず数える、`offset + limit` の検査は両方が単独で有効なときのみ)
- SAPI-P-34(承認済みの案): `q` を API 側で NFC に正規化。NFKC は使わない。`source_ids` には適用しない(推測)
- SAPI-P-35(承認済みの案): 解析後 0 語の `q` は 200・0 件のまま返す
- SAPI-P-36(案): `q` の処理順は、前後の空白の除去 → NFC → 空ならキーワードなし → 256 の判定(NFC 後)
- SAPI-P-37(案。ユーザー未確認): `_source` の欠落と null を同じ「なし」として扱い、応答は `url`・`path`・`summary`・`source_updated_at` を null、`title` を `""` に揃える。`source_updated_at` は契約上 null 可(導出)
- SAPI-U-13: `title` が NFC で索引されるか(未確認)、SAPI-U-14: 5 MiB 級でのキーワードなし + highlight の所要時間と 429(未確認)
- SG2-17・SG2-18: NFC・0 語のユーザー回答の記録

## ユーザー未確認の案(SG3 の確認候補。S の 8.7 に一覧あり)

`digest` の形(SAPI-P-2。最終確認)、SEP-02 の 12 項目の過不足(SAPI-P-9。個別の回答なし)、SAPI-P-27〜33・P-36・P-37、SAPI-P-6 の SEP-01・02 への適用

## 事実として確定したこと(writer が根拠つきで確認)

- Indexer は `title`・`source_updated_at` を常に書く(`search_document.py:59,62`、入力の必須項目 `api/schemas.py:155,159`)。`title` は型のみ検査するため空文字がありうる。`url`・`path` は値があるときだけ、`summary` は生成済みか引き継ぎのときだけ書く。空白のみの要約は書かない(`summarization/processor.py:114-116`)。`extract_failed` は `truncated=false` を書き、`content`・`text_hash`・`summary` を書かない(同 78〜80 行)
- `apps/api` の環境(FastAPI 0.165.0 / pydantic 2.14.4)で pydantic の `int`(lax)は `+1`・` 1`・`1_0`・`1.0` を整数にした。そのため `limit`・`offset`・`max_length` の表記は自前の検証で実現する(FastAPI のクエリでの挙動そのものは未確認。推測)

## 内部検算(writer のスクリプト)

SAPI-K/P/U・SG2・R・SEP・章番号の参照はすべて定義済み(欠番にした旧 ID は「旧 ID」欄と欠番の注にのみ出る)。JSON 15 ブロックの構文が正しく、検索結果 10 キー・取得 12 キー・`document_id` 64 桁・`length` が `content` のコードポイント数と一致・`next_offset` が `total_length` と矛盾しない・`score` が降順であることを確認。2.7 の数値表と本文が一致。

## 未対応事項

- SAPI-U-1(429 の再試行と A 5.6 の差)、U-4(`max_clause_count` の部分)、U-5〜U-14 は未決のまま。SC で書くこと: `zero_terms_query` を付けない、`q` ありのとき `must` を外さない、NFC の実装位置
- SAPI-K-19 を欠番として残したため K の番号が連続しない(R1 で指摘された場合に扱いを決める)
- SEP-03 の導出の置き場・`mget` の `source_excludes`・同時実行区分とプール・OpenAPI の書き出し・OpenAPI の共有変数の再確認は SC・SD' で案を作り、ゲート3で確認する

## 次にやること

- R1: `document-reviewer` で S をレビューする(0002 の 9 章)
- 指摘対応後、フェーズ3(SC)
