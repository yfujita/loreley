# 0005 P0 準備

日付: 2026-12-07
プラン: 0002 + 0003 + 0004(P0)

## 実施内容

1. 作業ブランチ `feature/20261207-implement-search-api` を `main` から作成した。
2. **開始 SHA: `ef99555695920ae5368027078da944ba8c7a343b`**(短縮 `ef99555`)。以降の比較基準はこの SHA。
3. ベースラインの共通検証(`apps/api`、変更前)を実行した。
4. SAPI-U-13(`title` が NFC で索引されるか)の下調べをした。

## ベースライン(開始 SHA 時点)

| 検証 | 結果 |
| --- | --- |
| `uv run pytest -q` | 3941 passed(約 2 分) |
| `uv run ruff check` | All checks passed |
| `uv run ruff format --check` | 260 files already formatted |
| `uv lock --check` | Resolved 39 packages(差分なし) |

## SAPI-U-13 / SAA-U-3: `title` の NFC の下調べ(結論は報告のみ。Indexer は変更しない)

- **Indexer は `title` を正規化しない**: `apps/indexer/src/loreley_indexer/documents/search_document.py:59` が `"title": document.title` をそのまま書く。Indexer が NFC にするのは `external_id`(`documents/document_id.py:14-21`)と本文だけ。
- **Crawler の filesystem コネクタが `title` を NFC にして渡す**: `apps/crawler/src/loreley_crawler/connectors/filesystem/fetch.py:148-152`(コメントに「Indexer は `external_id` と本文だけを NFC にするので」とある)。`documents/fetching.py:74` は `title` の孤立サロゲートを置換するだけ。
- **検索インデックスのスキーマ**(`infra/opensearch/schema/search-index.json`): `title` は `text` + `index_options: offsets` で、`settings` にカスタムアナライザはない(`number_of_shards` と `number_of_replicas` だけ)。つまり既定のアナライザで索引される(アナライザ改善は HO-74 の将来課題)。
- **結論**: 現在唯一のコネクタ(filesystem)では、`title` は NFC で索引される。**NFC は Indexer ではなく Crawler のコネクタが保証している**ため、将来のコネクタが NFC にしない `title` を渡すと、NFC の `q` がタイトルに当たらない場合がある。契約に影響しないので、Search API の実装では対応しない。結合テストで NFD のファイル名の当たり方を確かめて記録する(P6)。別タスクの候補: Indexer での `title` の NFC 化、またはコネクタ規約への明記。

## 変更したファイル

- 作業記録・STATUS.md のみ(コードの変更なし)

## 未対応事項・次にやること

1. P1(既存コードの基盤変更)を `code-implementer` に依頼する: `config.py`(`ApiConfig.openapi_enabled`・区画付け替え)、`common/concurrency.py`(`CATEGORY_SEARCH`=16)、テスト更新。
2. P0 の作業記録・STATUS.md をブランチにコミットする(プランの前提どおり。push は P8)。
