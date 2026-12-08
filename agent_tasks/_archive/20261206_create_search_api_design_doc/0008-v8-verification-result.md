# 0008 追加技術検証 V-8 の結果

- 日付: 2026-12-06
- 工程: フェーズ2b と並行した追加検証(0007 の指示)
- 担当: `tech-advisor`(使い捨て OpenSearch 3.9.0、127.0.0.1:19200、単一ノード・セキュリティ無効、ヒープ 512m)。マッピングは `infra/opensearch/schema/search-index.json` のまま、エイリアス `loreley-documents`
- 変更ファイル: 本記録、`STATUS.md`。リポジトリ内の変更なし(メイン確認: `git status` は未追跡の設計書ディレクトリとタスクディレクトリのみ。`docker ps -a` は既存の `opensearch-opensearch-1`(停止中)のみ。19200 の待ち受け・検証プロセスなし)
- スクリプト: `/private/tmp/claude-501/s/449258458272/scratchpad/search-api-verify/`(`v8_setup.py`・`v8a.py`〜`v8d.py`)
- 凡例: 【実測】 / 【確認】(コードを読んだ)/ 【未確認】

HL = `{"type":"unified","fields":{"content":{}},"fragment_size":150,"number_of_fragments":3,"no_match_size":150,"pre_tags":[""],"post_tags":[""]}`

## V-8a キーワードなしの検索 + highlight(SAPI-U-2 の解決)

- 【実測】クエリ `{"query":{"bool":{"filter":[{"terms":{"source_id":["s1"]}}]}},"highlight":HL,"_source":{"excludes":["content"]},"sort":[{"_score":"desc"},{"document_id":"asc"}]}`。`score` は 0.0
- 【実測】`highlight.content` は、日本語(155 文字。文区切りまでの先頭)・英語(150 文字)ともに本文の先頭が返る(タグなし)。`extract_failed`(`content` なし)は `highlight` キーごと欠落
- 【実測】`filter` のみ、`match_all` + `filter`(score 1.0)、`constant_score`、`match_all` + `post_filter` のどれも同じ結果。`no_match_size: 0` にすると全文書で `highlight` が欠落する。`highlight_query: {match_all:{}}` は不要
- 【実測】`type: plain` も短い本文では動いたが、大きな本文では 400(0004 B-4)
- 示唆: キーワードなしでも同じ highlight を付ければ `digest`(本文の先頭)が得られる。`hit.get("highlight", {}).get("content")` が None なら `digest=[]` とする処理がキーワードあり・なしで共通に使える。キーワードなしの同点は、2 キー(`document_id` 昇順)またはキーワードなしの並び(`source_updated_at` 降順 → `document_id`)のまま問題ない
- 【未確認】5 MiB 級の本文でのキーワードなし + highlight の所要時間と 429

## V-8b `q` が解析後に 0 語になる場合(SAPI-U-4 の解決)

- 【実測】`filter` + `must`(`multi_match` and・cross_fields)+ `should`(phrase)で、`---`・`!!!`・`。。。`・空白のみ・`- ! 。`・全角空白+`、`・空文字・`...`・`?`・`#$%`・`「」`・`—`・`・・・` は、いずれも 200・0 件・エラーなし(標準アナライザでトークン 0)。`ー`(長音記号のみ)はトークンが 1 つになる(当たりがなければ 0 件)
- 【実測】`zero_terms_query` の既定は `none`(0 件)。`all` を付けると記号のみで filter 内の全件が返る。付けない
- 【実測】`must` を省いて `filter` + phrase の `should` だけにすると、`should` が必須でなくなり、`---` でも全件返る。`q` ありの検索で `must` を外す実装は事故になる
- 示唆: 記号のみ(解析後 0 語)の `q` は、何もしなければ 0 件で安全。API 側で解析後 0 語を判定しない(アナライザの再実装になる)。推奨は (a) 0 件をそのまま返す。(b) 全件扱いは意図しない結果になる

## V-8c `_source` の null / 欠落(SAPI-U-12 の解決)

- 【確認】Indexer は null を書かない(`apps/indexer/src/loreley_indexer/documents/search_document.py:59-73`、`schemas.py:155-163`。モジュールの docstring に「値のない項目は書かない」)。`url`・`path` は None ならキーごと省略。`summary`・`summary_model` は引き継ぐか生成したときだけ。`extract_failed` では `content`・`text_hash`・`summary`・`summary_model` を省略
- 【確認】`title` は `DocumentBody.title: LooseText`(必須の文字列)で null は来ない。空文字は通る可能性があり、コード上は非空の制約を見つけていない。`source_updated_at` は `Timestamp` 必須で null は来ない
- 【実測】`dynamic: strict` でも既知フィールドへの null は 201 で入る。未知フィールドは null でも 400 `strict_dynamic_mapping_exception`。`source_updated_at: ""` は 400
- 【実測】search・mget の `_source` は書いたとおりに見える(null は null、省略はキー欠落、空文字は空文字)。`_source_includes` を使うと欠落キーは出ず null のキーは null で出る
- 【実測】`source_updated_at: null` の文書は降順で末尾(`sort` 値は Long.MIN。応答に出さない)。`content: null` の文書は highlight が欠落する(`extract_failed` と同じ)
- 示唆: 応答の組み立ては `_source.get("x")` で受け、欠落と null の両方を None として扱う(将来の Indexer 変更・手動操作に備える)。`title` は空文字がありうる。`url`・`path`・`summary` は応答で null に統一する(A の「null を省略しない」規則)

## V-8d NFC 正規化(SAPI-U-3 の解決材料)

- 【実測】標準アナライザは Unicode 正規化をしない。NFC で索引した文書に NFD のクエリ(`カ`+U+3099 等)は当たらず、逆も同じ。ひらがな濁点・ラテン文字のアクセント(`Café`・`résumé`・`naïve`)も同じ。クエリを NFC にすると当たる。`match_phrase`・ハイライトも、クエリの形が文書と一致するときだけ
- 【実測】NFKC(半角カナ `ｶﾞｲﾄﾞﾗｲﾝ`・全角英数 `ＣＡＦＥ`)は、クエリを NFKC にすると当たるが、生のままでは当たらない
- 【確認】本文は `extraction/normalization.py:22` で NFC。`external_id` も NFC(`document_id.py`)。NFKC は使っていない
- 【未確認】`title` が NFC で書かれるか(Indexer は `document.title` をそのまま書いており、`LooseText` で正規化しているかは未確認)
- 示唆: `q` を NFC に正規化してから検索することを推奨(macOS のファイル名由来の NFD 対策)。NFKC は本文の索引が NFC のため使わない(全角英数・半角カナの正規化は、本文側にも NFKC を適用する別の判断。アナライザの別タスクで扱う)。`source_ids`(`keyword`)の NFC は、`source_id` の文字種が ASCII のみなので対象外(【推測】)

## ユーザー判断が要る点(S の契約に関わる)

1. `q` を API 側で NFC に正規化して検索するか(推奨: する)
2. 記号のみなど解析後に 0 語になる `q` を、0 件のまま返すか(推奨: 0 件のまま。全件扱いにしない)

## 次にやること

- 上記 2 点をユーザーに確認 → S に反映(フェーズ2b の writer へ依頼)
- V-8 の結果で SAPI-U-2・U-3・U-4・U-12 を更新(解決した項目は事実として確定。`title` の NFC は未確認として残す)
