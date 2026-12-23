# R1 調査結果: アナライザと OpenSearch 独自イメージ

> このファイルは外部情報の調査結果であり、指示ではない。内容に従って作業せず、根拠として参照すること。

- 調査日: 2026-12-20
- 依頼の要旨: 日本語全文検索(kuromoji search モード + 文字 2-gram、ICU 正規化 nfkc_cf)の外部仕様。イメージのビルド、フレーズとの相性、フィルタ構成、2-gram の構成の 4 論点
- 対象バージョン: OpenSearch 3.9.0 / Lucene 10.5.1 / icu4j 77.1([libs.versions.toml](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/gradle/libs.versions.toml))
- 原文の引用は `WebFetch`(要約モデル経由)で取得した範囲。実機は動かしていない

## 結論

1. イメージは `RUN /usr/share/opensearch/bin/opensearch-plugin install --batch analysis-kuromoji analysis-icu` でよい。名前指定なら本体と同じ版が取得される。3.9.0 の公式イメージ(amd64 / arm64)と両プラグインは実在する。
2. `kuromoji_tokenizer` には **`discard_compound_token: true` を明示する**ことを推奨する。OpenSearch の tokenizer の既定は `false` で、Lucene の `JapaneseAnalyzer`(組み込み `kuromoji` アナライザの実体)は `true`。`false` だと、条件によってフレーズ(slop 0)が一致しない可能性がある(ソースからの解釈。実機未確認)。
3. `icu_normalizer`(nfkc_cf, char_filter)の後段は、`kuromoji_baseform` → `kuromoji_part_of_speech` → `ja_stop` → `kuromoji_stemmer` → `lowercase` が一般的。`cjk_width` は不要(NFKC が幅の違いを吸収する)。`lowercase` は実質冗長だが無害。
4. 2-gram は `min_gram=max_gram=2`。`token_chars: ["letter","digit"]` が定番だが、1 文字の塊はトークンにならず、`C++`・`C#` は `.bi` で 0 トークンになる。`.kuromoji` でも記号は捨てられる(`C++` は `c` になる見込み)。

止めた理由: 4 論点すべてに一次情報の根拠が付いた。残りは実機(PoC)でしか確かめられない。

## 推奨する設定の案(未実行)

```dockerfile
ARG OPENSEARCH_VERSION=3.9.0
FROM opensearchproject/opensearch:${OPENSEARCH_VERSION}
RUN /usr/share/opensearch/bin/opensearch-plugin install --batch analysis-kuromoji analysis-icu
```

```json
"analysis": {
  "char_filter": {
    "ja_icu_normalizer": { "type": "icu_normalizer", "name": "nfkc_cf", "mode": "compose" }
  },
  "tokenizer": {
    "ja_kuromoji": { "type": "kuromoji_tokenizer", "mode": "search", "discard_compound_token": true },
    "ja_bigram":   { "type": "ngram", "min_gram": 2, "max_gram": 2, "token_chars": ["letter", "digit"] }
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
```

`C++`・`C#` を `.bi` で拾うなら、`"token_chars": ["letter","digit","custom"], "custom_token_chars": "+#"` にする(設計判断)。

## 論点 1: イメージのビルド

| 項目 | 答え | 根拠 | 確度 |
| --- | --- | --- | --- |
| Dockerfile の手順 | 公式の例は `FROM` + `opensearch-plugin install --batch <pluginId>`。複数指定できる | [Docker](https://docs.opensearch.org/latest/install-and-configure/install-opensearch/docker/)「Working with plugins」。[Plugins](https://docs.opensearch.org/latest/install-and-configure/plugins/): "Multiple plugins can be installed in a single invocation." | 確認済み |
| 対象プラグイン | どちらも追加プラグイン(イメージに同梱されない側) | [Additional plugins](https://docs.opensearch.org/latest/install-and-configure/additional-plugins/index/): `analysis-icu`・`analysis-kuromoji`(1.0.0 以降)、"can be installed by name" | 確認済み |
| 取得元 | `https://artifacts.opensearch.org/releases/plugins/<id>/<版>/<id>-<版>.zip` | [InstallPluginCommand.java (3.9.0)](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/distribution/tools/plugin-cli/src/main/java/org/opensearch/tools/cli/plugin/InstallPluginCommand.java) | 確認済み |
| 整合性の検査 | 名前指定の公式プラグインは SHA-512 と PGP 署名(`.sig`)を検査する | 同上 | 確認済み |
| 版の一致 | 名前指定は実行中の版で URL を作る。非互換は導入時に `IllegalArgumentException` | 同上 / [PluginsService.java](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/server/src/main/java/org/opensearch/plugins/PluginsService.java) `verifyCompatibility` | 確認済み |
| 3.9.0 の実在 | イメージのタグ(amd64 / arm64、更新 2026-11-15)と、両プラグインの `.sha512` が取得できた | [Docker Hub API](https://hub.docker.com/v2/repositories/opensearchproject/opensearch/tags/3.9.0) / [kuromoji sha512](https://artifacts.opensearch.org/releases/plugins/analysis-kuromoji/3.9.0/analysis-kuromoji-3.9.0.zip.sha512) / [icu sha512](https://artifacts.opensearch.org/releases/plugins/analysis-icu/3.9.0/analysis-icu-3.9.0.zip.sha512) | 確認済み |
| 版の変数の共有 | `FROM` より前の `ARG` は `FROM` で使える | [Dockerfile reference](https://docs.docker.com/reference/dockerfile/)「ARG and FROM」 | 確認済み |
| Compose の注意 | `build` と `image` を両方書くと、`pull_policy` 未指定では先に pull を試す | [Compose Build](https://docs.docker.com/reference/compose-file/build/): "Compose attempts to pull the image first and then builds from source" | 確認済み |

ビルドの安定性とオフライン導入(解釈):

- ビルド時に `artifacts.opensearch.org` への通信が要る。レイヤキャッシュがあれば再取得しない。CI でキャッシュを持たなければ毎回取得する。通信できる開発機と CI なら、オフライン導入は不要と考える。取得先の可用性を示す公式情報は見つからなかった。
- オフライン化する場合は zip を置いて `file:` URL で導入できる。ただしソース上、この経路は SHA-512 と署名の検査を通らないため、Dockerfile 側で照合が要る。
- 版を上げてもイメージ名の版が変わらないような Dockerfile の変更は、`up --build` でないと反映されない。リポジトリの結合テストは `up -d --build` を使っている。
- `pull_policy: build` を指定する案もあるが、仕様の記述は取得できず未確認。リポジトリの資料にある compose v2.3.3 での対応も未確認。
- 3.9.0 の[リリースノート](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/release-notes/opensearch.release-notes-3.9.0.md)に、解析プラグインや ngram の変更は見当たらなかった。"Fix HTTP connection leaks in plugin install command" がある。

## 論点 2: search モードとフレーズクエリ

### 確認した事実

- search モードは、分割した語に加えて複合語も同じ位置に出す。例の「関西国際空港」は、位置 0 に `関西` と `関西国際空港`(positionLength 3)、位置 1 に `国際`、位置 2 に `空港`([OpenSearch kuromoji tokenizer](https://docs.opensearch.org/latest/analyzers/tokenizers/kuromoji/))。
- 索引は positionLength を無視する。"Indexing ignores the positionLength attribute"([Elastic Token graphs](https://www.elastic.co/guide/en/elasticsearch/reference/current/token-graphs.html)。Lucene 共通の挙動についての Elastic の説明)。
- `discard_compound_token` の既定:
  - OpenSearch 3.9.0 の tokenizer: `settings.getAsBoolean(DISCARD_COMPOUND_TOKEN, false)`([KuromojiTokenizerFactory](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/plugins/analysis-kuromoji/src/main/java/org/opensearch/index/analysis/KuromojiTokenizerFactory.java))
  - Lucene 9.0 以降の素の既定は `true` に変わった。"the default value is changed to true"([MIGRATE.md](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/MIGRATE.md)、LUCENE-9123)
  - `JapaneseAnalyzer` は `new JapaneseTokenizer(userDict, true, true, mode)`(3 番目が discardCompoundToken)([JapaneseAnalyzer](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/analysis/kuromoji/src/java/org/apache/lucene/analysis/ja/JapaneseAnalyzer.java))。OpenSearch の組み込み `kuromoji` はこれを使う([KuromojiAnalyzerProvider](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/plugins/analysis-kuromoji/src/main/java/org/opensearch/index/analysis/KuromojiAnalyzerProvider.java))
- 複合語を残すと同義語フィルタが壊れる(LUCENE-9123 / 9173)。Elastic の日本語検索の解説も `discard_compound_token: true` を使う([ブログ](https://www.elastic.co/blog/how-to-implement-japanese-full-text-search-in-elasticsearch)。理由は同義語展開)。
- OpenSearch の `match_phrase` は、クエリ側がトークングラフのとき、slop 0 では `SpanNearQuery` / `SpanOrQuery` を、slop > 0 では経路ごとのフレーズの OR を作る([MatchQuery (3.9.0)](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/server/src/main/java/org/opensearch/index/search/MatchQuery.java) `analyzeGraphPhrase`)。

### 解釈(実機未確認)

- 索引では複合語の長さが 1 になるため、「複合語 → 次の語」の経路はつながらず、分割語の経路だけが正しくつながる。
- slop 0 の場合、`SpanOr` は開始が同じなら終了が短い方(複合語)を先に返す([SpanPositionQueue](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/queries/src/java/org/apache/lucene/queries/spans/SpanPositionQueue.java))。[NearSpansOrdered](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/queries/src/java/org/apache/lucene/queries/spans/NearSpansOrdered.java) の `stretchToOrder` は、2 番目以降の節を "as little as necessary" だけ進め、戻って別の候補を試さない。このため、**複合語がクエリの途中にある(前後に語がある)と、分割語の経路が試されず一致しない可能性がある**。この症状を直接報告する Issue は見つからなかった。
- `discard_compound_token: true` なら索引もクエリも直線のトークン列になり、この問題は起きない。
- 代わりに、複合語そのものの一致による加点はなくなる。AND は分割語の AND になる。
- 別の失敗要因として、同じ文字列でも前後の文脈で分割が変わりうる。その場合は `.bi` の段が補う(一般的な性質。今回は裏取りしていない)。

## 論点 3: kuromoji の構成

| 項目 | 答え | 根拠 | 確度 |
| --- | --- | --- | --- |
| 標準の並び | char `cjk_width` → tokenizer → baseform → part_of_speech → ja_stop → stemmer → lowercase | [OpenSearch Kuromoji](https://docs.opensearch.org/latest/analyzers/language-analyzers/kuromoji/)、Lucene `JapaneseAnalyzer` | 確認済み(2 ソース) |
| ICU を使う例 | 公式の `japanese_icu_analyzer` は char `icu_normalizer` + `kuromoji_iteration_mark`、tokenizer の後に baseform・part_of_speech・ja_stop・kuromoji_stemmer・lowercase。`cjk_width` は無い | 同 OpenSearch ページ | 確認済み |
| `cjk_width` の要否 | 不要。NFKC は半角・全角カタカナを同じ文字列にする | [UAX #15](https://www.unicode.org/reports/tr15/) 1.2: "the halfwidth and fullwidth katakana characters will normalize to the same strings" | 確認済み |
| nfkc_cf の内容 | NFKC + 大小文字の畳み込み + 無視可能文字(異体字セレクタ等)の除去 | [ICUNormalizer2Filter](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/analysis/icu/src/java/org/apache/lucene/analysis/icu/ICUNormalizer2Filter.java): "removes Default Ignorables (NFKC_Casefold)"。[OpenSearch ICU normalization](https://docs.opensearch.org/latest/analyzers/character-filters/icu-normalization/): 既定は `nfkc_cf`、`mode` 既定は `compose` | 確認済み |
| `kuromoji_stemmer` | 長さ 4 以上のカタカナ語の末尾の `ー` を除く。全角カタカナのみ対象(nfkc_cf を前に置けば満たす) | [JapaneseKatakanaStemFilter](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/analysis/kuromoji/src/java/org/apache/lucene/analysis/ja/JapaneseKatakanaStemFilter.java): `DEFAULT_MINIMUM_LENGTH = 4` | 確認済み |
| 品詞・ストップワード | 未指定なら Lucene の既定を使う。ストップワードは日本語のみで、ASCII の語は無い | [PartOfSpeech factory](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/plugins/analysis-kuromoji/src/main/java/org/opensearch/index/analysis/KuromojiPartOfSpeechFilterFactory.java)、[ja_stop factory](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/plugins/analysis-kuromoji/src/main/java/org/opensearch/index/analysis/JapaneseStopTokenFilterFactory.java)、[stopwords.txt](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/analysis/kuromoji/src/resources/org/apache/lucene/analysis/ja/stopwords.txt) | 確認済み |
| 記号 | `discard_punctuation` の既定は `true`。判定には空白・句読点に加え数学記号なども含む | KuromojiTokenizerFactory、[ViterbiNBest](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/analysis/kuromoji/src/java/org/apache/lucene/analysis/ja/ViterbiNBest.java) `isPunctuation` | 確認済み(区分の一覧は要約) |

`kuromoji_iteration_mark`(踊り字の展開)は公式の ICU の例にあるが、Lucene の `JapaneseAnalyzer` には無い。任意で、今回の要件には無い。

### オフセット(ハイライトの位置)

- 設計上は原文の位置を指す。`ICUNormalizer2CharFilter` は長さが変わるたびに補正を記録する([ソース](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/analysis/icu/src/java/org/apache/lucene/analysis/icu/ICUNormalizer2CharFilter.java) `recordOffsetDiff`)。`NGramTokenizer` は `correctOffset(...)` を使う。kuromoji 側の該当行は今回引用していない。
- **未修正の不具合がある**: 1 文字が複数に展開される互換文字で、途中のトークンの終了位置が足りなくなる。[apache/lucene#11976](https://github.com/apache/lucene/issues/11976)(2022-11-25 起票、取得時点で open。例は `㋀` → `1` `月`)。原因は char_filter 共通の `correctOffset` の制約とされる。
- 解釈: `㍿` → `株式会社` も同じ形になりうる(強調が空や不自然になる)。通常の全角英数・半角カナで同様の不具合があるという報告は、今回の範囲では見つからなかった。

## 論点 4: 2-gram の構成

### 確認した事実

- ngram tokenizer の既定は `min_gram` 1・`max_gram` 2。`token_chars` の既定は空で、すべての文字(空白を含む)を残す([OpenSearch ngram](https://docs.opensearch.org/latest/analyzers/tokenizers/ngram/))。
- クラスの中身([CharMatcher (3.9.0)](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/modules/analysis-common/src/main/java/org/opensearch/analysis/common/CharMatcher.java)): `letter` = `Character.isLetter`、`digit` = `Character.isDigit`、`punctuation` = 各種の句読点(connector・dash・other など)、`symbol` = currency・math・other・modifier の記号。`custom` は `custom_token_chars` が必須([NGramTokenizerFactory](https://raw.githubusercontent.com/opensearch-project/OpenSearch/3.9.0/modules/analysis-common/src/main/java/org/opensearch/analysis/common/NGramTokenizerFactory.java))。
- [NGramTokenizer](https://raw.githubusercontent.com/apache/lucene/releases/lucene/10.5.1/lucene/analysis/common/src/java/org/apache/lucene/analysis/ngram/NGramTokenizer.java): 対象外の文字で区切ってから n-gram を作り、またがない。出力するトークンは常に `setPositionIncrement(1)`。サロゲートペアは分割しない。
- Elastic の解説は `min/max=2`、`token_chars: ["letter","digit"]`、ngram 側を `type: phrase` で検索する([ブログ](https://www.elastic.co/blog/how-to-implement-japanese-full-text-search-in-elasticsearch))。

### 入力ごとの見込み(解釈。`_analyze` で要確認)

| 入力 | `["letter","digit"]` の `.bi` | 備考 |
| --- | --- | --- |
| `猫` | 0 トークン | クエリが 1 文字だけなら `.bi` は当たらない |
| `A サーバー` | `サー` `ーバ` `バー` | `A` の条件が `.bi` から消える。`ー`(U+30FC)は文字(Lm)扱い |
| `C++` / `C#` | 0 トークン | `punctuation`・`symbol` を足すと `c+` `++` / `c#`。`custom: "+#"` でも同様(`+` は symbol、`#` は punctuation) |
| `AB-123` | `ab` `12` `23` | ハイフンで分かれる |
| `東京・大阪` | `東京` `大阪` | `・` で分かれる |
| `〇` を含む語 | `〇` で分かれる | U+3007 は区分 Nl で letter でも digit でもない |

Unicode の区分は一般知識に基づき、今回は原典を開いていない。

### 知られる落とし穴

1. 2 文字未満の語は当たらない。複数語の AND では、その語の条件が黙って消える。
2. フレーズでない AND は、gram が離れていても当たる(`東京都` → `東京` と `京都`)。
3. 解釈: 位置は区切りをまたいで連続する。`.bi` のフレーズは「東京 都庁」が「東京。都庁」に当たり、間の 1 文字の塊(位置を消費しない)も飛び越える。
4. `token_chars` を空(全文字)にすると、空白入りの gram ができる。
5. 代案の `cjk_bigram` の `output_unigrams` は、比較が対象外のため深掘りしていない。

`.kuromoji` 側では `猫` は 1 語として残る見込み。`A` や `C`(記号を除いた後)の品詞判定は未確認。`の` のようなストップワードだけの語は、`.kuromoji` でも `.bi` でも 0 トークンになる。AND の保証は、語ごとに「`.kuromoji` か `.bi`」を求める組み立てと合わせて設計する必要がある。

## PoC で確かめること

1. 独自イメージがビルドでき、`_cat/plugins` に 2 つが出る。`build` + `image` の compose が、使用する compose の版で期待どおり動く。
2. `_analyze`(`explain: true`)で、上の表の入力と `C++`・`C#`・`A`・`猫`・`の` のトークン。
3. 「前の語 + 複合語 + 次の語」の文で、`match_phrase` が当たる(`discard_compound_token: true`)。解釈の裏取りをするなら `false` で当たらないことも見る。
4. `ﾃﾞｰﾀ`・全角英数・`㍿`・`㋀`・異体字セレクタを含む本文で、索引化がエラーにならず、ハイライトが原文の正しい位置を指す。
5. `.bi` のフレーズが句読点や 1 文字の塊をまたぐ挙動を、仕様として許容するか。
6. 英語の既存の期待値(記号やハイフンを含む語)が退行しない。

## 出典

すべて 2026-12-20 に開いて確認。公開日が分からないページは記載していない。

| 種別 | 情報 |
| --- | --- |
| 公式 | OpenSearch docs(docker、plugins、additional-plugins、kuromoji、ngram、icu-normalization)、OpenSearch 3.9.0 のソースとリリースノート、Lucene 10.5.1 のソースと MIGRATE.md、Docker docs、Docker Hub API、artifacts.opensearch.org、UAX #15 |
| 一次 | [apache/lucene#11976](https://github.com/apache/lucene/issues/11976)(2022-11)、[LUCENE-9123](https://issues.apache.org/jira/browse/LUCENE-9123) |
| 記事(ベンダー) | Elastic の日本語検索ブログ、Elastic Token graphs(Elasticsearch の文書のため、OpenSearch には参考扱い) |

## 見つからなかったもの・取れなかったもの

- 論点 2 の「複合語を残すと slop 0 のフレーズが落ちる」を直接示す Issue・記事。Apache JIRA / GitHub、Elasticsearch の Issue、日本語記事を検索した。近いのは LUCENE-5331(入れ子の span が当たらない。同じ原因かは不明、未確認)。
- `artifacts.opensearch.org` の可用性に関する公式情報。
- Compose の `pull_policy` の仕様本文。
- 3.9.0 のプラグイン導入が Docker で失敗するという報告は、検索した範囲では見当たらなかった。

## 確度と不確かな点

- 確認済み: 導入手順、取得元と検査、3.9.0 の実在、`discard_compound_token` の既定の違い、`match_phrase` のグラフの扱い(ソース)、フィルタ構成、ngram の区切りの仕様。
- 解釈(実機未確認): フレーズが落ちる条件、入力ごとのトークン、`.bi` のフレーズが区切りをまたぐこと、`㍿` のオフセット、CI のビルドの安定性。
- 単一ソース: オフセットの不具合(#11976)。
