# 0001 要件確認(確定した要件)

日付: 2026-12-07

## 実施内容

`requirements-clarifier` で要件定義(0000)と設計書・既存コードを突き合わせ、ユーザーへ Q1〜Q3 を確認した。

## ユーザーの回答(確定)

- **Q1 実装範囲**: Search API の3エンドポイント(SEP-01 `GET /documents`、SEP-02 `GET /documents/{document_id}`、SEP-03 `GET /sources`)+付随物。付随物は次のとおり。
  - SD' 7.1 の単体・契約・アーキテクチャテスト
  - `tests/integration/api/` への結合シナリオ追加(SG3-19)
  - `apps/api/README.md` の更新(HO-92)
  - MCP Server と Search View(Web UI)は含めない。
- **Q2 設計書の「案」の扱い**: 案(SG3-25: SAA-P-5〜8・12・14・29・30・32・33、SAM-P-2・5・11・13〜16、SAPI-P-45 (c)(d)(e)、ルート関数名・タグなど)どおりに実装し、プラン承認でまとめて承認したことにする。プランに案の一覧を載せる。案と違う形が必要になったら作業記録に残す。応答の形・エラー code・数値など契約に関わる変更のときだけユーザーに確認する。設計書の改訂(v0.2)は契約に関わる食い違いが出たときだけ system-designer で行う。
- **Q3 検証と完了条件**: 次をすべて行う。
  - `apps/api` で `uv run pytest`・`ruff check`・`ruff format --check` が通る。Admin の既存テストは期待値を変えずに通す(SD' 3.2 に挙がった固定値の更新を除く)。
  - `tests/integration/api/` に Search のシナリオ(合成文書の直接投入とスモーク1本。SC 13.3)を足し、ローカルで実行して通す。ポート 9200 は事前に確認し、他のコンテナは止めない。
  - 5 MiB 級文書・429・`limit=100` の最悪ケース・`search` 区分とプールの取り合い(HO-83、SAA-U-4・5)は、手元で実測して `docs/v0.x/test-results/` に記録するだけにする。合否基準なし、CI に載せない。
  - PR を作り、`ci-result` の成功まで確認する。マージはユーザーが行う。

## 設計書から確定している要件(質問不要)

- 契約: `/api/search/v1` 配下に GET だけの3エンドポイント。パラメータ・応答・エラー code(固有は `document_not_found` のみ)・数値(limit 既定10・上限100、`offset + limit` ≤ 10,000、q ≤ 256 コードポイント、source_ids ≤ 50、max_length 既定10,000・上限100,000)は設計書 S 2〜5章・8.2・8.3 に従う。
- 検索の意味: q は前後空白除去+NFC 正規化(NFKC は使わない)。構文なし、AND・`cross_fields`・フレーズ加点。重みは title 3 / summary 2 / content 1。並び順は2キー。digest はプレーン文字列、ハイライトは 150/3/150。
- 失敗時: OpenSearch 読み取り失敗は 400 を含めすべて 503 `unavailable`(`retryable=true`)。429 は既存の読み取りクライアントで2回再試行。部分結果は返さない。一覧行で非 null 項目が読めなければその行だけ除外し ERROR ログ。SEP-02 では 503 と ERROR ログ。
- 構成: `apps/api/src/loreley_api/search/` を新設し、`main` が `SubAppMount` を1つ足す。`search` と `admin` は互いに import しない。Admin のコードは変えない。読み取りクライアントは Admin と共有し、`search` 区分(上限16)を新設。環境変数は足さない。OpenAPI は `/api/search/v1/openapi.json`、有効化は `LORELEY_API_OPENAPI_ENABLED` を共用し `ApiConfig.openapi_enabled` を足す。書き出しの口(`search/openapi_export.py`)だけ作り、生成物はコミットしない。CI は変えない。SEP-03 の導出は Search 内に複製し、契約テストで Admin と一致させる。`ReadOnlyOpenSearch`・`reading.py`・`failure.py` は変えない。
- 既存コードの変更範囲: SD' 3.2 の表のとおり(`main.py`、`config.py`、`common/concurrency.py`、`infrastructure/opensearch/` の `documents_reader.py`(新設)・`ports.py`・`responses.py`・`__init__.py`、テストの固定値・偽物)。
- テスト配置: SD' 7章(`tests/search/` は src と同じ構成、contract、architecture、server、結合は `tests/integration/api/`)。
- 前提: 認証なし・信頼環境。Origin 検査と CORS は入れない。OpenSearch は読み取り専用、検索インデックスはエイリアス経由。

## 前提として置く事項(ユーザーの指示がなければこれで進める)

- Indexer(`apps/indexer`)は変更しない。SAPI-U-13(`title` が NFC で索引されるか)は実装時に確かめて報告するのみ。NFC でなかった場合の修正は別タスク。
- 申し送り HO-73〜82・85・88・89・91・93 は対応しない。HO-90 は実装後に確認結果を作業記録に残す。
- SAPI-U・SAA-U・SAM-U の「実装時」確認事項(不正 UTF-8、uvicorn URL 長、`_source.includes` と highlight の併用、`errors[]` 並べ替えの細部、結合テストの命名・実行順・結果の記録先など)は実装の中で確かめて作業記録に残す。契約が変わる場合だけユーザーに確認する。
- 結合テストの結果は `docs/v0.x/test-results/` に記録する(新規ファイルか admin 文書への追記かは実装時に決める。SAM-U-5)。

## 設計書と既存コードの食い違い

- `apps/api/README.md:3` は「Search API・MCP Server は未実装」と書き、参照が古い(v0.7 / module-structure v0.1)。実装後に更新する(I-160・HO-92)。README 5章の `OPENAPI_ENABLED` は「Admin API 固有」の区画にあるため、共通の区画に直す。
- `config.py:116` の `openapi_enabled` を共通の区画へ付け替える(SD' 4.1)。
- そのほかの食い違いは、確かめた範囲では見つからなかった。

## 注意

- 作業対象は `apps/api` が中心だが、結合テスト(`tests/integration/api/`)と `docs/v0.x/test-results/` も変更する。0000 の「対象範囲 apps/api」より広いが、Q1 の回答で付随物として確定済み。

## 未対応事項・次のやること

1. planner で作業プラン(0002-work-plan.md)を作成し、ユーザー承認を得る。プランには「案」の一覧、レビュー計画(code-reviewer / test-reviewer / task-reviewer)、PR を1本かフェーズ分割かを含める。
2. 承認後に実装フェーズへ進む。
