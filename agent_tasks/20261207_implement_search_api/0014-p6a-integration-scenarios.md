# 0014 P6a 結合シナリオ・障害系の追加・合成文書の安全条件

日付: 2026-12-07
プラン: 0002 P6 + 0003 R3・R4・R5 + 0004 S3(P6a)。実装担当: code-implementer(実 Docker で実行まで実施)。メインは diff・ruff・後始末を確認。全件のメインによる再実行は P6b の後に1回行う。

## 実施内容

- `tests/integration/api/support.py`(追記): `SearchApi`(SEP-01〜03 のクライアント)と、合成文書の書き込み部品(`verify_loreley_it_opensearch`・`SyntheticDocument`・`SyntheticDocumentWriter`・`SyntheticWriteRefusedError`・`SearchProbeDocument`)。
- `conftest.py`: フィクスチャ `search_api`・`synthetic_documents`(セッション)・`search_probe_document`。
- `test_80_search.py`(新規。SIT-80〜95 の 16 テスト。CI でも動く通常のシナリオ)。
- `test_90_component_failures.py`: AIT-90・91 の停止区間に Search 3 EP が 200 の確認、AIT-92 に 503 `unavailable`・`retryable=true` の確認と復旧後の正常応答の確認を追加(停止・起動の周回は増やさず、Admin 側の期待値は変えていない)。
- `README.md`: SIT の説明・表、「合成文書の安全条件」の節、`-k test_80`、57 テストへの更新。環境変数は足していない。

## 安全条件(0003 R3。fail-closed)の実装

書き込み口(`SyntheticDocumentWriter`)は、構築時(セッションに 1 回)に次を**すべて**満たすときだけ作られる。満たさない・docker を実行できないときは例外で、使うテストは skip ではなく ERROR で止まる(0004 S3)。

1. 接続先 URL が `http://127.0.0.1:<port>` か `http://localhost:<port>`。
2. `docker ps` で、ラベル `project=loreley-it` かつ `service=opensearch` の実行中コンテナがちょうど 1 つ(`docker inspect` のラベルでも同じ)。
3. そのコンテナが `127.0.0.1:<接続先ポート>` をコンテナの 9200 に publish している(別プロジェクトの Fess が同じポートを使っていても、そちらには書かない)。
4. `loreley-documents` エイリアスがちょうど 1 つの索引を指している。

手動で拒否を確認した: 9201(コンテナが publish していないポート)・10.0.0.5・https・PATH に docker がない状態は拒否、正しい 9200 と localhost は通る(テストコードにはしていない)。

その他: `source_id` は `it-search-<label>-<一意値>`。`new_source_id` で作ったもの以外は、書き込み・削除・件数確認とも拒否する。削除は `_delete_by_query` の `term` 完全一致だけ(前方一致・ワイルドカード・全件削除の口はない)。削除後に refresh し、残存件数 0 を確認する(テストごとの `finally`=`owned_source` と、セッション終了時の `cleanup_all` の 2 段)。書き込みは `POST /loreley-documents/_bulk`(エイリアス経由。`create` で書き、`_index` は書かない。実機でそのまま通った。実体の索引名 `loreley-documents-000001` は `writer.backing_index` に保持)。Bulk は 1,000 件ずつ。文書の形は Indexer の `build_source` に合わせた。

## 実行結果(実装担当による全件 1 回)

`scripts/run-api-integration-test.sh`(`--keep` なし): **57 passed / 0 skipped / 0 failed、535.55 秒**(既存 Admin 41 + 新規 Search 16)。ログ: `tests/integration/api/results/pytest-20261207-112022.log`(gitignore 済み)。IT の ruff(`ruff check`・`ruff format --check`)は通る。`apps/api` のコードは import していない。

## `[observed]`(実機)

- **SAA-U-6**(NFC 後 256 コードポイントの `q` 4 種: 異なる CJK 256 個・絵文字 256 個・CJK+U+3099 を 128 組・CJK 128 語の空白区切り): **4 種とも 200**(total は 1・0・0・1)。503・500 はなかった。
- **SAA-U-7**(`_source.includes` と `highlight` の併用): 動く。`_source` は指定したキーだけになり、highlight の断片は `excludes` のときと**同一**。
- **SAA-U-8**(api に直接送った長い URL): `source_ids` 50 件 × 256 文字(URL 13,424 文字)は 200。未知のパラメータ名 8 KiB・20 KiB は 400 の JSON `invalid_request`。未知のパラメータ名 60 KiB は 400 だが本文は JSON でない(uvicorn の `Invalid HTTP request received.`)。400 の JSON が返る上限は 20〜60 KiB の間(正確な境界は未測定。httpx が 64 KiB 超を送れず、それ以上は未試験)。
- **SAPI-U-13 / SAA-U-3**(実パイプライン): NFD のファイル名がホスト上で NFD のまま保持されている状態で、`title`・`path`・`external_id` の**すべてが NFC** で索引された。NFC の `q` も NFD の `q` も同じ 1 件に当たった。`document_id` は独立実装と一致。(Crawler の filesystem コネクタが NFC にする。0005 の下調べのとおり。)
- **SIT-85(10,001 件)**: Bulk 投入 + refresh 6.5 秒、`offset=9900, limit=100` の検索 0.13 秒、削除 + 0 件確認 2.8 秒。
- 障害系: 停止中の `reason` は `name_not_resolved`、AIT-92 の EP-06 は `crawler_unavailable`(既存と同じ傾向)。AIT-92 の復旧後も合成文書は残り、Search は 200 に戻った。

## 設計書との食い違い(重要。P6b で優先して確認する)

**句読点・語区切りのない長い連続の `digest` が、設計書の見積もり(約 1,500 文字。S 6.4 R-1・SC 5.4。0004 B-3 の実測 1,506〜1,507 文字)にならず、本文全体になった。**

- SIT-87(漢字・ひらがな・カタカナ連続・空白なし ASCII、各 3,000 コードポイント)で、キーワードなし・ありとも、断片は 1 つで長さ 3,000(=本文全体)。500・1,000・1,400・1,600・3,000・10,000・100,000 コードポイントの漢字・ASCII を使い捨てスクリプトで試すと、いずれも断片の長さは本文全体と同じで、上限は見えていない。
- API は切らず、OpenSearch を直接検索した `highlight.content` と一致する(SIT-87 で確認)。**API の不具合ではない**。OpenSearch は同じ 3.9.0(`deploy/compose/.env.example`)。
- 0004 B-3 の実測は「約 3000 文字のテキスト」で漢字のみ 1506・ひらがなのみ 1506・カタカナ 1507・ASCII 1507(当たりなし時は約 1500)で、全文の半分程度。**条件(当たりの位置・本文の作り方・設定)の違いで結果が変わっている可能性があり、原因は未解明**。
- 設計の前提(1 断片約 1,500 文字、`limit=100`・3 断片の最悪ケースで約 45 万文字)が成り立たず、**`digest` の長さが本文長に比例しうる**。5 MiB 級の連続文書では、1 ヒットあたり最大で本文全体の長さになりうる(`limit=100` で理論上 500 MiB 級)。**契約・設定の判断が要りうるため、P6b で本文長と断片長の関係を実測してから、ユーザーに報告して判断を仰ぐ**(0002 3章の案 7 は「ハイライト設定はコード定数」、S は「API 側で断片を切らない」(SAPI-P-3)。変更するなら設計書の改訂が要る)。
- SIT-87 の assertion は「断片が本文の部分文字列で、最長が 1,000 コードポイント以上」にして、実測を満たしたまま通る。docstring に「設計は約 1,500 と見積もるが実機では本文全体」と書いた。

## 確かめていないこと

- CI(GitHub Actions)での実行。Linux ホストでの実行。
- 429 由来の 503 の区別(0004 S1)は P6a では扱っていない(P6b)。
- 初回のビルドは約 3〜4 分かかった。

## 後始末の確認

実行後に `docker ps -a` は無関係な停止中コンテナ `opensearch-opensearch-1`(4 週間前から。触っていない)だけ、`loreley-it` のボリューム・ネットワーク・`data/`・排他ロックの残りなし、5 ポートの LISTEN なし。メインも `docker ps -a`・`ls data` で確認した。

## 検証(メイン)

IT の `ruff check`・`ruff format --check` は通る(13 files already formatted)。変更は `tests/integration/api/` 配下のみ(README・conftest・support・test_90・test_80)。全件の再実行は P6b の後に 1 回行う。

## 未対応事項・次にやること

- P6b: 5 MiB 級の機能テスト(`LORELEY_IT_SEARCH_HEAVY=1`。assertion あり。429 由来の 503 のみ許容し、既存ログと OpenSearch 側の統計で 429 を裏付ける)、実測(`LORELEY_IT_SEARCH_MEASURE=1`。0003 R2 の表と 0004 S2 の最悪ケース)、**`digest` の長さと本文長の関係の実測**。
- `docs/v0.x/test-results/search-api-integration.md` の作成(メイン)。
