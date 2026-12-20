# 検索インデックス Schema 設計書 v0.12(差分版: 日本語の全文検索。kuromoji と 2-gram のサブフィールド)

- 版: v0.12(**差分版**。v0.11 に対する変更だけを書く。記載のない事項・節・ID は `search-index-v0.11.md` のまま。読む順は v0.11 → v0.12。`system-design/ui-search/ui-search-functions-v0.2.md` と同じ方式)
- 更新日: 2026-12-21(同一 v0.12 内の更新)
- 前版: `search-index-v0.11.md`(変更しない)
- 状態: **実装済み**(PR #132。2026-12-21 マージ)。タスク `20261220_add_japanese_full_text_search`(GitHub Issue #130)のフェーズ 3 で起草した。承認済み。G2 は 2026-12-20 にユーザーが承認した(`api/search/search-api-v0.3.md` 8.9 の G2-1〜G2-8 をすべて推奨のとおり。記録は本タスクの 0021)。本文の「案」「未承認」の表記は起草時のもので、G2-n に挙げた判断は承認済み。
- 同一 v0.12 内の更新(2026-12-21。本タスクの実装(PR #132)の確認結果の反映。新しい判断・ID はない): 状態を実装済みにした。7 章の compose の `build` + `image` の挙動を確認済みにし、9 章の U-9・U-10 を解決にした。出典は本タスクの作業記録 0022・0024・0029・0026。**変更した節**: 冒頭の状態・更新日・本箇条、7(表の後の箇条)、9(U-9・U-10 の行)。
- 改訂の要点:
  1. `title`・`summary`・`content` に、Multi-fields で 2 つのサブフィールド `.kuromoji`(ICU 正規化 + kuromoji)と `.bi`(ICU 正規化 + 文字 2-gram)を作る(確定。本タスク 0000)。`copy_to` は使わない(確定。0000)。2-gram は**空白・記号も含む全文字**で作る(`token_chars` を指定しない。確定。0000)。2-gram の区切りに合わせた処理は Search API に持たせず、スキーマで扱う(確定。0000)。
  2. アナライザの定義を決める(4.1)。kuromoji の tokenizer に `discard_compound_token: true` を付ける(案。PoC で、付けないと複合語を含むフレーズが 0 件になった)。
  3. 元のフィールド(`title` など)は `index: false` にし、`_source` の正本としてだけ持つ(案。G2-1)。
  4. プラグイン(`analysis-kuromoji`・`analysis-icu`)入りの独自イメージ `loreley-opensearch:3.9.0` を使う。`opensearch-init` は公式イメージのまま(承認済みの案。プラン 0007)。
  5. 本版のマッピングは既存の索引に適用できない。移行は対象外で、開発環境は `docker compose down -v` で作り直す(確定。0000。消えるものは 6.1)。
  6. v0.11 で未決・プレースホルダだった「アナライザ」「独自イメージ」「ハイライト対象」を、本版で案として埋める。日本語アナライザの評価による選定(Recall@10・MRR。旧 S-10)は本タスクの範囲外(確定。0000)。
- **変更した節**: 0(凡例・関連文書の追加)・2(`title`・`summary`・`content` の行)・4(全体を置き換え)・5.1・5.2(ハイライトの箇条)・6(6.1 を追加)・7(置き換え)・8(S-10 を範囲外と明記、JA-1〜JA-6 の追加)・9(U-9・U-10 の追加)・10(行の更新と追加)・末尾の「v0.11 からの変更点」。
- **変えていない節**: 1・2.1〜2.4・3。項目の集合、書き込み種別、状態値、`_source` に `content` を保持すること(architecture K18)、`dynamic: strict`、Indexer がマッピングを作らず読み書きするだけであることは変わらない。**Indexer・Crawler のコードは変えない**(書き込む項目は同じで、サブフィールドは OpenSearch が `_source` の値から作る)。

---

## 0. この文書について(v0.12 の差分)

### 区分の凡例(v0.11 の凡例に追加)

| 区分 | 意味 |
| --- | --- |
| 確定(本タスク 0000) | タスク `20261220_add_japanese_full_text_search` の要件定義 `0000-requirements-definition.md` にユーザーが書いた事項 |
| 承認済みの案(プラン) | ユーザーが承認したプラン(0006 に 0007 の差分を適用したもの。承認の記録は 0008)に書かれた事項。設計判断として個別に確認したものではない |
| 案(G2) | 本書の作成者の判断で、ユーザー未確認。G2 で確認する。確認事項の正本は S v0.3 の 8.9(`G2-n`) |
| 実装で確認した事実(PoC) | 本タスクの PoC(OpenSearch 3.9.0 + 2 プラグイン、ヒープ 512m、単独コンテナ)で確かめた事実。0010・0012・0014〜0016 は 2-gram に `token_chars: [letter, digit]` を付けた構成、0019 は本版の構成(全文字の 2-gram)での確認。前者だけの結果は、2-gram に関わる事実としては本版に当てはめない |

### 関連文書(v0.11 の一覧への追加・差し替え)

| 略称 | 文書 | 本書との関係 |
| --- | --- | --- |
| S | `api/search/search-api-v0.3.md`(差分版) | 検索語の解釈・契約の数値・G2 の確認事項の正本 |
| SC | `api/search/search-api-architecture-v0.3.md`(差分版) | クエリの組み立て・3 段の boost・ハイライト・`digest`・テストの確認ケースの正本 |
| 0000 | `agent_tasks/20261220_add_japanese_full_text_search/0000-requirements-definition.md` | 本版の要件(確定) |
| 0010 | 同タスクの `0010-phase2-poc.md` | PoC の実測(解析結果・節数・ハイライト・5 MiB 級の大きさと時間) |
| 0014 | 同タスクの `0014-bigram-phrase-only.md` | 3 段の形(`.bi` はフレーズだけ)の実機確認と節数(`token_chars` つきの構成) |
| 0019 | 同タスクの 0019 の作業記録 | 本版の構成(全文字の 2-gram)の実機確認: ノイズのケース・3 段の順・ハイライト・節数・索引の大きさ・旧スキーマへの検索 |
| R1 | 同タスクの `research/analyzer-and-image.md` | プラグインの導入、`discard_compound_token`、フィルタ構成、2-gram の構成の外部仕様 |
| R2 | 同タスクの `research/query-and-highlight.md` | `max_clause_count`、`matched_fields`、オフセット方式、`max_analyzed_offset` の外部仕様 |

---

## 2. フィールド(v0.12 の差分)

項目の表の 3 行を次に置き換える。他の行は v0.11 のまま。

| フィールド | 用途 |
| --- | --- |
| `title` | タイトルの正本(`_source`)。**検索はサブフィールド `title.kuromoji`・`title.bi` で行う**(4.2)。元のフィールド自体は索引化しない(`index: false`。案。G2-1) |
| `summary` | 要約の正本(`_source`)。検索は `summary.kuromoji`・`summary.bi` で行う。元のフィールドは `index: false`(案。G2-1) |
| `content` | 本文の正本(抽出・正規化後の本文。サイズ上限で切り詰めた後)。`_source` に原文のまま保持する(確定。architecture K18)。検索は `content.kuromoji`・`content.bi`、ハイライトは `content.kuromoji`(+ `content.bi` の当たり)で行う(5.2)。元のフィールドは `index: false`(案。G2-1)。`extract_failed` の文書は持たない |

- サブフィールドは Indexer が書く項目ではない。OpenSearch が親の値から解析して作る(Multi-fields)。`_source` に現れず、`dynamic: strict` の対象にもならない(導出)。Indexer の書き込み(2.4)・書き込み種別(3 章)は変わらない。

---

## 4. Mapping・Analyzer・Shard/Replica(v0.12 で全体を置き換え)

v0.11 の 4 章の区分(方針・仮置き・プレースホルダ・案(実装で採用中))は、次の点を除き v0.11 のまま引き継ぐ: **「プレースホルダ(検索品質は出ない)」と「未決」のうちアナライザ・独自イメージ・ハイライト対象の項目は、本章の内容に置き換える**。`_source` を除外しない(確定。architecture K18)、エイリアス経由・`dynamic: strict`・`keyword` 化・シャード 1/レプリカ 0(方針)、実装で前提としている事項(案。実装で採用中)、`url`・`path` の仮置きは v0.11 のとおり。

### 4.1 アナライザ(`settings.analysis`)

| 名前 | 種類 | 定義 | 区分・根拠 |
| --- | --- | --- | --- |
| `ja_icu_normalizer` | char_filter | `icu_normalizer`、`name: nfkc_cf`、`mode: compose` | ICU 正規化(確定。0000)。`nfkc_cf` は NFKC + 大小文字の畳み込み + 無視可能文字の除去で、全角・半角、英字の大小文字の表記揺れを吸収する(確定。0000 のあるべき姿)。`cjk_width` は使わない(NFKC が吸収する。R1 論点 3)。値の選択は案(R1 の推奨。PoC で `㍿` → `株式`・`会社` を確認) |
| `ja_kuromoji` | tokenizer | `kuromoji_tokenizer`、`mode: search`、**`discard_compound_token: true`**。`discard_punctuation` は既定(`true`) | `search` モードは確定(0000)。`discard_compound_token: true` は案(G2-1。理由: PoC で `false` のとき「は関西国際空港を利用」などのフレーズが 0 件、`true` で当たった(実装で確認した事実。0010)。OpenSearch の tokenizer の既定は `false`、Lucene の `JapaneseAnalyzer` は `true`(R1 論点 2)。代わりに複合語そのものの一致による加点はなくなり、AND は分割語の AND になる) |
| `ja_bigram` | tokenizer | `ngram`、`min_gram: 2`、`max_gram: 2`。**`token_chars` は指定しない**(既定の空 = 全文字をトークンの文字にする) | 文字 2-gram と、空白・記号も含めて gram を作ることは確定(0000)。正規化後の文字列の隣り合う 2 文字をすべて gram にする(空白・記号・改行を含む。`A サーバー` → `a␣`・`␣サ`・`サー`・`ーバ`・`バー`。`␣` は空白)。このため、`q` の中の 1 文字の語・記号も gram に含まれて消えず、`.bi` のフレーズは空白・記号まで含めた連続だけに当たる(S 3.2 の (B))。1 文字だけの入力(`猫`・`*`)は gram を作らない。Search API はこの性質を再現しない(SAPI-K-27) |
| `ja_kuromoji_analyzer` | analyzer | `custom`。char_filter `[ja_icu_normalizer]`、tokenizer `ja_kuromoji`、filter `[kuromoji_baseform, kuromoji_part_of_speech, ja_stop, kuromoji_stemmer, lowercase]` | フィルタの構成は「kuromoji の一般的な構成」(確定。0000)。並びは OpenSearch の `japanese_icu_analyzer` の例と Lucene の `JapaneseAnalyzer` に倣う(R1 論点 3)。品詞・ストップワードは Lucene の既定。`lowercase` は `nfkc_cf` の後なので実質冗長だが、一般的な構成に合わせて残す(案)。`kuromoji_iteration_mark` は入れない(要件にない) |
| `ja_bigram_analyzer` | analyzer | `custom`。char_filter `[ja_icu_normalizer]`、tokenizer `ja_bigram`。filter なし | 大小文字は `nfkc_cf` が畳むので `lowercase` は不要(案) |

- 検索時のアナライザ(`search_analyzer`)は指定しない(索引時と同じ。導出)。
- `index.max_ngram_diff` は既定(1)で足りる(`max_gram − min_gram = 0`。導出)。
- 解析の実測(kuromoji 側。実装で確認した事実。0010。0010 に記録のある入力だけ): `猫` → `猫`。`A サーバー` → `a`・`サーバ`。`C++`・`C#` → `c`。`の`・`!!!` → なし。`東京都` → `東京`・`都`。`㍿` → `株式`・`会社`。`走った` → `走る`。絵文字はトークンにならない(標準アナライザではトークンになっていた)。kuromoji 側の設定は本版でも同じなので当てはまる。
- 2-gram 側の期待(本版の構成。導出。0019 の検索の結果と矛盾しない): `猫`・`*`・`の` → なし(1 文字)。`A サーバー` → `a␣`・`␣サ`・`サー`・`ーバ`・`バー`。`C++` → `c+`・`++`。`!!!` → `!!`・`!!`。`東京都` → `東京`・`京都`。`㍿` → `株式`・`式会`・`会社`。0010 の 2-gram の実測(`C++` が 0 トークンなど)は `token_chars` つきの構成のもので、本版には当てはまらない。 `C#` → `c#`。
- **PoC で使った analysis 設定の全文は作業記録に記録がない**(上の解析結果は、この表の構成と矛盾しない)。フェーズ 4 で、この表の設定で作った索引に対して `_analyze` を送り、上のトークンになることを結合テストで固定する(8 章 JA-2)。

### 4.2 サブフィールド(Multi-fields)

| 親 | サブフィールド | アナライザ | `index_options` |
| --- | --- | --- | --- |
| `title`・`summary`・`content` | `<親>.kuromoji` | `ja_kuromoji_analyzer` | `offsets` |
| 同上 | `<親>.bi` | `ja_bigram_analyzer` | `offsets` |

- サブフィールドの名前 `.kuromoji`・`.bi` は確定(0000。ユーザーの提示した `field_name.bi`・`field_name.kuromoji`)。
- **`offsets` が必須なのは `content.kuromoji` と `content.bi`**(確定。0000 の「ハイライト対象のフィールド(サブフィールドを含む)に `offsets`」)。ハイライトの対象 `content.kuromoji` のオフセット方式(POSTINGS)が、`matched_fields` の `content.bi` にも強制されるため、`content.bi` に `offsets` がないとエラーになる(R2 論点 3。解釈)。オフセットがあれば本文を再解析せず、`index.highlight.max_analyzed_offset`(100 万文字)が適用されない(R2 論点 6。v0.11 5.2 の方針を維持)。
- `title`・`summary` のサブフィールドにも `offsets` を付ける(案。G2-1 に含める。PoC で使った形(6 つすべてに `offsets`)のまま。4.5 の大きさ・時間はこの形での実測)。理由: 現在はハイライトしないが、v0.11 の 4.1 も `title`・`summary` に `offsets` を付けており(仮置き)、タイトル・要約のハイライト(S の SAPI-U-17)を足すときにマッピングの変更と作り直しが要らない。費用は、短い項目なので小さい(推測。全体の大きさは 4.5 の実測に含まれる)。

### 4.3 元のフィールドの扱い(案。G2-1)

**推奨: `title`・`summary`・`content` は `type: text`・`index: false`**(`index_options` は付けない)。`_source` の正本として持ち、検索・ハイライトはサブフィールドだけで行う。

| 案 | 内容 | 長所 | 短所 |
| --- | --- | --- | --- |
| **(a) `index: false`(推奨)** | 元のフィールドは転置インデックスを作らない | 転置インデックスが 3 種類から 2 種類になり、索引の大きさと索引化の時間が減る。標準アナライザの当たり(`東京都` が `京都の観光` に当たる)を誤って使う経路が残らない | 元のフィールドに直接クエリを投げると失敗する(OpenSearch は索引化されていない項目の検索を拒否する。推測。Admin の EP-15 の中継で人が直接投げる場合だけ。アプリのコードは元のフィールドを検索・`exists` に使わない(実装で確認した事実: `apps/api`・`apps/indexer`・`apps/crawler` の `exists` は Store 層の項目だけ。2026-12-20 の grep)。**既存の結合テストの補助関数・テストの 5 か所が `content` を直接検索しているので、サブフィールドに直す**(SC 13.10)) |
| (b) 標準アナライザのまま残す | v0.11 と同じ索引に、サブフィールドを足す | 英語の検索を標準アナライザで残せる | 転置インデックスが 3 種類。Search API は使わないので費用だけが増える |
| (c) `keyword` などに変える | — | — | 長い本文は `keyword` にできない。採らない |

- 実装で確認した事実(PoC。0010): `index: false` の親でも Multi-fields は解析され、`matched_fields` が使える。`content`(`index: false`)をハイライトの対象にすると、オフセット方式が再解析になり、100 万字を超える本文で 400 になった。**ハイライトの対象は `content.kuromoji`**(5.2)。
- `_source` は親のパスに保持され、サブフィールドのハイライトも親の `_source` の値(正規化前の原文)から断片を作る(R2 論点 4。PoC で半角カナ・全角英数の原文が断片に出ることを確認)。

### 4.4 マッピングの提案(案。v0.11 の 4.1 を置き換え)

v0.11 の 4.1 と同じく**提案(案)**で、`infra/opensearch/schema/search-index.json` をこの形にする(G2 の承認後、フェーズ 4 で反映する)。v0.11 から変わるのは `settings.analysis` と `title`・`summary`・`content` の 3 行だけ。含めない項目の扱い(`acl`・`summary_embedding` など)は v0.11 の 4.1 のまま。

```json
{
  "settings": {
    "index": {
      "number_of_shards": 1,
      "number_of_replicas": 0
    },
    "analysis": {
      "char_filter": {
        "ja_icu_normalizer": { "type": "icu_normalizer", "name": "nfkc_cf", "mode": "compose" }
      },
      "tokenizer": {
        "ja_kuromoji": { "type": "kuromoji_tokenizer", "mode": "search", "discard_compound_token": true },
        "ja_bigram":   { "type": "ngram", "min_gram": 2, "max_gram": 2 }
      },
      "analyzer": {
        "ja_kuromoji_analyzer": {
          "type": "custom",
          "char_filter": ["ja_icu_normalizer"],
          "tokenizer": "ja_kuromoji",
          "filter": ["kuromoji_baseform", "kuromoji_part_of_speech", "ja_stop", "kuromoji_stemmer", "lowercase"]
        },
        "ja_bigram_analyzer": {
          "type": "custom",
          "char_filter": ["ja_icu_normalizer"],
          "tokenizer": "ja_bigram"
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "document_id":       { "type": "keyword" },
      "source_id":         { "type": "keyword" },
      "external_id":       { "type": "keyword" },
      "url":               { "type": "keyword", "index": false },
      "path":              { "type": "keyword", "index": false },
      "title": {
        "type": "text", "index": false,
        "fields": {
          "kuromoji": { "type": "text", "analyzer": "ja_kuromoji_analyzer", "index_options": "offsets" },
          "bi":       { "type": "text", "analyzer": "ja_bigram_analyzer",   "index_options": "offsets" }
        }
      },
      "summary": {
        "type": "text", "index": false,
        "fields": {
          "kuromoji": { "type": "text", "analyzer": "ja_kuromoji_analyzer", "index_options": "offsets" },
          "bi":       { "type": "text", "analyzer": "ja_bigram_analyzer",   "index_options": "offsets" }
        }
      },
      "content": {
        "type": "text", "index": false,
        "fields": {
          "kuromoji": { "type": "text", "analyzer": "ja_kuromoji_analyzer", "index_options": "offsets" },
          "bi":       { "type": "text", "analyzer": "ja_bigram_analyzer",   "index_options": "offsets" }
        }
      },
      "mime_type":         { "type": "keyword" },
      "size":              { "type": "long" },
      "source_updated_at": { "type": "date" },
      "indexed_at":        { "type": "date" },
      "content_hash":      { "type": "keyword" },
      "text_hash":         { "type": "keyword" },
      "summary_status":    { "type": "keyword" },
      "summary_model":     { "type": "keyword" },
      "index_status":      { "type": "keyword" },
      "truncated":         { "type": "boolean" },
      "last_seen_at":      { "type": "date" }
    }
  }
}
```

- アナライザ・トークナイザの名前(`ja_*`)は案(R1 の例に合わせた)。名前は Search API のコードからは参照しない(Search API が参照するのはフィールドのパスだけ。SC 4.3)。
- エイリアス名・実インデックス名は v0.11 のまま(実装は `loreley-documents` → `loreley-documents-000001`)。

### 4.5 大きさと時間(実装で確認した事実。5 MiB 級の本文 3 件: ひらがな混じり 2 件・区切りのない漢字 1 件。ヒープ 512m)

| 項目 | v0.11(標準アナライザ) | `token_chars` つきの構成(0010) | 本版の構成(0019) |
| --- | --- | --- | --- |
| 索引の大きさ(原文 15 MiB) | 22.8 MiB | 50.4 MiB | 51.4 MiB |
| 索引化(1 件) | 1.2〜1.7 秒 | 3.1〜3.6 秒(漢字だけの本文は 8.7 秒) | 未測定(0019 に記録なし) |
| キーワード検索(ハイライトつき) | 未測定 | 0.5〜0.9 秒(4 段の形) | 未測定 |

- 索引の大きさは約 2.25 倍(本版の構成)。索引化の時間は `token_chars` つきの構成で約 2〜3 倍(漢字だけの本文は約 5〜7 倍)で、本版では空白・記号の gram が増える分だけ増える見込み(推測。日本語の本文は空白・記号が少ないので、差は小さい見込み。索引の大きさの差 1 MiB と同じ傾向)。この費用の受け入れは案(G2-6)。
- ヒープの使用は最大 71%(0010)、親サーキットブレーカーの発動なし。ヒープの既定(512m)は変えない(案。G2-6。PoC の範囲で足りた)。
- 本版の構成の索引化時間は、長文の結合テスト(`test_85`)で記録する(U-10 の (b))。
- 索引化 8.7 秒は、Indexer の OpenSearch のタイムアウト(既定 30 秒。`apps/indexer/src/loreley_indexer/config.py:62`)の内側(実装で確認した事実は既定値まで。長文の結合テスト `test_85` での確認は U-10 の (b))。
- 本文を二重に持つこと(`_source` と索引)の費用は v0.11 の 4 章のとおりで、索引が 2 種類になる分、増える(上の表)。

---

## 5. 検索方式とインデックス運用(v0.12 の差分)

### 5.1 検索方式(Schema に関わる範囲。v0.11 の 5.1 の 1〜2 番目の箇条を置き換え)

- 基本は BM25。タイトル・要約・本文の重みは 3:2:1(確定。0000「フィールドの重み(3:2:1)は変えない」。値の置き場は SC 4.3)。
- 日本語と英語の両方を、kuromoji のサブフィールド(単語単位)と文字 2-gram のサブフィールド(部分一致の補完)で解析する(確定。0000)。2 つのアナライザの一致の組み合わせ方(3 段の boost。`.bi` はフレーズだけ)は S 3.2・SC 4.4。
- ユーザー辞書・同義語辞書・読み仮名検索は範囲外(確定。0000)。v0.11 の「辞書はファイルで管理し再インデックスで反映する」は、将来入れるときの方針として残す。

### 5.2 ハイライト(v0.11 の 5.2 の 2 番目の箇条に追記)

- ハイライトの対象は `content.kuromoji` で、`matched_fields: ["content.bi"]` により 2-gram の当たりも同じ断片に入れる(案。G2-5。設定の正本は SC 5.2)。どちらも `offsets` を持つので、本文を再解析しない(4.2)。v0.11 の「解析上限を理由に長い文書の本文を切り詰めない」は維持する。
- 実装で確認した事実(PoC。0010): 断片は正規化前の原文。`㍿` のように ICU 正規化で 1 文字が複数文字に展開される文字の直前に、空の強調(目印の組)が出ることがある(目印を除けば本文は崩れない)。展開される文字の途中のトークンのオフセットが不足する既知の不具合(apache/lucene#11976。R1 論点 3)との関係は U-9。

---

## 6. 再インデックス(v0.12 の差分)

### 6.1 本版のマッピングの適用(追加)

- **既存の索引からの移行は対象外**(確定。0000。リリース前のため)。`_reindex`・エイリアスの切り替え・移行手順は本版では用意しない。v0.11 の 6 章の手順(`_reindex` で新しい索引に移す)は、将来の方針として残す。
- **適用手順(開発環境)**: `docker compose down -v` の後に `docker compose up -d --build` し、データソースを登録し直して再クロールする(確定。0000「既存の開発環境は、データを作り直して使う」)。README に書く(承認済みの案(プラン)。0007)。
- **`down -v` で消えるもの**: OpenSearch のボリューム全体。検索インデックスに加えて、**データソース設定(`loreley-sources`)・ジョブ履歴(`loreley-jobs`)・削除結果(`loreley-deletions`)も消える**(導出。compose の `opensearch-data` ボリュームに Store 層と検索インデックスが同居する。v0.11 の 6 章「OpenSearch 全体を失った」と同じ状態)。開発環境向けの破壊的な手順として README に明記する(承認済みの案(プラン)。0007)。
- **作り直さずに起動した場合**(実装で確認した事実: `infra/opensearch/init-indices.sh` は、検索インデックスのエイリアスがあると作成を飛ばす。0007): 旧スキーマ(標準アナライザ・サブフィールドなし)のまま、Search API が存在しないサブフィールドを検索する。エラーにならず 200・0 件になる(実装で確認した事実。0019)。旧スキーマを検出して起動を止める検査は**入れない**(承認済みの案(プラン)。0007。移行を考慮しない指示による)。
- **ロールバック**: コードをリバートしても、作成済みの索引のスキーマは戻らない。戻すときも `down -v` で作り直す(承認済みの案(プラン)。0007)。

---

## 7. OpenSearch イメージ・バージョン(v0.12 で置き換え)

| 項目 | 内容 | 区分・根拠 |
| --- | --- | --- |
| イメージの定義 | `infra/opensearch/Dockerfile`。`ARG OPENSEARCH_VERSION=3.9.0` → `FROM opensearchproject/opensearch:${OPENSEARCH_VERSION}` → `RUN /usr/share/opensearch/bin/opensearch-plugin install --batch analysis-kuromoji analysis-icu` | 2 プラグインを入れた独自イメージは確定(0000)。置き場は承認済みの案(プラン 0006)。手順は R1 論点 1(公式の手順。名前指定の導入は実行中の版と同じ版を取り、SHA-512 と署名を検査する) |
| 版の一致 | 本体とプラグインの版は、同じ `OPENSEARCH_VERSION` から決まる(名前指定の導入は本体の版の zip を取る。非互換は導入時に失敗する) | 確定(0000「本体とプラグインのバージョンを一致させる」)。仕組みは R1 論点 1 |
| イメージ名 | `loreley-opensearch:${OPENSEARCH_VERSION:-3.9.0}`。公式イメージと同じ名前にしない | 承認済みの案(プラン 0007。レビュー指摘 S-2) |
| compose の `opensearch` | `build:`(context `../../infra/opensearch`、args `OPENSEARCH_VERSION`)+ `image: loreley-opensearch:${OPENSEARCH_VERSION:-3.9.0}`。環境変数は変えない(`indices.query.bool.max_clause_count` は既定の 1,024 のまま。S の SAPI-P-49) | `build:` は承認済みの案(プラン)。上限を変えないことは案(G2-7。`q` ≤ 100 で既知の 1 通りを除き超えない。0019。既知の制限の扱いは GitHub Issue #131) |
| compose の `opensearch-init` | 公式イメージ `opensearchproject/opensearch:${OPENSEARCH_VERSION:-3.9.0}` のまま(HTTP でスキーマを作るだけで、プラグインは要らない) | 承認済みの案(プラン 0007) |
| 結合テスト | `tests/integration/*/compose.test.yaml` は `deploy/compose/compose.yaml` に重ねて `up -d --build` するので、同じイメージが使われる(実装で確認した事実: 各 `compose.test.yaml` の冒頭の注)。CI の変更検知は `infra/opensearch/.*` と `deploy/compose/.*` の既存の規則で足りる(`.github/scripts/ci_changes.py:154,162-170`) | 確定(0000「Compose と結合テストで同じイメージ」)。CI を変えないのは承認済みの案(プラン 0006) |
| ビルド時の通信 | ビルドに `artifacts.opensearch.org` への通信が要る。オフライン導入は用意しない | 案(R1 論点 1。通信できる開発機と CI を前提にする) |
| 版を上げるとき | 本体とプラグインを同時に上げ(同じ変数)、索引の作り直し(または将来の `_reindex`)の要否を確認する | v0.11 の 7 章の方針を維持 |

- **compose の `build` + `image` の挙動は確認済み**(U-9 の (a)。2026-12-21 更新): 手元の compose v2.3.3 で、イメージがない状態の `up`(`--build` なし)でも pull で止まらずにビルドした(作業記録 0022)。CI の compose(結合テスト・admin の実バックエンド E2E)でも独自イメージがビルドされ、成功した(PR #132 の CI。0026)。下の代案 (1)(2) は不要だった。
  - 起草時の記述(当時のまま): `build` と `image` を両方書くと、Compose は先に pull を試みる(R1 論点 1。公式文書)。`loreley-opensearch` はレジストリにないので、pull の失敗の後にビルドへ進むか、エラーで止まるかを、リポジトリが対象とする compose v2.3.3 で確かめる。止まる場合の代案: (1) `pull_policy: build` を付ける(v2.3.3 での対応は未確認)、(2) `image:` を書かず、compose の既定の名前(プロジェクト名 + サービス名)にする(イメージ名の区別(S-2)は満たすが、`loreley-opensearch:3.9.0` という名前にはならない)。

---

## 8. テスト観点(v0.12 の差分)

v0.11 の表の ID は `indexer-architecture-v0.12.md` 16 章と共通なので、v0.11 の行は変えない。**S-10(評価セットによるアナライザの比較)は本タスクの範囲外**(確定。0000。評価・比較は別タスク)で、行は残す。本タスクの観点は、本書だけの ID `JA-1`〜`JA-6` で足す(`indexer-architecture` の S-11 以降とは別物)。Search API のクエリ・ハイライトの観点は SC 13 章。

| ID | 観点 | 期待結果 |
| --- | --- | --- |
| JA-1 | 日本語検索(本タスクの範囲。手の確認と結合テスト) | 適当なローカルの文章を取り込み、単語の一致・活用形・全角半角・大小文字・日英混在を確認する。「東京都」が「京都の観光」にヒットしない(確定。0000 の完了条件)。`discard_compound_token: true` で、複合語を含むフレーズ(「は関西国際空港を利用」)が kuromoji のフレーズ(段 1)で当たる。検索の確認ケースの正本は SC 13.3 |
| JA-2 | アナライザの定義(結合テスト。実 OpenSearch の `_analyze`) | 検索インデックスのエイリアスに、フィールドを指定した `_analyze`(`{"field": "content.kuromoji", "text": ...}` と `{"field": "content.bi", "text": ...}`)を送る。4.1 の「解析の実測」(kuromoji 側)と「2-gram 側の期待」の入力(`猫`・`A サーバー`・`C++`・`C#`・`の`・`*`・`!!!`・`東京都`・`㍿`・`走った`・絵文字)が、そこに書いたトークンになる。2-gram 側は、空白・記号を含む gram ができ、1 文字の入力は gram を作らないこと。実測の記録がない入力(`ｶﾞｲﾄﾞ`・`ＡＢＣ`)は、`nfkc_cf` で全角カナ・小文字の `ガイド`・`abc` を解析した結果と同じトークンになることを確かめる(期待値を固定値で書かず、正規化後の文字列の解析結果と比べる) |
| JA-3 | マッピングの形(api の契約テスト。`tests/contract/test_schema_contract.py`) | `title`・`summary`・`content` が `index: false` でサブフィールド `kuromoji`・`bi` を持ち、それぞれ 4.2 のアナライザと `offsets`。`settings.analysis` が 4.4 の値(特に `discard_compound_token: true`、`min_gram`・`max_gram` が 2、`ja_bigram` に `token_chars` がないこと)。Search API のクエリ・ハイライトが参照するパスがすべてマッピングに存在する(SC 13.2) |
| JA-4 | 独自イメージ | `_cat/plugins` に `analysis-kuromoji`・`analysis-icu` が本体と同じ版で出る。compose と結合テスト(api・indexer・crawler・admin の実バックエンド E2E)が同じイメージで起動し、`opensearch-init` が索引を作れる |
| JA-5 | 書き込みと `_source` | Indexer の全文書き込み・要約の書き戻し・`last_seen_at` の部分更新が、v0.11 と同じ結果になる(サブフィールドは `_source` に現れない。`dynamic: strict` で拒否されない)。既存の Indexer・Crawler の結合テストが、`content` を直接検索する補助関数をサブフィールドに直したうえで通る(SC 13.10) |
| JA-6 | 長文 | 5 MiB 級の本文(区切りのない漢字を含む)の索引化が、Indexer のタイムアウト内で成功し、ハイライトが 400 にならない(`test_85`。U-10 の (b)) |

---

## 9. 未決事項(v0.12 で追加)

| ID | 内容 | 決める場所・確認方法 |
| --- | --- | --- |
| U-9 | (a) compose v2.3.3 での `build` + `image` の挙動(7 章)。(b) ICU 正規化で展開される文字(`㍿`・`㋀` など)を含む本文での強調の位置(apache/lucene#11976。PoC では `㍿` の直前に空の目印の組が出たが、目印を除いた本文は崩れなかった)。`digest` の切り出しへの影響は SC の SAA-U-16 | フェーズ 4(a)・フェーズ 6(b)。結合テストで確かめる。**解決**(2026-12-21): (a) 7 章のとおり確認済み(手元の compose v2.3.3(0022)と PR #132 の CI(0026))。(b) 結合テスト SIT-124(`tests/integration/api/test_81_search_japanese.py`)で、`㍿` を含む本文の `digest` が原文の連続した部分のままで `㍿` を含むことを確認した(0024・0029) |
| U-10 | (a) 英語の既存の期待値(記号やハイフンを含む語、`v1.2.3`・`user_id`・`ABC-123` など)が、新しいアナライザでどう変わるか(0010 で未確認)。(b) 5 MiB 級の本文の索引化時間と Indexer のタイムアウト(4.5)、`test_85` の所要時間 | フェーズ 6。変わる期待値は、理由を作業記録に残して直す(プラン 0006 のリスク表)。**解決**(2026-12-21。0024・0029): (a) 結合テスト SIT-120 に観察値を記録した。SIT-125 の `_analyze` では、kuromoji で `v1.2.3` は `v`・`1`・`2`・`3`、`user_id` は `user`・`id`、`ABC-123` は `abc`・`123` になる。助詞 `から`・`です` は kuromoji では 0 語、2-gram では語になる。(b) 実パイプラインの手の確認で、日本語 10 件と 5 MiB 級 2 件のバッチの POST は 13.65 秒(Indexer のタイムアウト 30 秒の内側)、索引は 50.8 MB。`test_85` の合成文書の書き込みは `ja_prose` 7.43 秒・`ascii_prose` 4.05 秒・`ja_unbroken` 7.9 秒 |

---

## 10. 確認状況(v0.12 で更新・追加する行)

v0.11 の 10 章の表のうち、次の行を置き換え、または追加する。他の行は v0.11 のまま。

| 項目 | 区分 | 備考 |
| --- | --- | --- |
| `title`・`summary`・`content` に Multi-fields のサブフィールド `.kuromoji`(ICU 正規化 + kuromoji の `search` モード)と `.bi`(ICU 正規化 + 文字 2-gram)を作る。`copy_to` は使わない | 確定 | 本タスク 0000 |
| kuromoji のフィルタは一般的な構成(`kuromoji_baseform`・`kuromoji_part_of_speech`・`ja_stop`・`kuromoji_stemmer`・`lowercase`) | 確定(構成の方針)/ 案(具体の並び) | 0000「kuromoji の一般的な構成」。並びは R1 |
| `discard_compound_token: true` | 案(G2-1) | PoC で `false` のときフレーズが 0 件(0010)。4.1 |
| `icu_normalizer` の `nfkc_cf`・`compose` | 案(G2-1) | R1 の推奨。4.1 |
| 2-gram は `token_chars` を指定せず、空白・記号も含む全文字で作る。2-gram の区切りに合わせた処理を Search API に持たせない | 確定 | 本タスク 0000(2026-12-20 ユーザー指示)。4.1 |
| ハイライトに使うサブフィールド(`content.kuromoji`・`content.bi`)の `offsets` | 確定 | 0000 |
| `title`・`summary` のサブフィールドにも `offsets` を付ける | 案(G2-1) | 4.2 |
| 元のフィールドを `index: false` にする | 案(G2-1) | 4.3。PoC で Multi-fields・`matched_fields` と両立(0010) |
| 4.4 のマッピング JSON 全体 | 案(提案) | v0.11 の「第4.1章のマッピング JSON 全体」の行を置き換え |
| 検索インデックスのマッピング全体(アナライザ、n-gram、フィールド型) | 案(G2 で確認) | v0.11 の「未決(architecture U-7)」を置き換え。architecture U-7 の論点のうち、アナライザと n-gram は本版で案になった |
| 日本語アナライザ(kuromoji か Sudachi)と n-gram 併用 | 確定(kuromoji + 2-gram) | v0.11 の「未決(評価セットで選定)」を置き換え。0000 で kuromoji と 2-gram に決まった。評価・比較は範囲外(0000) |
| 4.1 の JSON の `text` 型(アナライザ未指定) | (行を削除) | v0.11 の「プレースホルダ」の行。4.4 で置き換えた |
| BM25 の重み(タイトル・要約・本文) | 確定(3:2:1) | v0.11 の「値の記載なし」を置き換え。0000「重み(3:2:1)は変えない」。値の正本は SC 4.3(仮値の扱いは S 2.7) |
| 独自 OpenSearch イメージ `loreley-opensearch`(`infra/opensearch/Dockerfile`)、本体とプラグインの版の一致、`opensearch-init` は公式イメージ | 確定(独自イメージ・版の一致)/ 承認済みの案(名前・置き場・init) | v0.11 の「前提」の行を置き換え。0000・プラン 0007 |
| `indices.query.bool.max_clause_count` は既定(1,024)のまま。`q` ≤ 100 で `ﷺ` × 100 が 503 になることは既知の制限(GitHub Issue #131) | 案(G2-7) | 7 章。0019 の実測。S の SAPI-P-49 |
| 索引の大きさ約 2.25 倍・索引化の時間の増加・ヒープ 512m 据え置きの受け入れ | 案(G2-6) | 4.5 |
| 移行は対象外。開発環境は `down -v` で作り直す(データソース設定・ジョブ履歴・削除結果も消える)。リバートではスキーマは戻らない。旧スキーマの検査は入れない | 確定(移行対象外・作り直し)/ 承認済みの案(README の記載・検査なし・ロールバック) | 6.1。0000・プラン 0007 |
| 5 MiB 級の索引の大きさ・索引化時間(4.5) | 実装で確認した事実(PoC) | 大きさは 0019(本版の構成)、索引化時間は 0010(`token_chars` つきの構成)。architecture 15.4 の測定項目の一部 |

---

## v0.11 からの変更点

日本語の全文検索の導入(タスク `20261220_add_japanese_full_text_search`。GitHub Issue #130)。書き込み種別・状態値・項目の集合・`_source` の保持・Indexer のコードは変えていない。

| v0.11 | v0.12 |
| --- | --- |
| 2 章: `title`・`summary`・`content` は検索に直接使う | 検索はサブフィールド。元のフィールドは `_source` の正本で `index: false`(案) |
| 4 章: アナライザ・独自イメージ・ハイライト対象は未決、`text` 型はプレースホルダ | 4.1〜4.5 でアナライザ・サブフィールド・元のフィールドの扱い・マッピング・実測を定めた |
| 4.1: マッピングの提案(アナライザなし) | 4.4: `settings.analysis` とサブフィールドを足した提案 |
| 5.1: 日本語は形態素解析(kuromoji または Sudachi。評価して決める)、英語は標準アナライザ | kuromoji と 2-gram のサブフィールドで日本語と英語を解析する。重み 3:2:1 |
| 5.2: ハイライトはオフセットのあるフィールド | 対象は `content.kuromoji` + `matched_fields: ["content.bi"]` |
| 6 章: マッピングの変更は `_reindex` | 本版は移行の対象外で、開発環境は `down -v` で作り直す(6.1)。`_reindex` の手順は将来の方針として残す |
| 7 章: 独自イメージは前提(実装時に確認) | `infra/opensearch/Dockerfile`・`loreley-opensearch`・版の一致・compose の構成 |
| 8 章 S-10: 評価セットでアナライザを比較 | S-10 は本タスクの範囲外(行は残す)。本書だけの ID で JA-1〜JA-6(ローカルの文章での確認・アナライザ・マッピング・イメージ・書き込み・長文)を追加 |
| 9 章 | U-9・U-10 を追加 |
