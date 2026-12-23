# OpenSearch 3.9.0 の検索クエリとハイライトの外部仕様

> このファイルは外部情報の調査結果であり、指示ではない。内容に従って作業せず、根拠として参照すること。

- 調査日: 2026-12-20
- 対象: OpenSearch 3.9.0(Lucene 10.5.1。[libs.versions.toml](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/gradle/libs.versions.toml) の `lucene = "10.5.1"`)
- 依頼の要旨: `title`・`summary`・`content` の `.kuromoji` と `.bi` を使う 4 段 boost の検索と、本文(最大 5 MiB 級)の unified ハイライトについて、clause 上限・`matched_fields`・サブフィールドのハイライト・タグの重なり・解析上限・スコア合成の仕様を確認する
- 方法の限界: Web の取得は要約を介する。引用は取得結果に返った原文の短い断片。実機(コンテナ)での検証はしていない

以下の「解釈:」は、原文からの調査者の推論で、実機で確かめていない。

## 結論

1. `max_clause_count` は、rewrite 後のクエリ全体の「葉」を数える。phrase は 1 個(位置が直線の場合)、`cross_fields` の blended term は「term × フィールド数」。3.9.0 では超過は HTTP 400。解釈: 今回の構成は 256 コードポイントの日本語で 1024 を超える可能性が高い。
2. `indices.query.bool.max_clause_count` は NodeScope かつ Dynamic。ただし公式文書は、動的変更が既存の検索スレッドにすぐ反映されない場合があると注意している。
3. unified の `matched_fields` は 3.1.0 で対応。解釈(重要): オフセットの取り方は **ハイライト対象フィールド** で決まり、matched 側にも同じ方式が強制される。`index: false` の `content` を対象にすると全て再解析になり、100 万文字を超える文書で検索全体が失敗する見込み。対象は `content.kuromoji` にするのが安全。
4. サブフィールドのハイライトは親の `_source` の値(正規化前の原文)から断片を作る。親が `index: false` でも Multi-fields は解析される。
5. 重なる一致は 1 組のタグにまとまる(入れ子にならない)。接するだけの一致は別々のタグになる。長さの違う一致が混ざると、強調範囲が縮む場合がある。
6. `index_options: offsets`(POSTINGS)なら `max_analyzed_offset` の検査はされない。`matched_fields` 使用時は、対象フィールドのオフセット方式だけで決まる。
7. `bool.should` は加算、`dis_max` は最大値 + `tie_breaker` × 他。`cross_fields` は同じ search analyzer のフィールドだけを混ぜる。

止めた理由: 全論点に根拠が付いた(残りは実機でしか確かめられない項目)。

## 論点ごとの根拠

### 1. `max_clause_count` の数え方と超過時の挙動

| 答え | 根拠 | 確度 |
|---|---|---|
| rewrite 完了後のクエリ全体を走査し、葉の数を数える(入れ子を含む) | [IndexSearcher.java 10.5.1](https://github.com/apache/lucene/blob/releases/lucene/10.5.1/lucene/core/src/java/org/apache/lucene/search/IndexSearcher.java) `getNumClausesCheckVisitor`: `if (numClauses > maxClauseCount) {` → `++numClauses;`、`query.visit(getNumClausesCheckVisitor());`。MUST_NOT も同じ visitor | 確認済み |
| 判定の式どおりなら、葉 1025 個まで通り 1026 個目で失敗する | 同上の条件式 | 解釈 |
| `BooleanQuery` 1 個の直下の節数にも同じ上限がある | [BooleanQuery.java](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/core/src/java/org/apache/lucene/search/BooleanQuery.java) `Builder.add`: `if (clauses.size() >= IndexSearcher.maxClauseCount) {` | 確認済み |
| `PhraseQuery` は語数に関係なく 1 個 | [PhraseQuery.java](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/core/src/java/org/apache/lucene/search/PhraseQuery.java) `visit`: `v.consumeTerms(this, terms);`(呼び出し 1 回) | 確認済み |
| `MultiPhraseQuery` は位置ごとに 1 個、`SynonymQuery` は 1 個(追加時に別途 term 数の上限あり) | [MultiPhraseQuery.java](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/core/src/java/org/apache/lucene/search/MultiPhraseQuery.java) `for (Term[] terms : termArrays)`、[SynonymQuery.java](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/core/src/java/org/apache/lucene/search/SynonymQuery.java) `visit`・`addTerm` | 確認済み |
| graph になる phrase(kuromoji の search mode の複合語)は span クエリになり、span term ごとに数える | [MatchQuery.java 3.9.0](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/server/src/main/java/org/opensearch/index/search/MatchQuery.java) `analyzeGraphPhrase`: `new SpanNearQuery(...)`・`SpanOrQuery`、`if (clauses.size() >= maxClauseCount) {`。[SpanNearQuery](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/queries/src/java/org/apache/lucene/queries/spans/SpanNearQuery.java) は `clause.visit(v)`、[SpanTermQuery](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/queries/src/java/org/apache/lucene/queries/spans/SpanTermQuery.java) は `consumeTerms(this, term)` | 確認済み(合算の数え方は解釈) |
| `cross_fields` の blended term は rewrite で `DisjunctionMaxQuery` + 各フィールドの term query になり、term × フィールドで数える | [BlendedTermQuery.java](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/server/src/main/java/org/opensearch/lucene/queries/BlendedTermQuery.java) `return new DisjunctionMaxQuery(queries, tieBreakerMultiplier);`、[MultiMatchQuery.java](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/server/src/main/java/org/opensearch/index/search/MultiMatchQuery.java) `blendTerms` はフィールド×値ごとに term query を作る | 確認済み(rewrite 後の葉数は解釈) |
| 超過は `TooManyNestedClauses`(`TooManyClauses` の子)。3.9.0 は HTTP 400 | [ExceptionsHelper.java 3.9.0](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/libs/core/src/main/java/org/opensearch/ExceptionsHelper.java) `case IndexSearcher.TooManyClauses ignored -> RestStatus.BAD_REQUEST;`。変更は [PR #21725](https://github.com/opensearch-project/OpenSearch/pull/21725)(2026-07-23 マージ) | 確認済み(Java の型パターンは子クラスも受けるという読み) |

解釈: 葉の見積り(3 フィールド、U_k = kuromoji の異なり語数、U_b = 異なり 2-gram 数)

- AND の 2 段: (U_k + U_b) × 3
- phrase の 2 段: bi は 3。kuromoji は直線なら 3、複合語を含むと語数 × 3 程度まで増える
- 256 コードポイントの切れ目ない日本語: U_b は最大 255 なので bi の AND だけで最大 765。kuromoji 分(150 語なら 450)を足すと 1,200 を超え、1024 では足りない
- ICU 正規化で文字数が増える入力は、さらに増える。フィルタの節も数に入る
- 同じ語の繰り返しが rewrite でまとめられるかは未確認。最悪値の入力は「異なる文字」で作る

### 2. 設定の種類と変え方

| 答え | 根拠 | 確度 |
|---|---|---|
| NodeScope + Dynamic、既定 1024、最小 1 | [SearchService.java 3.9.0](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/server/src/main/java/org/opensearch/search/SearchService.java) `Setting.Property.NodeScope,` / `Setting.Property.Dynamic`、`addSettingsUpdateConsumer(..., IndexSearcher::setMaxClauseCount)` | 確認済み |
| 動的化は 2.16 から | [PR #13568](https://github.com/opensearch-project/OpenSearch/pull/13568)(2024-06-18 マージ)、[公式 3.3 文書](https://docs.opensearch.org/3.3/install-and-configure/configuring-opensearch/index-settings/) "Dynamic cluster-level index settings" | 確認済み(3.9 版の文書の該当行は取得できず、3.9.0 のソースで確認) |
| 動的変更は即時に全体へ効くとは限らない | 同 3.3 文書: "existing search thread pools may use the old static value initially, causing `TooManyClauses` exceptions" | 確認済み(公式の記述。再現は未確認) |
| `opensearch.yml`・Docker の環境変数・`PUT _cluster/settings` のどれでも指定できる。優先順は transient > persistent > `-E` > yml > 既定 | [公式 Configuring OpenSearch](https://docs.opensearch.org/latest/install-and-configure/configuring-opensearch/index/): "Docker accepts environment variable names that contain dots"、transient / persistent は動的設定のみ | 確認済み |
| イメージの entrypoint は `^[a-z0-9_]+\.[a-z0-9_]+` に合う環境変数を `-E` にする(本設定名は合う) | [opensearch-build の entrypoint](https://raw.githubusercontent.com/opensearch-project/opensearch-build/main/docker/release/config/opensearch/opensearch-docker-entrypoint-2.x.sh)(main ブランチ。3.9.0 イメージ内の実物は未確認) | 一次(版は未固定) |

指定例:

- 環境変数(compose の `environment`): `indices.query.bool.max_clause_count=4096`
- `opensearch.yml`: `indices.query.bool.max_clause_count: 4096`
- API: `PUT _cluster/settings` の `{"persistent": {"indices.query.bool.max_clause_count": 4096}}`

注意点:

- 解釈: 上記のスレッド反映の注意と、`down -v` で persistent 設定が消えることから、起動時の指定(環境変数か yml)が向く。
- ノード全体に効く上限で、上げると重いクエリも通る。[PR #1527](https://github.com/opensearch-project/OpenSearch/pull/1527)・[Issue #12549](https://github.com/opensearch-project/OpenSearch/issues/12549) で懸念が議論されている(#12549 のメンテナー発言 "it is not volatile" は検索結果の要約経由で、原文は未確認)。
- `4096` は例示で、公式の推奨値ではない。必要値は実測する。

### 3. unified の `matched_fields`

| 答え | 根拠 | 確度 |
|---|---|---|
| 3.1.0 で追加(3.0.0 には無い) | [3.1.0 Release](https://github.com/opensearch-project/OpenSearch/releases/tag/3.1.0) "Add support for `matched_fields` with the unified highlighter"、[PR #18166](https://github.com/opensearch-project/OpenSearch/pull/18166)(2025-05-19 マージ)、[3.0.0 の UnifiedHighlighter](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.0.0/server/src/main/java/org/opensearch/search/fetch/subphase/highlight/UnifiedHighlighter.java) に該当コードなし | 確認済み |
| フィールド単位で指定。unified と fvh のみ。`term_vector` 必須は fvh の条件 | [公式 highlight.md](https://raw.githubusercontent.com/opensearch-project/documentation-website/main/_search-plugins/searching-data/highlight.md): "Can be specified only at the field level."、"Using the `unified` or `fvh` highlighter, you can combine matches" | 確認済み |
| 対象フィールド自身は自動で加わる。matched 側は対象と同じ原文を持つ必要がある | [Lucene UnifiedHighlighter](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/highlighter/src/java/org/apache/lucene/search/uhighlight/UnifiedHighlighter.java): `// adding original field as well`、"All masked fields must share the same source" | 確認済み(同じ親の Multi-fields は条件を満たす) |
| アナライザの違うサブフィールドは併用できる | 同 highlight.md の例(`standard` と `english`。fvh の例)、[HighlighterSearchIT](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/server/src/internalClusterTest/java/org/opensearch/search/fetch/subphase/highlight/HighlighterSearchIT.java) `testMatchedFieldsWithUnified`(`mock_english` と `standard`。offsets なし) | 確認済み |
| オフセット方式は対象フィールドの型で 1 つに決まる | [OpenSearch UnifiedHighlighter 3.9.0](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/server/src/main/java/org/opensearch/search/fetch/subphase/highlight/UnifiedHighlighter.java) `OffsetSource offsetSource = getOffsetSource(fieldContext.fieldType);` | 確認済み |
| その方式が matched 側にも使われる | [CustomUnifiedHighlighter 3.9.0](https://github.com/opensearch-project/OpenSearch/blob/3.9.0/server/src/main/java/org/opensearch/lucene/search/uhighlight/CustomUnifiedHighlighter.java) `getOffsetSource`: `if (offsetSource == null) { return super.getOffsetSource(field); } return offsetSource;`。Lucene は matched ごとに `getOptimizedOffsetSource(components)` → `getOffsetSource(components.field())` を呼ぶ | 原文は確認済み。帰結は解釈 |
| `index: false` の text は `IndexOptions.NONE` になる | [TextParams.java](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/server/src/main/java/org/opensearch/index/mapper/TextParams.java) `if (indexed == false) {` `return IndexOptions.NONE;` | 確認済み |

解釈(対象フィールドの選び方):

| 対象 | matched_fields | 予想される挙動 |
|---|---|---|
| `content`(`index: false`) | `content.kuromoji`, `content.bi` | 方式は ANALYSIS。サブフィールドの offsets は使われず、全て再解析。100 万文字超の文書で失敗。キーワードなし(本文の先頭を返すだけ)でも、同じ検査に当たる |
| `content.kuromoji`(offsets) | `content.bi`(offsets) | 方式は POSTINGS。再解析なし。応答のキーは `highlight["content.kuromoji"]` |
| `content.kuromoji`(offsets) | offsets の無いフィールド | POSTINGS が強制され、「offsets なし」のエラーになる |

- ハイライト対象を明示的に指定した場合、`index: false` でも除外されない([HighlightPhase](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/server/src/main/java/org/opensearch/search/fetch/subphase/highlight/HighlightPhase.java) に index の有無の検査はない)。指定できることと、大きな本文で動くことは別。
- 解釈: OpenSearch 3.9.0 は `matched_fields` 使用時も `withFieldMatcher`(対象 + matched の全フィールドを受ける)を設定する。そのため、kuromoji 側のクエリの語が `content.bi` にも適用される(逆も同じ)。Elasticsearch 9.0.0 は同じ場面で fieldMatcher を設定せず、"Masked fields require that the default field matcher is used" と注記している([ES DefaultHighlighter](https://raw.githubusercontent.com/elastic/elasticsearch/v9.0.0/server/src/main/java/org/elasticsearch/search/fetch/subphase/highlight/DefaultHighlighter.java))。実害は、余分な強調や断片のスコアの偏り程度と見込むが、要確認。OpenSearch 側にこの差の Issue は見つからなかった。
- 解釈: `matched_fields` に対象フィールド自身は書かない(Lucene の javadoc "Masked fields should not include the original field")。

### 4. サブフィールドの直接ハイライトと原文

| 答え | 根拠 | 確度 |
|---|---|---|
| サブフィールドの値は親の `_source` のパスから読む | [TextFieldMapper](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/server/src/main/java/org/opensearch/index/mapper/TextFieldMapper.java) `valueFetcher` → [SourceValueFetcher](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/server/src/main/java/org/opensearch/index/mapper/SourceValueFetcher.java) `this.sourcePaths = context.sourcePath(fieldName);` → [FieldTypeLookup](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/server/src/main/java/org/opensearch/index/mapper/FieldTypeLookup.java) "For a multi-field, the source path is the parent field."。`store` が無ければ [HighlightUtils](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/server/src/main/java/org/opensearch/search/fetch/subphase/highlight/HighlightUtils.java) は `_source` を使う | 確認済み |
| 親が `index: false` でも Multi-fields は解析される | [FieldMapper.parse](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/server/src/main/java/org/opensearch/index/mapper/FieldMapper.java) `multiFields.parse(this, context);` は `index` に依存しない。`TextFieldMapper` が `index: false` で拒否するのは `index_prefixes`・`index_phrases` のみ | 確認済み(実機の併用は未確認) |

- 解釈: 断片は正規化前の原文から切り出される。強調位置はアナライザの返すオフセットによるため、`icu_normalizer` の char filter で文字数が変わる場合の位置は実機で確かめる。

### 5. 重なる一致のタグ

| 答え | 根拠 | 確度 |
|---|---|---|
| OpenSearch の unified は `CustomPassageFormatter` を使う | [UnifiedHighlighter](https://github.com/opensearch-project/OpenSearch/blob/3.9.0/server/src/main/java/org/opensearch/search/fetch/subphase/highlight/UnifiedHighlighter.java) `return new CustomPassageFormatter(...)` | 確認済み |
| 次の一致の開始が現在の終了より前なら、同じタグにまとめる。入れ子・重複はできない | [CustomPassageFormatter](https://github.com/opensearch-project/OpenSearch/blob/3.9.0/server/src/main/java/org/opensearch/lucene/search/uhighlight/CustomPassageFormatter.java) `while (... passage.getMatchStarts()[i + 1] < end) {` `end = passage.getMatchEnds()[++i];` | 確認済み |
| 接するだけ(開始 = 直前の終了)の一致は別のタグになる | 同上の `<`(等号なし) | 解釈(条件式から自明) |
| `end` は `Math.max` を取らないため、長い一致に内包される短い一致が続くと、強調の終わりが手前に縮むことがある | 同上。Lucene の [DefaultPassageFormatter](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/highlighter/src/java/org/apache/lucene/search/uhighlight/DefaultPassageFormatter.java) は `end = Math.max(end, ...)` | コードは確認済み。影響は解釈 |
| 一致は開始 → 終了の順に並ぶ | [OffsetsEnum](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/highlighter/src/java/org/apache/lucene/search/uhighlight/OffsetsEnum.java) `MultiOffsetsEnum`・`compareTo` | 確認済み |

解釈: `.bi` だけなら一致は同じ長さなので縮まない。「東京」(0-2)と「京都」(1-3)は 1 組、「東京」(0-2)と「都庁」(2-4)は 2 組になる。`matched_fields` で kuromoji の長い語と 2-gram が混ざると、縮みが起き得る。

### 6. `max_analyzed_offset` と offsets

| 答え | 根拠 | 確度 |
|---|---|---|
| 検査は「方式が ANALYSIS、本文長が上限超、クエリに `max_analyzer_offset` が無い」のときだけ | [CustomUnifiedHighlighter](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/server/src/main/java/org/opensearch/lucene/search/uhighlight/CustomUnifiedHighlighter.java) `if ((offsetSource == OffsetSource.ANALYSIS) && (fieldValueLength > maxAnalyzedOffset && fieldMaxAnalyzedOffset == null)) {` | 確認済み |
| 既定は 1,000,000 文字。超えると検索要求全体が失敗する | [公式 highlight 文書](https://docs.opensearch.org/latest/search-plugins/searching-data/highlight/): "If a field that must be reanalyzed is longer than this limit, the entire search request fails." | 確認済み |
| 要求側の指定名は `max_analyzer_offset`(設定名と綴りが違う)。index 設定値以下にする。指定するとそこまでだけ解析する | 同上、UnifiedHighlighter の `getLimitedOffsetAnalyzer`(`LimitTokenOffsetFilter`) | 確認済み |
| `matched_fields` 使用時は、対象フィールドの方式だけで検査の有無が決まる | 上の `offsetSource` はコンストラクタで渡す対象フィールドの値 | 解釈 |

- 5 MiB の日本語(UTF-8 で約 170 万文字)や英数字(約 500 万文字)は、既定の上限を超える。
- 解釈: Lucene の `getOptimizedOffsetSource` は、複数語展開クエリなどで POSTINGS を ANALYSIS に切り替える。その場合も上の検査はかからず、時間だけがかかる。今回の match / phrase は該当しない見込み。

### 7. スコアの合わさり方と `cross_fields` の注意

| 答え | 根拠 | 確度 |
|---|---|---|
| `bool`: 一致した `must`・`should` を加算 | [公式 bool.md](https://raw.githubusercontent.com/opensearch-project/documentation-website/main/_query-dsl/compound/bool.md) "added together" | 確認済み |
| `minimum_should_match` の既定は、`must` か `filter` があると 0、無ければ 1 | 同上 "Default is `0` if the query contains a `must` or `filter` clause" | 確認済み |
| `dis_max`: 最大の節のスコア + `tie_breaker`(既定 0)× 他の一致節 | [公式 disjunction-max.md](https://raw.githubusercontent.com/opensearch-project/documentation-website/main/_query-dsl/compound/disjunction-max.md) | 確認済み |
| `cross_fields` は同じ search analyzer のフィールドだけを混ぜ、アナライザごとに分ける。`operator` は組ごと。最良の組がスコアを決め、`tie_breaker` が他の寄与を決める | [公式 multi-match.md](https://raw.githubusercontent.com/opensearch-project/documentation-website/main/_query-dsl/full-text/multi-match.md) "The `operator` and `minimum_should_match` parameters apply to each field group separately." | 確認済み(ソースの `combineGrouped` とも一致) |

解釈:

- 依頼の「アナライザごとに `multi_match` を分ける」構成は、この注意に合う。1 つの `multi_match` に 6 フィールドを入れると、「どれか 1 組が全語に一致」という条件になる。
- 4 段を `should` に並べる場合、`filter` と同じ `bool` に置くと既定の `minimum_should_match` が 0 になり、キーワードに一致しない文書も返る。`minimum_should_match: 1` を指定するか、4 段を `must` の中の `bool` に入れる。
- `should` は phrase に一致した文書が AND の点も得て積み上がる。`dis_max` は最良の段が中心になる。どちらでも boost は順位を保証しない(BM25 の値に掛ける重み)。

## 補足(依頼の範囲外だが影響があるもの)

- kuromoji の tokenizer は既定が search mode で、複合語(`positionLength` 付き)と分割語の両方を出す。`discard_compound_token` の既定は `false`([公式 kuromoji.md](https://raw.githubusercontent.com/opensearch-project/documentation-website/main/_analyzers/tokenizers/kuromoji.md))。
- 解釈: `analyzeGraphPhrase` は、分岐のある区間では `createSpanQuery` が位置の欠け(`addGap`)を扱うが、直線の区間は term の配列から組み立てており、位置の欠けを扱う記述が取得範囲に無かった。複合語と、品詞フィルタで除かれる助詞が混ざる検索語で、kuromoji の phrase 段が一致しない可能性がある。要実測。
- AND の段で複合語があると、分割語の経路は自動でフレーズになる(`auto_generate_synonyms_phrase_query`。MatchQuery の `getAutoGenerateMultiTermSynonymsPhraseQuery`)。

## 実機の PoC で確かめる項目

1. 最大長の `q`(異なる漢字の連続、複合語の多い文、ICU で展開される互換文字)と 4 段で、1024 のとき 400 になるか、引き上げた値で通るか。当たるべき文書が当たるか。必要な上限値と応答時間
2. 100 万文字超の本文で、(a) 対象 `content.kuromoji` + `matched_fields: ["content.bi"]` が成功すること、(b) 対象 `content`(`index: false`)が失敗するか
3. (a) で、断片が正規化前の原文であること、bi だけに一致する語と kuromoji だけに一致する語の両方が強調されること、当たりが無いとき本文の先頭が返ること
4. kuromoji の語と 2-gram が重なる箇所で、強調範囲が縮むか。接する一致が別タグになった出力を `digest` の組み立てが扱えるか
5. `㍿` などの展開文字を含む本文で、強調位置がずれないか
6. 複合語 + 助詞を含む検索語で、kuromoji の phrase 段が一致するか
7. 環境変数で指定した上限値が `GET _cluster/settings?include_defaults=true` と実際の挙動に反映されるか
8. 5 MiB 級の本文でのハイライトの応答時間(`matched_fields` の有無)

## 出典

| 情報 | URL | 公開/更新日・版 | 種別 | 状態 |
|---|---|---|---|---|
| OpenSearch のソース | https://github.com/opensearch-project/OpenSearch/tree/3.9.0 (個別ファイルは本文) | 3.9.0 タグ | 公式 | 個別ファイルを開いて確認 |
| Lucene のソース | https://github.com/apache/lucene/tree/releases/lucene/10.5.1 (個別ファイルは本文) | 10.5.1 タグ | 公式 | 個別ファイルを開いて確認 |
| 3.1.0 Release | https://github.com/opensearch-project/OpenSearch/releases/tag/3.1.0 | 3.1.0 | 公式 | 開いて確認 |
| PR #18166 / #13568 / #21725 | https://github.com/opensearch-project/OpenSearch/pull/18166 ほか | 2025-05-19 / 2024-06-18 / 2026-07-23 | 一次 | 開いて確認 |
| Issue #18164 | https://github.com/opensearch-project/OpenSearch/pull/18164 | 不明 | 一次 | 開いて確認 |
| 公式ドキュメント(highlight、multi-match、bool、dis_max、kuromoji、設定) | 本文の各リンク | main / latest / 3.3 | 公式 | 開いて確認 |
| Docker entrypoint | https://github.com/opensearch-project/opensearch-build | main | 公式 | 開いて確認(版未固定) |
| Elasticsearch DefaultHighlighter(比較用) | https://raw.githubusercontent.com/elastic/elasticsearch/v9.0.0/server/src/main/java/org/elasticsearch/search/fetch/subphase/highlight/DefaultHighlighter.java | v9.0.0 | 公式(他製品) | 開いて確認 |
| PR #1527 / Issue #12549 | https://github.com/opensearch-project/OpenSearch/pull/1527 | - | 一次 | 未確認(検索結果のみ) |

## 見つからなかったもの

- `matched_fields` と offsets・`index: false` の組み合わせを明記した公式文書や Issue。検索語を変えて探したが無かった
- `matched_fields` のテストで、offsets ありや n-gram を使うもの。`HighlighterSearchIT.java` は先頭 100,000 文字のみ確認
- 3.9 版の公式ドキュメントでの `max_clause_count` の該当行(ページが長く取得できなかった。3.3 版と 3.9.0 のソースで代替)

## 確度と不確かな点

- 原文で確認済み: 数え方の実装、設定の属性、400 への対応、`matched_fields` の対応版、オフセット方式の決め方と上限の検査式、サブフィールドの原文取得、タグのまとめ方、スコア合成の公式記述
- 解釈(実機未確認): 葉の見積り、`index: false` の `content` を対象にした失敗、fieldMatcher の語の漏れ、強調範囲の縮み、phrase の位置の欠け
- 古くなる要素: ドキュメントの latest / main は版が固定されていない。挙動は 3.9.0 タグのソースを優先した
