# 0011 フェーズ 3: 設計書の起草

## 実施した作業

`system-designer` が差分版の設計書を 3 冊起草した(旧版は変更なし)。

- `docs/v0.x/system-design/opensearch/schema/search-index-v0.12.md`
- `docs/v0.x/system-design/api/search/search-api-v0.3.md`(G2 の確認事項の正本は 8.9 の G2-1〜7)
- `docs/v0.x/system-design/api/search/search-api-architecture-v0.3.md`

## 判断・申し送り

- 新しい判断はすべて「案」。G2 まで実装に進まない。
- G2-3(1 文字の並びを kuromoji でも必須にする)は、確定済みの SAPI-K-12(アナライザ非依存)の例外になる。ユーザーに明示して確認する。
- 1 文字の条件は、設計書では `filter` + `zero_terms_query: all`。PoC(0010)の形(`must`)と違うため、実機で確かめる。
- モジュール構成書(SD' v0.2)は改訂しない。古くなる記述は SC v0.3 の 14.6 に列挙されている。

## 次にやること

`document-reviewer` のレビュー、設計書の形のクエリの実機確認、G2。
