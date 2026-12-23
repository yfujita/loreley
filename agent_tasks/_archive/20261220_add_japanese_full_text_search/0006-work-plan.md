# 0006 作業プラン: 日本語の全文検索(kuromoji + 2-gram のハイブリッド)

planner が作成した(2026-12-20)。**ユーザーの承認待ち**。

## 1. 目的とゴール

`title`・`summary`・`content` を kuromoji(`.kuromoji`)と文字 2-gram(`.bi`)の両方で解析し、Search API のクエリを 4 段の boost で並べる。ゴールは 0000 の「完了条件」をすべて満たすこと。

## 2. 確定事項・前提

確定事項は 0000 のとおり(移行・評価・比較は対象外。Multi-fields。4 段の boost。重み 3:2:1。外部契約の維持。OpenSearch 3.9.0)。

プランで置いた前提:

- イメージの定義は `infra/opensearch/Dockerfile` に置く。CI の既存の規則(`.github/scripts/ci_changes.py` の `infra/opensearch/.*`)で必要なテストが動くため、CI の変更は不要の見込み。
- 結合テストと E2E は `deploy/compose/compose.yaml` を土台に `up --build` するので、compose を `build:` にすれば反映される。
- 元のフィールドは、Indexer の書き込み先と `_source` の正本として残す。Indexer のコードは変えない。
- ブランチと PR は 1 つ。

## 3. 影響範囲

- 新規: `infra/opensearch/Dockerfile`(`analysis-kuromoji`・`analysis-icu`)
- `infra/opensearch/schema/search-index.json`(analysis の設定、サブフィールド)、`init-indices.sh`(コメント)
- `deploy/compose/compose.yaml`(`opensearch`・`opensearch-init` のイメージ)、`.env.example`
- `apps/api/src/loreley_api/search/`: `query/builder.py`(4 段の構成)、`query/fields.py`、`query/highlight.py`、`derivation/digest.py` と応答を読む層
- 単体テスト: `tests/search/query/`(`max_clause_count` の静的テストを含む)、`derivation`、`test_responses.py`、`tests/contract/test_schema_contract.py`
- 結合テスト: `tests/integration/api/test_80_search.py`(標準アナライザ前提の期待値、SIT-94 を 200 の検査に変更、日本語のテストの追加)、`test_85`(回帰)、`test_86`(動くことの確認)
- 設計書(新しい版): `search-index-v0.12.md`、`search-api-v0.3.md`、`search-api-architecture-v0.3.md`(モジュール構成書は必要な場合だけ)
- README(イメージのビルドと、`down -v` での作り直し)

## 4. フェーズ

| # | 内容 | 担当 | 完了条件 |
| --- | --- | --- | --- |
| 0 | 作業ブランチの作成、基準コミットの記録 | メイン | 記録がある |
| 1 | 調査 R1・R2(並列) | web-researcher | 各論点に結論・出典・確度がある。未解決は PoC の項目にしている |
| 2 | PoC(実機で設計の分岐を確認) | メイン(重ければ code-implementer) | (a)〜(d) に実機の結果と推奨案がある |
| G1 | PoC の結果の確認 | メイン → 必要ならユーザー | `q` の上限を下げる案しかない場合はユーザーに確認 |
| 3 | 設計書の改訂とレビュー | system-designer → document-reviewer | Critical・Important がない |
| G2 | 設計判断の承認 | ユーザー | 元のフィールドの扱い、boost の値、`max_clause_count` への対処、`digest` の選び方を承認 |
| 4 | 実装 A: イメージ・スキーマ・compose・契約テスト | code-implementer | api の単体テスト、indexer・crawler の結合テストが通る |
| 5 | 実装 B: クエリ・ハイライト・digest と単体テスト | code-implementer | api の単体テスト・lint・型検査が通り、OpenAPI に差分がない |
| 6 | 結合テストと README | code-implementer | api(5 MiB を含む)・indexer・crawler の結合テスト、admin 実バックエンド E2E が通る。ローカル文章での手の確認を記録 |
| 7 | レビュー | code-reviewer・test-reviewer | Critical・Important が解消 |
| 8 | PR と CI | メイン | `ci-result` が成功。マージはユーザー |
| 9 | タスクレビュー(実装フェーズが複数あるため実施) | task-reviewer | Critical・Important が解消 |

- G2 で未承認の判断が残る間は、フェーズ 4 以降に進まない。
- web-ui-reviewer は省く(Web UI を変えないため)。
- test-reviewer の変異確認中は、結合テスト・E2E を回さない。
- フェーズの結果が後続の前提と食い違う場合は、プランを見直す記録を残す。

### フェーズ 1 の論点(対象: OpenSearch 3.9.0)

**R1 アナライザとイメージ**(`research/analyzer-and-image.md`)

1. プラグインの導入手順、バージョンの一致、CI でのビルドの安定性
2. kuromoji の search モードとフレーズクエリの相性(分割した語の位置の問題と対処)
3. kuromoji の一般的なフィルタ構成と `icu_normalizer`(nfkc_cf)の並び
4. 2-gram の構成(`token_chars`、1 文字の語、記号・空白の扱い)

**R2 クエリとハイライト**(`research/query-and-highlight.md`)

1. `max_clause_count` の数え方(phrase・`cross_fields` の内部の語も数えるか)
2. その設定の名前と変え方
3. unified ハイライタの `matched_fields` への対応
4. サブフィールドのハイライトが、原文の位置で断片を返すか
5. 重なるトークン(2-gram)の強調タグの形
6. offsets があるとき `max_analyzed_offset` が適用されないこと

### フェーズ 2 で確かめること

PoC は scratchpad に置き、独立した compose プロジェクトで、9200 以外のポートを使う。ほかのコンテナは止めない。

- (a) `max_clause_count`: NFC 後 256 コードポイントの `q`(異なる CJK 文字、日本語の文章、ASCII の語の羅列、絵文字、結合文字、空白区切り 128 語)で 200 になるか。超える場合の候補は、A 上限の設定を上げる / B 長い `q` で一部の段の語数を抑える / C `q` の上限を下げる(契約の変更)。
- (b) ハイライト: `content.bi` だけの当たりから `digest` が作れるか。目印方式(SAPI-F-5)とかみ合うか。2 つのサブフィールドの断片の選び方。5 MiB 級の索引化・検索の時間、索引の大きさ、ヒープ 512m で OOM にならないか。
- (c) 4 段の boost: 条件をそろえた文書で狙った順になるか(boost の候補は 8/4/2/1)。0 語の `q` が全件にならない。「東京都」が「京都の観光」に当たらない。英語が退行しない。
- (d) 元のフィールドの扱い(標準アナライザのまま、`index: false` など)。

## 5. テスト方針

- 単体: クエリの形(4 段・重み・`must`/`should`/`filter`)、節数の静的検査、ハイライト設定、`digest` の選び方の分岐、スキーマの契約テスト
- 結合: 実際の OpenSearch とプラグインで、単語・活用形・全角半角・大小文字・日英混在・部分一致・`content.bi` だけの `digest`・4 段の順・フィールドをまたぐ AND・フレーズ加点・0 語・最大長。既存テストの全件と E2E
- 手の確認: 適当なローカル文章

## 6. リスクと対策

| リスク | 対策 |
| --- | --- |
| 256 字で `max_clause_count` を超える(可能性が高い。推測) | PoC で実測し A か B で解決。C しかなければユーザーに確認 |
| kuromoji の search モードでフレーズが一致しない | R1 と PoC で確認し、設定で対処。できなければ G2 で構成を相談 |
| 5 MiB の本文で索引が大きく遅くなる、OOM になる | PoC と `test_85` で確認。ヒープの既定値の見直しは G2 に含める |
| 重なった強調で `digest` の位置がずれる | PoC で形を確認し、テストに重なりのケースを入れる |
| CI のイメージのビルドが不安定 | フェーズ 8 で確認する |
| 標準アナライザ前提の既存テストが落ちる | 設計書に合わせて期待値を直し、理由を残す |

ロールバックは、PR をマージしないか、リバートする。

## 7. 未解決事項

元のフィールドの扱い、boost の値、`max_clause_count` への対処、`digest` の選び方(調査・PoC・G2 で決める)。
