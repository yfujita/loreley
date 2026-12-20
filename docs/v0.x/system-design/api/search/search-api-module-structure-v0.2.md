# Search API モジュール構成設計書 v0.2

- 版: v0.2(`digest` の 1 断片の最大長を API 側で設ける改訂。ゲート3 回答済み(2026-12-06。回答の正本は作業記録 0018)。実装タスクで SAM-P(ゲート3で回答のなかった案)と SAPI-U・SAA-U・SAM-U を確認する。区分欄が正。実装タスクでの追加確認 SG3-29〜34(2026-12-07)の回答の正本は、実装タスクの作業記録 0022(SG3-29〜31)・0023(SG3-32〜34))
- 更新日: 2026-12-21(同一 v0.2 内の更新)
- 前版: v0.1(`search-api-module-structure-v0.1.md`)
- 改訂履歴(v0.2。2026-12-07): S v0.2 の SAPI-P-3(`digest` の 1 断片を最大 300 コードポイントに切る。SG3-29・30)と、SC v0.2 の 5.2・5.4(要求ごとの乱数つきの目印・1 断片の切り出し。SAA-P-34・P-35)の**置き場**を定めた。目印の型は `base/models.py`、目印を作る関数(乱数)は `services/highlight_marks.py`、最大長の定数は `base/constants.py` に置き、`query`・`derivation` は目印を引数で受ける純粋関数のままにする。応答モデルと OpenAPI に `digest` の `maxLength` を出さない(SG3-34)。依存規則(R-S1〜R-S5)・許可表・`main.py` は変えない。変えた箇所: 2.1(図の `derivation` の説明)・3.1・3.3(新設。v0.2 で変える実装)・4.2・4.4〜4.7・5.1・6 章(末尾の注)・7.1〜7.3・7.6(新設。v0.2 で変えるテスト)・10.1(SAM-F-12 の新設)・10.3(SAM-P-5・P-13・P-14 の更新、P-18・P-19 の新設)・10.4(SG3-29〜34 の注)・10.7(SAM-U-7 の新設)。
- 同一 v0.2 内の更新(2026-12-21。タスク `20261220_add_japanese_full_text_search`。PR #132。新しい判断・ID はない): S v0.3・SC v0.3(日本語の全文検索)の実装に合わせた読み替えを足した。(1) 4.6 の `criteria` の「256 コードポイントの判定」は **100 コードポイント**に読み替える(S v0.3 の SAPI-K-26。数え方と 400 `field=q`・`reason=range` は変えない)。(2) 4.6 の拡張点の表の `max_clause_count` の静的テストの式(`len(SEARCH_FIELDS) × 256 + 1 < 1,024`)は廃止された。SC v0.3 の 4.9 の構造の固定のテストに読み替える(上限は既定の 1,024 のまま)。(3) ほかの置き場の変更(`query/fields.py` の段の表・サブフィールドの接尾辞、ハイライトの対象のフィールド、`DocumentsReader.search` の `highlight_field` 引数など)は SC v0.3 を正とする。変えた箇所: 4.6(短い注)。
- 位置づけ: Search API(`api` コンテナの `search` パッケージ)の**モジュール・ディレクトリ・依存規則・DI・テストの配置**。契約は S(`search-api-v0.2.md`)、内部の設計(クエリ・ハイライト・取得・SEP-03 の導出・設定・並行性・障害時の動作)は SC(`search-api-architecture-v0.2.md`)が正本で、本書は**それを `apps/api` のどこにどう置くか**を決める。共通規約は `../api-base-design-v0.9.md`(以下 A。共通規約の本文は v0.8 と同じ)、構成の手本は `../admin/admin-api-module-structure-v0.4.md`(以下 AM)。MCP Server の接続方式・Tool の設計は含まない。
- 改訂履歴(v0.1。2026-12-06。SG3-27 は 2026-12-07): 初版。S・SC と、作業記録 0000〜0020、`apps/api` の実装(10.1 に確認した範囲)を入力にした。確定(K)は 0000 §4 の制約だけで、ほかは案・実装で確認した事実・導出。ゲート3(0018)の回答を反映し、回答した項目の区分は「確定(ゲート3。0018 SG3-n)」(ID の接頭辞は変えない)。10.4 は旧仮番号 `C-n`・`N-n` と SG3-n の対応表。SAM-U-2 は取り下げ。
- 出典の略記: 「0000〜0012」は、タスク `20261206_create_search_api_design_doc` の作業記録。S・SC の ID は `SAPI-*`・`SAA-*`・旧仮番号 `C-n`(SC 14.7)で引用する。実装タスク `20261207_implement_search_api` の作業記録は「実装タスクの作業記録 NNNN」と書く(番号が重なるため)。

## 0. この文書について

- 対象: `apps/api/src/loreley_api/search/` の構成、`main`・`config`・`common`・`infrastructure` に足すもの、依存規則と自動検査の更新点、DI・クライアントの寿命、OpenAPI の分離と書き出し、テストの配置。
- 範囲外: 契約(S)、クエリ・ハイライト・取得・導出の中身(SC)、MCP Server の接続方式・Tool(MCP の設計)、Search View の設計、認証・認可(#12 と将来の設計)、アナライザ・マッピング・再インデックス(別タスク。HO-74)。コード・設定ファイルは作らない。クラス名・ファイル名は設計上の名前で、実装時に変えてよい(依存の向きと置き場は変えない)。
- 読み方: 1 章で方針、2 章で構成図、3 章でディレクトリ、4 章でモジュールの詳細、5 章で主要シナリオの流れ、6 章で依存規則と自動検査の更新点、7 章でテストの配置、8 章で OpenAPI の書き出しと CI、9 章で決めないこと、10 章に確認状況(ID・ゲート3の回答)。v0.1 の実装(PR #97)に対して v0.2 で変える実装とテストは、3.3 と 7.6 にまとめた。

### 区分の凡例(S・SC と同じ定義)

| 区分 | 意味 |
| --- | --- |
| 確定(`-K-`) | 0000 にユーザーが書いた事項、0001 のユーザー回答、0007 の SG2-13・SG2-16、ゲート3の回答(0018)で確定した事項((v)。下の行)。**本書の K は 0000 §4 の制約だけ**(10.2。S・SC と同じ定義。ゲート3の確定は ID の接頭辞を変えず、区分欄に書く) |
| 確定(ゲート3。ID は `-P-`・`-U-` のまま) | ゲート3(2026-12-06。記録は 0018)でユーザーが選択肢を選んで回答した事項(S・SC の同名の区分と同じ)。区分欄に「確定(ゲート3。0018 SG3-n)」と書く。`-K-` と同じ強さで、**ID の接頭辞は変えない**。**現在の区分は 10.3・10.4 の区分欄が正** |
| 承認済みの案 | ユーザーがゲート1・2 で承認した案(S・SC の引用)。ゲート3で最終確認したものは「確定(ゲート3)」に移した |
| 案 | ユーザーが承認していない提案。ゲート3で回答のなかったもの(実装タスクで確認する)がここに残る |
| 未決 | 決めていない |
| 実装で確認した事実 | コード・設定・テストを読んで確かめた事実。ユーザーの確認ではない(10.1 の SAM-F) |
| 推測 | 根拠が弱い想定 |
| 導出 | 他の記述から導いた事項 |

昇格(案 → 確定)は、ゲートの回答を受けてメインエージェントが依頼したときだけ行う。ゲート3の昇格は 0018 の回答だけを根拠にした。

### ID 体系

- 判断: `SAM-K-n`(確定)/ `SAM-P-n`(案)/ `SAM-U-n`(未決・実装時確認)/ `SAM-F-n`(実装で確認した事実)。欠番は再利用しない。
- 既存設計との不整合: `I-n`(本書の予約範囲 I-160〜169。S は I-140〜149、SC は I-150〜159)。
- 申し送り: A v0.9 の 9 章(9.2.16)が唯一の置き場(HO-73〜93。うち HO-86・87 は取り下げ。内容の正本はそこで、本書の 10.6 は ID と要点だけ)。本書が足す HO は HO-89〜92(10.6)。
- ゲート3の回答: SC の旧仮番号 `C-n`(SC 14.7)と、本書の旧仮番号 `N-n`(10.4)は、`SG3-n` に対応する(10.4 の表)。回答は 0018。

### 関連文書(いずれも `docs/v0.x/` 配下)

| 略称 | 文書 | 本書との関係 |
| --- | --- | --- |
| S | `system-design/api/search/search-api-v0.2.md` | 契約(エラー code・入力規約・数値・OpenAPI の方針) |
| SC | `system-design/api/search/search-api-architecture-v0.2.md` | 内部の設計。本書はその置き場を決める |
| A | `system-design/api/api-base-design-v0.9.md` | 層規則(5.4・7 章)・OpenAPI の方針(5.4・7 章)・申し送り(9 章。本書に関わるものは 9.2.16 の HO-73〜93) |
| AM | `system-design/api/admin/admin-api-module-structure-v0.4.md` | 構成・依存規則・テストの手本(R1〜R12・許可表) |
| 実装 | `apps/api/`・`apps/web/scripts/`・`.github/` | 10.1 に確認した範囲 |

---

## 1. 概要

- Search API は、`apps/api/src/loreley_api/` に **`search` パッケージを足す**形で実装する。`health`・`admin` と同じ機能パッケージで、`main` が組み立て、外側のアプリ(`server.create_app`)に `SubAppMount("/api/search/v1", …)` を 1 つ足す(SAM-P-1。SAA-F-8)。
- `search` は `admin` を import せず、`admin` も `search` を import しない(SAM-K-2)。共有するのは `common`・`infrastructure.opensearch`・`server`・`health` の既存部品(SAM-K-1)。
- **HTTP に依存する層と依存しない層を分ける**(SC 2.4。SAM-P-3)。HTTP に依存するのは `routers`・`schemas`・`app` だけ。`criteria`(入力の値の規則)・`query`(クエリの組み立て)・`derivation`(導出)・`services`・`base` は `fastapi`・`starlette`・`common.http` を import しない。MCP が同じサービスを使うときの境界で、自動検査で守る(6 章)。
- 既存コードへの変更は小さく、**Admin のコードは変えない**(SAM-P-4)。変更するのは 3.2 の一覧のとおり(次の範囲だけ)。
  - `main.py`・`config.py`(組み立てと設定)
  - `common/concurrency.py`(`search` 区分)
  - `infrastructure/opensearch`(Search 用 Reader・応答のパーサ。クライアント生成・失敗の分類は変えない)
  - `tests/architecture`・`tests/contract`・`tests/fakes`・`tests/api_config.py`・`tests/common/test_concurrency.py`(固定値・許可表・偽物と、`search` 区分・`openapi_enabled` に伴う更新)
- 新しい環境変数は足さない(SC 9.1。確定(ゲート3。SG3-18))。OpenAPI の有効化は既存の `LORELEY_API_OPENAPI_ENABLED` を共用する(SC 9.4。確定(ゲート3。SG3-10))。
- 新しい抽象は作らない(SAM-K-3)。Search の導出を Admin と共有するための `common` への移動もしない(SC 8.2 (a)。確定(ゲート3。SG3-8))。

---

## 2. 構成図

### 2.1 モジュールと依存

矢印は「import する」。処理の順序は 5 章。

```mermaid
graph TD
    Web["web(Nginx。外部)<br>/api/ を api へ中継"]
    OS["OpenSearch(外部)"]

    main["main.py / config.py<br>設定の読み込み・組み立て・起動"]
    server["server<br>外側アプリ(汎用の口)"]
    health["health<br>GET /healthz"]
    admin["admin(機能パッケージ。変更なし)"]

    subgraph search["search(機能パッケージ。新設)"]
        sEntry["search 入口<br>app・dependencies・openapi_export"]
        routers["routers<br>HTTP の表記・応答への写像"]
        schemas["schemas<br>応答モデル(pydantic)"]
        services["services<br>3 つの操作(HTTP 非依存)"]
        criteria["criteria<br>入力の値の規則・q の正規化(純粋)"]
        query["query<br>クエリの組み立て(純粋)"]
        derivation["derivation<br>digest(最大長の切り出し)・取得の切り出し・SEP-03 の導出(純粋)"]
        base["base<br>定数・ドメインの型・例外(HTTP 非依存)"]
    end

    subgraph infra["infrastructure.opensearch(追加あり)"]
        docReader["documents_reader<br>検索・取得(新設)"]
        oldReaders["sources / jobs / search_index の Reader<br>(既存。SEP-03 が再利用)"]
        ro["ReadOnlyOpenSearch<br>(変更なし)"]
    end

    common["common(葉。concurrency に search 区分を足す)"]

    Web --> server
    main --> server
    main --> health
    main --> admin
    main --> sEntry
    main --> infra
    sEntry --> routers
    sEntry --> services
    sEntry --> schemas
    routers --> services
    routers --> schemas
    routers --> criteria
    routers --> base
    services --> query
    services --> derivation
    services --> base
    services --> docReader
    services --> oldReaders
    query --> base
    criteria --> base
    derivation --> base
    schemas --> base
    docReader --> ro
    oldReaders --> ro
    ro --> OS
    search -.-> common
    infra -.-> common
```

- `admin` と `search` の間に矢印はない(R2。6 章)。`server` はどの機能パッケージも import しない(R3)。
- `services` → `docReader`・`oldReaders` は **Protocol と型だけ**(AM R6 と同じ慣習。生のクライアントを作るのは `infrastructure` の生成関数だけで、呼ぶのは `main`)。
- `criteria` を import するのは `routers` だけ(HTTP の入力の値の規則を適用する)。`services`・`query` は検証済みの型(`SearchCriteria` ほか。`base/models.py`)を受けるだけで、`criteria` を import しない。MCP が `criteria` を使うときの許可は、MCP の設計が許可表に足す(9 章)。

### 2.2 実行の単位

- 1 リクエスト = 1 つの `async def` ハンドラ。ブロッキングの OpenSearch 呼び出しは `BlockingRunner.run(CATEGORY_SEARCH, …)` でスレッドに渡す(SC 10.1)。
- `main` が `BlockingRunner` を **1 つだけ作り**、Admin と Search に渡す(SAM-P-7)。区分ごとに独自の上限を持つので、共有しても `search` と `opensearch` の枠は競合しない。
- OpenSearch の読み取りクライアントは**増やさない**(既存の読み取り用(Admin と共有)とプローブ用のまま。SC 10.2。確定(ゲート3。SG3-9)。SAM-P-8)。Search の Reader は、SEP-03 の既存 Reader のインスタンスを含め、Admin と同じ読み取りクライアントに結びつける。プール 16 は Admin と共有し、`search` 区分(16)と `opensearch` 区分(16)の取り合いは実装時に実測する(HO-83)。

---

## 3. ディレクトリ構成

### 3.1 `search` パッケージ(新設)

`apps/api/src/loreley_api/search/`。最終形は Admin に合わせる(0000 §4。SAM-P-2)。**✱ は HTTP に依存しない(6 章 R-S1 で検査)**。

```
search/
├── __init__.py               # 入口: create_search_app・SearchDependencies・SearchReaders・build_search_dependencies・SEARCH_API_PREFIX
├── app.py                    # create_search_app(サブアプリ。OpenAPI の調整・servers・operationId)
├── dependencies.py           # SearchDependencies(組み立て済みの 3 サービス)・SearchReaders・build_search_dependencies(目印を作る関数を検索のサービスに結ぶ。4.2)
├── openapi_export.py         # OpenAPI JSON の書き出し(8 章。N-2)
├── base/ ✱
│   ├── constants.py          # 契約の数値(S 2.7。digest の 1 断片の最大長を含む)・source_id の正規表現・document_id の正規表現
│   ├── models.py             # ドメインの型(frozen dataclass): SearchCriteria・FetchCriteria・SearchPage・DocumentContent・SourceSummary・HighlightMarks(ハイライトの目印の対)ほか
│   ├── violations.py         # Reason・FieldViolation(入力の違反。値を持たない)
│   └── errors.py             # ドメインの例外: InvalidCriteriaError・DocumentNotFoundError・SearchUnavailableError
├── criteria/ ✱ (純粋。呼ぶのは routers と将来の MCP の入口だけ。4.5)
│   ├── keyword.py            # normalize_keyword(q): 空白除去 → NFC → 空判定 → 長さ(SAA-P-10)
│   ├── search.py             # read_search_criteria(…): q・source_ids・limit・offset の値の規則
│   └── fetch.py              # read_fetch_criteria(…): document_id・offset・max_length の値の規則
├── query/ ✱ (純粋)
│   ├── fields.py             # SEARCH_FIELDS(フィールドと重み)・SEARCH_SOURCE_EXCLUDES・FETCH_SOURCE_INCLUDES
│   ├── filters.py            # FILTER_BUILDERS(フィルタ句を作る関数の並び)・source_ids の terms
│   ├── sorting.py            # sort_of(criteria)(キーワードの有無で 2 通。末尾は document_id)
│   ├── highlight.py          # ハイライトの設定(数値は定数。pre_tags・post_tags は引数の目印。SC 5.2)
│   └── builder.py            # build_search_body(criteria, marks) -> dict(SC 4.2 の 2 つの形)
├── derivation/ ✱ (純粋)
│   ├── digest.py             # digest_of(highlight, marks)(目印を除き、1 断片を最大長に切り出す。SC 5.4)
│   ├── document_view.py      # 検索ヒット・取得結果のドメインの型への変換(欠落と null を同じに扱う。SC 7.1)
│   ├── slice.py              # コードポイント単位の切り出し・next_offset(SC 6.2)
│   └── source_summary.py     # SEP-03 の導出(last_completed_at・last_crawl・文書数。SC 8.1・8.2 (a))
├── services/ ✱
│   ├── document_search.py    # DocumentSearchService(SEP-01)
│   ├── document_fetch.py     # DocumentFetchService(SEP-02)
│   ├── source_list.py        # SourceListService(SEP-03)
│   └── highlight_marks.py    # new_highlight_marks()(要求ごとの目印を乱数で作る。SC 5.2。4.5)
├── schemas/
│   ├── documents.py          # 検索・取得の応答モデル
│   ├── sources.py            # データソース一覧の応答モデル
│   └── errors.py             # エラー応答のモデル(OpenAPI 用)
└── routers/
    ├── __init__.py           # create_search_router(search・fetch・sources のサービス)
    ├── documents.py          # SEP-01・SEP-02
    ├── sources.py            # SEP-03
    ├── request_input.py      # 表記の検査(未知のパラメータ・整数の表記・繰り返し)と Depends
    └── api_errors.py         # SearchApiError(ApiError の派生)・ErrorCode・ドメインの例外 → 応答への写像
```

- Admin との対応: `base`・`derivation`・`schemas`・`routers`・`services` は Admin と同じ役割。`criteria`・`query` は Search だけ。**`crawler_mapping`・`failures` は作らない**(Crawler 連携がなく、`Failed` の写像は `services` に書ける。導出)。
- `base/` に HTTP のエラー型(`ApiError` の派生)を置かない(Admin の `base/errors.py` は置いている)。`base` を `services` から import するため(SAM-P-3)。HTTP への写像は `routers/api_errors.py`。
- 空の `__init__.py` を持つ名前空間は `tests/architecture` が分類する(6 章)。
- 実装には上の一覧にない補助のファイルもある(例: `services/unreadable_log.py`。実装で確認した事実。SAM-F-12)。一覧は設計上の主なファイルで、補助のファイルを禁じない。

### 3.2 既存コードへの変更

| ファイル | 変更 | Admin への影響 |
| --- | --- | --- |
| `main.py` | `BlockingRunner` を 1 つ作って共有。既存の読み取りクライアントに結びつけた Search 用の Reader を作り、`SubAppMount(SEARCH_API_PREFIX, create_search_app(...))` を足す(4.1。クライアントは足さない) | なし(`runner` の作り方だけ変わる) |
| `config.py` | `ApiConfig` に `openapi_enabled: bool` を 1 つ足し、`build_config` で既存の `settings.openapi_enabled` から作る(SAM-P-6。N-1 (c'))。`Settings.openapi_enabled`(116 行)を「Admin API 固有」の区画コメントの下から共通の区画へ付け替える(4.1) | なし(`AdminSettings.openapi_enabled` はそのまま) |
| `common/concurrency.py` | `CATEGORY_SEARCH = "search"` を足し、`DEFAULT_CATEGORY_LIMITS` に 16 で加える(SC 10.1) | なし |
| `infrastructure/opensearch/documents_reader.py`(新) | `OpenSearchDocumentsReader`(`search`・`get`)。`search` は `guarded_read` で包み、`parse_scored_search` で読む。`get` は既存の `reading.fetch_documents` を呼ぶ(4.8) | なし |
| `infrastructure/opensearch/ports.py` | `DocumentsReader` Protocol と `ScoredHit`・`ScoredPage` を足す。`SourcesReader` は変えない(SG3-14) | なし |
| `infrastructure/opensearch/responses.py` | `_score`・`highlight` を持つヒットのパーサ `parse_scored_search` を足す。`_parse_search` の検証部(`timed_out`・`_shards`)を関数に切り出して共用する(挙動は変えない) | なし(既存のテストが変わらず通る) |
| `infrastructure/opensearch/__init__.py` | 新しい名前を export | なし |
| `tests/architecture/*.py`・`tests/contract/test_schema_contract.py`・`tests/fakes/in_memory_readers.py`・`tests/api_config.py`・`tests/common/test_concurrency.py` | 固定値・許可表・期待表・偽物の更新(6・7 章)。`api_config.py` は `make_api_config` に `openapi_enabled`、`test_concurrency.py` は `search` 区分の期待値 | Admin のテストの期待値は変えない |

- **`reading.py`・`failure.py`・`connection.py` は変更しない**(Admin が使う共有コード。Search は `reading.fetch_documents`・`failure.guarded_read` を**そのまま再利用**する。SG3-4・SG3-9)。**Admin のソース(`admin/`)は変えない**。既存の Protocol(`SourcesReader` ほか)・`queries.py`・Admin 用の偽物の署名も変えない。
- OpenAPI の書き出しスクリプト・CI(`apps/web/scripts/`・`.github/`)の変更は N-2 の結論(確定(ゲート3。SG3-16)。口だけ作る)のとおり、変えない(8 章)。

### 3.3 v0.2 で変える実装(`digest` の 1 断片の最大長。SAM-P-18・P-19)

v0.1 の実装(PR #97。現状は SAM-F-12)に対して変えるファイル。**`search` パッケージの中だけ**で、`main.py`・`config.py`・`common`・`infrastructure`・`admin`・`routers`・`app.py` は変えない。テストは 7.6。

| ファイル(`apps/api/src/loreley_api/search/`) | 変更 | 章 |
| --- | --- | --- |
| `base/models.py` | `HighlightMarks`(開始の目印 `start`・終了の目印 `end` の 2 つの `str` を持つ frozen dataclass)を足す | 4.7 |
| `base/constants.py` | `digest` の 1 断片の最大長(S 2.7 の 300 コードポイント)の定数を足す | 4.7 |
| `query/highlight.py` | `highlight_settings()` を `highlight_settings(marks)` にし、`pre_tags` = `[marks.start]`・`post_tags` = `[marks.end]` にする。空のタグの定数 `HIGHLIGHT_TAG` を除く。数値の定数は変えない | 4.6 |
| `query/builder.py` | `build_search_body(criteria)` を `build_search_body(criteria, marks)` にし、`marks` を `highlight_settings` に渡す | 4.6 |
| `derivation/digest.py` | `digest_of(highlight)` を `digest_of(highlight, marks)` にし、各断片を SC 5.4 の規則(1〜6)で最大長以下にする。1 断片の切り出しは同じファイルの関数に分ける | 4.6 |
| `derivation/document_view.py` | `read_search_hit` が `marks` を受け、`digest_of` に渡す(ほかの読み方は変えない) | 4.6 |
| `services/highlight_marks.py`(新) | `new_highlight_marks() -> HighlightMarks`。`secrets.token_hex(8)` で乱数を作り、U+E000・U+E001 を前に付ける(SC 5.2) | 4.5 |
| `services/document_search.py` | コンストラクタで「目印を作る関数」を受ける。`search` は 1 回の呼び出しで目印を 1 回だけ作り、`build_search_body` と `read_search_hit` の両方に同じ目印を渡す | 4.5 |
| `dependencies.py` | `build_search_dependencies` に、目印を作る関数の省略できるキーワード引数を足し(既定は `new_highlight_marks`)、`DocumentSearchService` に渡す | 4.2 |
| `schemas/documents.py` | `digest` の説明文(OpenAPI の `description`)に最大長(1 断片は最大 300 コードポイント)を書く(説明文がなければ足す)。`maxLength`・`max_length` の制約は付けず、OpenAPI のスキーマにも `maxLength` を出さない(確定(SG3-34)。4.4) | 4.4 |

---

## 4. モジュール詳細

### 4.1 エントリ(`main.py`・`config.py`。SAM-P-4・P-6・P-7・P-8。確定(ゲート3。SG3-9・SG3-11))

**`main.build_app` の組み立て**(追加分だけ。Admin の部分は変えない):

```python
runner = BlockingRunner()                              # 1 つだけ作り、Admin と Search に渡す
...
# 読み取りクライアントは既存の `opensearch`(`create_read_connection`)を Admin と共有する。足さない
search_readers = SearchReaders(
    documents=OpenSearchDocumentsReader(opensearch.client, search_index_alias=index_names.search),
    sources=OpenSearchSourcesReader(opensearch.client, sources_index=index_names.sources),
    jobs=OpenSearchJobsReader(opensearch.client, jobs_index=index_names.jobs),
    search_index=OpenSearchSearchIndexReader(opensearch.client, search_index_alias=index_names.search),
)
search_dependencies = build_search_dependencies(runner=runner, readers=search_readers)
create_app(
    routers=[create_health_router()],
    mounts=[
        SubAppMount(ADMIN_API_PREFIX, create_admin_app(...)),
        SubAppMount(SEARCH_API_PREFIX, create_search_app(search_dependencies, openapi_enabled=config.openapi_enabled)),
    ],
    ...
)
```

- `build_app` は外部に接続しない(クライアントは接続せずに作る)。この性質は変えない(`tests/test_main.py` が確認)。
- クライアントを閉じる処理は、外側の lifespan の `closers`(サブアプリ自身の lifespan は動かない。SAA-F-8)。**Search は読み取りクライアントを足さず、既存の `opensearch.close` が `closers` に入っている**ので、`closers` に足すものはない。`test_main.py` に、Search の Reader が組み立てられ、停止時に共有のクライアントが 1 度だけ閉じられる確認を足す(既存の `test_the_admin_api_relays_to_the_configured_crawler_url_and_closes_the_client_on_stop` に倣う。7 章)。
- `build_app` の関数が長くなる(約 60 行 → 約 80 行)。Admin と Search の組み立てを別関数に切り出す案もあるが、MVP では分けない(導出。長さの実害が出たら分ける)。
- **v0.2 で `main.py` は変えない**: 目印を作る関数は `build_search_dependencies` の既定の引数が結ぶので、上の呼び出し(`build_search_dependencies(runner=runner, readers=search_readers)`)はそのまま(4.2。SAM-P-18)。

**`config.py`**(SAM-P-6。N-1 の案 (c')。確定(ゲート3。SG3-11)):

- `search` 専用の設定型は作らない(Search 固有の設定は `openapi_enabled` の 1 つだけで、SC 9.1 のとおり増えない。bool 1 つのための dataclass は SAM-K-3 に照らして過剰)。`ApiConfig` に `openapi_enabled: bool` を足し、`build_config` が **既存の `Settings.openapi_enabled`(`LORELEY_API_OPENAPI_ENABLED`。SAM-F-2)から**詰める。`main` は Search にこの値を、Admin には従来どおり `config.admin.openapi_enabled` を渡す。環境変数・既定・compose は変わらない。
- `config` は `search` を import しない(許可表の `config` の行は変わらず、`admin` と `infrastructure.*` だけ。6 章)。設定型を持つ機能が増えたときに `SearchSettings` を作る(その時点で `config` → `search` の辺を足す)。
- 同じ値が `config.openapi_enabled` と `config.admin.openapi_enabled` に並ぶ(出所は `Settings` の 1 つ)。Admin 側を `config.openapi_enabled` に寄せる整理は Admin の変更になるので、本書ではしない。
- **設定の置き場を `AdminSettings` から移す必要はない**(SC 9.4・I-155)。`Settings` には既に共通の `openapi_enabled` があり、機能ごとの設定型へは `build_config` が詰め替えるため。
- `Settings.openapi_enabled`(`config.py:116`)は「Admin API 固有」の区画コメント(112 行)の下にあるので、**共通の区画へ付け替える**(コメント・項目の位置の移動だけで、名前・既定・挙動は変わらない。SC 9.4)。

### 4.2 `search` 入口(`app.py`・`dependencies.py`。SAM-P-5・P-10・P-18)

**`dependencies.py`**:

- `SearchReaders`(`documents`・`sources`・`jobs`・`search_index` の Protocol 4 つ。`main` が作る)と `SearchDependencies`(`document_search`・`document_fetch`・`source_list` の 3 サービス)の frozen dataclass。`build_search_dependencies(runner, readers)` が組み立てる。
- **時計を受け取らない**: Search の導出は保存された日時(エポックミリ秒・ISO 文字列)の整形だけで、現在時刻を使わない(`stalled` の導出をしない。S 5.2)。Admin の `SystemClock` 相当は要らない(導出)。
- サービスは Reader と `runner` を **コンストラクタで受け取る**(自分で作らない。SC 2.4 の条件 3)。
- **ハイライトの目印を作る関数**(SC 5.2。SAM-P-18。案): `build_search_dependencies(runner, readers, *, <目印を作る関数>=new_highlight_marks)` のように、**省略できるキーワード専用引数**で受け、`DocumentSearchService` に渡す。**引数名は実装時に決める**(既定値の関数 `new_highlight_marks` と同じ名前にすると、関数の中で引数が関数を隠して読みにくいので、別の名前にする。SAM-U-7 (2))。型は「引数なしで `HighlightMarks` を返す呼び出し可能なもの」(`Callable[[], HighlightMarks]`)。既定は `services/highlight_marks.py` の `new_highlight_marks`(乱数を使う本物)。
  - `main` は引数を渡さない(本番は必ず既定の本物になる。`main.py` は変えない)。テストは固定の目印を返す関数を渡す(`tests/search/factories.py` の `make_search_dependencies`。7.2)。
  - 採らなかった案: (a) `main` が作って渡す(時計・Reader と同じ形になるが、`main.py`・`test_main.py` の変更が増え、外部の資源でも設定でもない関数 1 つのために組み立てが長くなる)。(b) サービスの中で直接 `secrets` を呼ぶ(差し替えられず、「同じ目印が本文と `digest` の両方に渡る」ことを固定の値で確かめられない)。(c) 乱数の生成元を Protocol・クラスにする(関数 1 つで足りる。SAM-K-3)。

**`app.py`**(`create_search_app(deps, *, openapi_enabled=False) -> FastAPI`):

- `FastAPI(...)` に `docs_url=None`・`redoc_url=None`・`redirect_slashes=False`・`openapi_url=("/openapi.json" if openapi_enabled else None)` を明示する(AM R10。`test_http_rules.py` が強制)。`servers=[{"url": "/api/search/v1"}]`・`root_path_in_servers=False`(Admin と同じ理由。書き出しと公開で `servers` が食い違わないように固定する)。`generate_unique_id_function` は関数名(`operationId` = ルート関数の名前。A 5.4)。
- `install_common_http` は呼ばない(外側の `create_app` がマウント時に設置する。`SubAppMount` の説明)。
- OpenAPI の調整(`_adjust_openapi` 相当): 422 とそのスキーマ(`HTTPValidationError`・`ValidationError`)を除く。クエリパラメータ `limit`・`offset`・`max_length` を `integer` として表し(実行時は文字列で受けて自分で検査するため、FastAPI の生成は `string` になる)、`source_ids` を文字列の配列として表す(SAM-P-10)。**Admin の同名の関数は import せず、必要な部分(コードで約 50 行。冪等・失敗後の再試行の処理約 13 行を含む)を `search/app.py` に持つ**(R2。Admin を変えない。generic な冪等処理だけを `common/http` に出す案 (a') と比較した。N-3)。複製した処理は Search 自身のテスト(`tests/search/test_openapi.py`。調整が冪等であること・失敗後の再試行で 422 が復活しないこと)で固定する。
- パス: `ADMIN_API_PREFIX` に倣い `SEARCH_API_PREFIX = "/api/search/v1"` を `search/app.py` に置く(`main` と `openapi_export` が使う)。タグは `documents`・`sources`(S 7)。

### 4.3 `search/routers`(SAM-P-3)

- ルーターの役割は **「HTTP の表記」と「応答への写像」だけ**(SC 2.4 の条件 1)。ルート関数は `async def`(R9)。
- `request_input.py`(Admin の同名のファイルに倣う。`Depends` に渡す関数もすべて `async def`):
  - **表記の検査**: 未知のクエリパラメータ(`unknown_field`)、整数の表記(`^-?[0-9]+$` の全体一致でなければ `type`。S 2.4)、`source_ids` の繰り返し(他のパラメータの重複は最後の値)。
  - **値の規則は `criteria` を呼ぶ**(長さ・範囲・形式・`q` の正規化)。ルーターに値の規則を書かない。
  - 検証の順序は S 2.4 のとおり(パス → クエリ → 形式・範囲 → 複数のパラメータにまたがる検査 → OpenSearch)。違反は**すべて集めてから** S 2.4 の並びで 400 にする。並べ替えは `base/violations.py` の純粋関数(`order_violations`)に置く(実装時確認。SAM-U-1)。
- `api_errors.py`: `SearchApiError(ApiError)`・`ErrorCode`(`invalid_request`・`unavailable`・`document_not_found`)と、**ドメインの例外 → 応答**の写像:

| ドメインの例外(`base/errors.py`) | 応答 |
| --- | --- |
| `InvalidCriteriaError`(違反の列を持つ) | 400 `invalid_request`・`details.errors`(S 2.4)。値は載せない |
| `DocumentNotFoundError` | 404 `document_not_found`(`retryable=false`。S 2.5) |
| `SearchUnavailableError` | 503 `unavailable`・`retryable=true`(S 6.2) |
| (上記以外のバグによる想定外の例外) | 捕捉しない → 外側の middleware が 500 `internal_error`(SC 10.6。4.7)。OpenSearch の 400 は `Failed` → `SearchUnavailableError` → 503(確定(ゲート3。SG3-4)) |

  - `message` は固定の英語文で、入力値・ID・例外のメッセージを含めない(A 5.2)。
- `documents.py`: `search_documents`(SEP-01)・`fetch_document`(SEP-02)。`sources.py`: `list_search_sources`(SEP-03)。`operationId` はこの関数名(S 7: 「安定した関数名。名前は SD'」。S と食い違わない)。**Admin のルート関数 `list_documents`・`list_sources` と別の名前にする**(将来 `apps/web` で複数の OpenAPI から型・SDK を生成すると、同名の操作が衝突しうるため。案。ゲート3で個別には問うていない。名前の接頭辞は実装時に調整してよいが、Admin と重ならないこと)。重ならないことは `tests/server/test_search_openapi.py` が両サブアプリの `operationId` を突き合わせて固定する。パス上の `document_id` の形式検査(`^[0-9a-f]{64}$`。大文字は 400。S 2.4)は `Depends` で `criteria` を呼ぶ。
- **ルーターは `services` の返すドメインの型を `schemas` の応答モデルに詰め替える**(SC 2.4 の条件 2)。`derivation`・`infrastructure` を import しない(AM R4 と同じ)。

### 4.4 `search/schemas`(SAM-P-11・P-19)

応答の形(S 3.4・4.2・5.2)を pydantic のモデルにしたもの。`null` 可の項目は S 2.6 の規則どおり(`url`・`path`・`summary`・`source_updated_at`・`score`・`content`・`total_length`・`next_offset`・`description`・`last_crawl.*`・`last_completed_at`)。**S にない項目を足さない**(返さないものは S 3.4・5.2 の一覧)。`schemas` は `base` だけに依存し、`services` から import されない(`services` はドメインの型を返す)。契約テストが S の JSON の例と往復させる(SC 13.2)。

- **`digest` の最大長を応答モデルの制約にせず、OpenAPI にも `maxLength: 300` を出さない**(SAM-P-19。確定(SG3-34)): `digest` は `list[str]` のままで、要素に `max_length`(OpenAPI の `maxLength`)を付けない。最大長を保証するのは `derivation/digest.py`(4.6)で、応答の契約のテスト(SC 13.1。7.6)が固定する。理由: 応答モデルに制約を付けると、切り出しの不具合が応答の検証エラー(500)として現れ、検索全体が失敗する。上限は S 2.7 と、`digest` の説明文(OpenAPI の `description`)で伝える(S 7 章)。
  - 採らない案: 検証はせず、OpenAPI のスキーマにだけ `maxLength` を出す(pydantic の `json_schema_extra` で要素のスキーマに足す)。実行時の 500 は避けられるが、SG3-34 で「OpenAPI に出さない」と確定したので採らない(スキーマと実際の保証の出所が 2 か所になり、`_adjust_openapi` 相当の調整とテストも増える。導出)。

### 4.5 `search/services`(SAM-P-3・P-12・P-18。確定(ゲート3。SG3-12)の境界と、SG3-3 の行の除外)

3 つの操作で、SEP-01〜03 と MCP の 3 Tool に 1 対 1 に対応する(SC 2.4)。**HTTP の枠組みを import しない**。入力は検証済みのドメインの型、出力はドメインの型。

| サービス | 入力 | 出力 | 失敗 | 読み取り(SC 3.4) |
| --- | --- | --- | --- | --- |
| `DocumentSearchService.search` | `SearchCriteria` | `SearchPage`(項目の列・`total`・`limit`・`offset`) | `SearchUnavailableError` | SR-1 |
| `DocumentFetchService.fetch` | `FetchCriteria` | `DocumentContent` | `DocumentNotFoundError`・`SearchUnavailableError` | SR-2 |
| `SourceListService.list_sources` | なし | `SourceSummary` の列(`source_id` の昇順) | `SearchUnavailableError` | SR-3・SR-4・SR-5 |

- **値の規則の呼び出し位置**: 規則そのもの(`criteria`)は純粋関数で、HTTP は `routers/request_input.py` から、MCP はサービスを呼ぶ側(Tool の引数を渡す側)から呼ぶ。サービスは `criteria` を import せず、**検証済みの型**(`base/models.py` の frozen dataclass)を受ける(SC 4.6 の (A)。確定(ゲート3。SG3-13)の具体。SG3-13 の回答の文言は「サービス層の入口(純粋関数)」だが、意味(実装位置は HTTP から独立した `criteria`)は変わらない。文言の明確化であって解釈の変更ではない。ルーター配置 (B) と違うのは、`criteria` が HTTP に依存せず MCP も同じ関数を呼ぶ点)。`SearchCriteria` などは frozen dataclass で、`criteria` の外でも作れてしまう。**「検証済みの型は `criteria` の関数だけが作る」は慣習で守る**(AST 検査の対象外。限界)。呼び忘れは、`routers` のテスト(違反が 400 になること)と、MCP を実装するときのテストで検出する。
- `Result` の扱い: `Ok` なら値、`Failed` なら `SearchUnavailableError`(`retryable` は常に真。SC 10.6)。読み取りは `runner.run(CATEGORY_SEARCH, …)`。サービスが Reader を直接呼ばない(R9)。
- `SourceListService`: **直列**に読む(Admin の EP-01 と同じ。`admin/services/source_catalog.py:97-142`)。① `SourcesReader.list_all()`(引数なし。cron・TTL を含む全項目を読み、応答の組み立てで必要な項目だけを使う。SC 8.4。C-8 (2))→ ② `JobsReader.latest_by_source` → ③ `SearchIndexReader.count_by_source` を `runner.run(CATEGORY_SEARCH, …)` で順に呼び、**最初の `Failed` で打ち切って**全体を `SearchUnavailableError` にする(S 5.3。②③は ① の結果が 0 件なら呼ばない)。`derivation.source_summary` で組み立てる。`connector_type`・`status` が読めない(キーなし・型違い(文字列でない))行は、**その行だけ除外し、ERROR ログを出す**(確定(ゲート3。SG3-3)。SC 8.5。未知の文字列は除外せず返す(案。導出。S 2.3・SAPI-P-45 (c))。ログは `source_id` と項目名だけで、**ログの項目と層(`services`)は 0018 の回答にない設計案**(SAPI-P-45 (d))。ログの出し方は 4.6)。除外した行は応答に出ない。Reader の失敗は従来どおり全体の失敗。**`runner.run_all` は使わない**: 期限(`deadline_seconds`)が必須で、期限切れは `Abandoned` で返る(`common/concurrency.py:55`)ため、「リクエスト全体の期限なし」(SAPI-P-39。HO-77)と衝突しうる。並行化が要る場合は、期限と `Abandoned` の扱いを決めて将来のゲート候補にする(SAM-U-6)。
- `DocumentSearchService`: **目印を作る関数を 1 回呼ぶ** → `query.build_search_body(criteria, marks)` → `documents.search(body)` → `derivation`(`read_search_hit(…, marks=marks)`)でドメインの型へ。**1 回の `search` で目印は 1 回だけ作り、本文の組み立てと `digest` の組み立てに同じ目印を渡す**(SC 5.2。違う目印を渡すと、`digest` に目印が残る)。目印はサービスのインスタンスに保持しない(要求ごとの局所変数。同時の要求の間で共有しない)。**契約で非 null の項目(`source_id`・`index_status`)が読めない(キーなし・型違い)ヒットは、その行だけを除いて `SearchPage` に入れ、除外した件ごとに ERROR ログを出す**(確定(ゲート3。SG3-3)。`index_status` の未知の文字列は除外せず返す(案。導出)。`total` は除外前のヒット数のまま。ログの項目(`document_id`・`source_id`・項目名だけ)と層(`services`)は設計案(SAPI-P-45 (d))。次のページの `offset` は `offset + limit`、続きは `offset + limit < min(total, 10,000)`。S 2.6)。`offset + limit` が上限(S 2.7)を超えるものは `criteria` で 400 にしてあるので、OpenSearch には送らない。**目印・本文(クエリ)・断片をログに出さない**(SC 11.2)。
- **`services/highlight_marks.py`**(SAM-P-18。案): `new_highlight_marks() -> HighlightMarks`。SC 5.2 の形(開始 = U+E000 + 乱数、終了 = U+E001 + 同じ乱数。乱数は `secrets.token_hex(8)`)で、呼ぶたびに新しい目印を返す。**`search` の中で `secrets` を import するのはこのファイルだけ**にする(`random`・`uuid` は使わない)。
  - `services` に置く理由: 乱数は純粋でないので `criteria`・`query`・`derivation` には置けない(R-S2 の検査が `secrets`・`random`・`uuid` の import を違反にする。SAM-F-12)。`base` は定数・型・例外だけの層にしておく。`services` は HTTP に依存しない(R-S1)ので、MCP が同じサービスを使うときも同じ関数が使える。`dependencies.py`(直下)は `search.services` を import できる(6 章の許可表。変更なし)。
  - 採らなかった案: `common` に置く(Search だけが使う。SAM-K-3)。`dependencies.py` に直接書く(目印の形の知識が組み立ての層に入り、単体テストの置き場が `tests/search/test_dependencies.py` に混ざる)。
- `DocumentFetchService`: `documents.get(document_id, fields)` が `Ok(None)` → `DocumentNotFoundError`(存在しない・削除済みを区別しない。S 2.5)。非 null の項目が読めない文書は形の異常として `SearchUnavailableError`(503)にし、ERROR ログを出す(確定(ゲート3。0018 SG3-27(追加確認。推奨どおり))。SAPI-P-45 (b)。ログの項目(`document_id`・`source_id`・項目名だけ)は設計案)。

### 4.6 `search/criteria`・`query`・`derivation`(純粋関数。SAM-P-3・P-13)

- **純粋**: 時計・I/O・乱数・環境変数・pydantic・HTTP の枠組みを使わない(AM R7 と同じ。6 章 R-S2)。時刻は引数で受ける(現状は使わない)。**ハイライトの目印も引数で受ける**(`HighlightMarks`。`base/models.py`)。乱数で目印を作るのは `services/highlight_marks.py` だけ(4.5)。
- **`criteria`**: 値の規則(S 3.1・4.1・2.7 の契約の数値は `base/constants.py`)。`q` の処理は `normalize_keyword` の 1 関数(前後の空白除去 → NFC → 空ならキーワードなし → 256 コードポイントの判定。SC 4.6。確定(ゲート3。SG3-13))(2026-12-21 注: 上限は 100 コードポイントに変わった。S v0.3 の SAPI-K-26)。違反は `FieldViolation` の列を持つ `InvalidCriteriaError` で表す(違反を**すべて**返す。S 2.4)。
- **`query`**: SC 4.10 の 4 つの拡張点をそれぞれ 1 ファイルの定数・関数にする(**インターフェース・抽象クラスは作らない**。SAM-K-3)。

| 拡張点(SC 4.10) | 置き場 | 足し方 |
| --- | --- | --- |
| フィールドと重みの定数表 | `query/fields.py` の `SEARCH_FIELDS` | 行を足す。`max_clause_count` の静的テスト(`len(SEARCH_FIELDS) × 256 + 1 < 1,024`)が再検証を促す(2026-12-21 注: この式は廃止され、SC v0.3 の 4.9 の構造の固定のテストに置き換わった。表の形も SC v0.3 の 4.3 が正) |
| フィルタ句を作る関数の並び | `query/filters.py` の `FILTER_BUILDERS` | 関数を 1 つ足し、`criteria` に値の規則を足す(S 2.3 の予約名) |
| 並び順を決める関数 | `query/sorting.py` の `sort_of` | `sort` パラメータを足すとき、この関数が入力で分岐する。末尾は常に `document_id` |
| ハイライトの設定 | `query/highlight.py` | 数値の定数と、目印を受けて設定の辞書を返す関数 `highlight_settings(marks)`(SC 5.2) |

  - `build_search_body(criteria, marks)` は SC 4.2 の 2 つの形(キーワードあり・なし)を辞書で返す**公開の純粋関数**(評価用スクリプトが同じ関数で本文を作れる。SC 13.8。評価用スクリプトは、任意の目印(例: `HighlightMarks("<em>", "</em>")`)を渡せる)。毎回新しい辞書を返す(定数の辞書を共有して変更されないように)。`marks` は**省略できない引数**にする(既定値を置くと、固定の目印が本番の経路に入りうる)。キーワードの有無を問わず、渡された目印をそのまま `pre_tags`・`post_tags` に入れる(SC 5.3)。
  - `highlight_settings(marks)`: `pre_tags` = `[marks.start]`・`post_tags` = `[marks.end]`。`encoder` は指定しない(SC 5.2)。目印の形(PUA・乱数)は知らない(受けた文字列を入れるだけ)。
- **`derivation`**(`infrastructure` の型を import せず、`str`・`Mapping`・数値などのプリミティブを受ける。`services` が `ScoredHit`・`StoredRecord` を取り出して渡す。Admin の `read_source_row(record_id, source)` と同じ形): `digest_of`(SC 5.4。下の項)、`slice`(SC 6.2。コードポイント単位)、`document_view`(欠落と `null` を同じに扱う。**取得結果は `index_status` と `content` の組み合わせも判定する**: `indexed` で `content` が文字列でなければ形の異常、`extract_failed` は `content` を返さない(`null`)、未知の `index_status` は `content` が文字列なら切り出し・欠落か `null` なら `content=null`・`total_length=null`・文字列でなければ形の異常(S 4.2。SC 7.1。案)。形の異常は、異常を表す値(項目名つき。値は持たない)として返し、`services` が `SearchUnavailableError` にして ERROR ログを出す。`slice` は文字列だけを受けて切り出す(型の判定をしない)。一覧の行で非 null の項目が読めなければ**その行を除外した結果と、除外した行の識別情報(`document_id`・`source_id`・項目名)を返す**(SC 7.1。ログは `services` が `logging` の通常の ERROR 呼び出しで出す。`extra`・`exc_info` を使わない。6 章 7)。SEP-02 の単独の取得は形の異常として `SearchUnavailableError`(ERROR ログ付き。確定(SG3-27)))、`source_summary`(SC 8.1・8.2 (a)。**Admin の `admin/derivation` と同じ定義を、Search 内に持つ**。約 30〜40 行の重複。契約テストで固定する。SC 8.3)。
  - **`digest.py`**(SC 5.4。SAA-P-15・P-35): `digest_of(highlight, marks)` は、`highlight.content` の断片の列と目印を受け、各断片を SC 5.4 の規則(1〜6)で 1 つの文字列にして、**並びと件数を変えずに**タプルで返す。欠落・読めない値の `[]` は、読み取りの層(`infrastructure` のパーサ)が空の列にして渡す(現状と同じ)。
    - 1 断片の切り出しは、同じファイルの**別の純粋関数**(断片・目印・最大長を受けて文字列を返す。名前は実装時に決める)に分け、単体テストが SC 5.4 の分岐を直接確かめられるようにする。最大長は `base/constants.py` の定数(4.7)を既定にする。
    - 規則そのもの(窓の位置・端での寄せ方・当たりが長いとき・コードポイント単位)は SC 5.4 が正本で、本書は再掲しない。`slice.py`(SEP-02 の範囲の切り出し)とは入力も規則も違うので、関数を共用しない(導出)。
    - `document_view.read_search_hit` は `marks` を受けて `digest_of` に渡すだけで、目印の中身を見ない。
  - `source_summary.py` の対象: `last_completed_at`(`finished_at` の最大のエポックミリ秒 → UTC ミリ秒の文字列。`common/timestamps.format_instant` を使う)、`last_crawl`(保存値の `status`・`started_at`・`finished_at`)、読めない値の扱い。

### 4.7 `search/base`(SAM-P-14・P-19)

- `constants.py`: S 2.7 の契約の数値(`limit` の既定・上限、`offset + limit` の上限、`q` の最大長、`source_ids` の最大数、`max_length` の既定・上限、**`digest` の 1 断片の最大長**。定数名は実装時に決める。**値は S 2.7 が正本**で、本書は再掲しない)と、`source_id`・`document_id` の正規表現(S 2.4)。定数と S 2.7 の一致は契約テストが固定する(SC 13.2。7.3)。**設定の仮値**(重み・ハイライト・同時実行の上限)は `base` に置かず、使う側(`query/fields.py`・`query/highlight.py`・`common/concurrency.py`)に置く(SC 9.3)。`digest` の最大長は S 2.7 で「契約(上限)」の行なので、ハイライトの仮値(`fragment_size` ほか。`query/highlight.py`)とは分けて `base` に置く(SAM-P-19。置き場は案。契約の上限として扱うことは確定(SG3-32。S 2.7))。
- `models.py`: ドメインの型(frozen dataclass。pydantic を使わない)。応答モデル(`schemas`)とは別(SC 2.4 の条件 2)。**`HighlightMarks`**(`start`・`end` の 2 つの `str`。SAM-P-18)もここに置く: `query`・`derivation`・`services`・直下の `dependencies.py` のすべてが `base` を import でき(6 章の許可表)、`query` と `derivation` が互いを import せずに同じ型を使える。型は検証をしない(空文字・同じ値でも作れてしまう)が、**空文字の `start`・`end` は想定しない**: `new_highlight_marks` は必ず非空で互いに違う 2 つの文字列を返し、`digest_of`(1 断片の切り出し。SC 5.4)は目印が非空であることを前提にする(空文字だと、目印を除く・位置を探す処理が意味を持たない)。本番の値は `new_highlight_marks` だけが作る。評価用スクリプト・テストは任意の値を渡せるが、非空で互いに違う値を渡す(呼ぶ側の責任。検査を足さないのは SAM-K-3)。
- `violations.py`: `Reason`(`type`・`format`・`range`・`unknown_field`。S 2.4)・`FieldViolation(field, reason)`(**値を持たない**。A 5.2)。
- `errors.py`: `InvalidCriteriaError`・`DocumentNotFoundError`・`SearchUnavailableError`(いずれも `common.http` を使わない)。メッセージに入力値を含めない。

### 4.8 `infrastructure/opensearch` への追加(SAM-P-9。確定(ゲート3。SG3-4・SG3-9))

- **`OpenSearchDocumentsReader`**(`documents_reader.py`。`READER_FILES` に登録): Protocol `DocumentsReader` の公開メソッドは `search(body)`・`get(document_id, fields)` の 2 つ。名前に書き込みを表す語(`WRITE_VERBS`)を含めない。
  - `search(body)`: `ReadOnlyOpenSearch.search(index=<エイリアス>, body=body)` を既存の **`guarded_read`** で包み(400 を含む例外は `failed_from_exception` が `Failed` にし、`error_type` と操作名だけを ERROR でログに出す)、応答を新設の `parse_scored_search`(`responses.py`)で検証・変換する(`timed_out`・`_shards.failed`・`hits.total` が `relation: eq`)→ `ScoredPage(total, hits)`(`ScoredHit` = `document_id`・`source`・`score`(数値または `None`)・`highlight`(`content` の文字列の配列))。**`sort` の値は読まない**(S 3.4。応答に出さない)。既存の `search_page`・`parse_counted_search` は `_score`・`highlight` を捨てるので、そのままは使えない(SAA-F-2)。
  - `get(document_id, fields)`: **既存の `reading.fetch_documents` を再利用する**(確定(ゲート3。SG3-4)。実コードで確認: `fetch_documents(readonly, *, index, ids, target, operation, source_includes, include_source, expected_record_type)` が `readonly.mget` と `parse_mget` を呼び、内側の `except Exception` が 400 を含む例外を `failed_from_exception` で `Failed` にする)。`index=<エイリアス>`・`ids=(document_id,)`・`target="search_index"`・`operation=…`・`source_includes=fields` を渡し(`source_excludes` は使わない。`ReadOnlyOpenSearch` は変えない。SC 3.2。確定(ゲート3。SG3-15))、戻りの辞書からその ID の結果を返す(`found=false` は `Ok(None)`、文書ごとの `error`・形の異常・`mget` 全体の失敗は `Failed`)。`reading.py` は変更しない。
  - **本文(クエリ)は `search` が組み立てて渡す**。Reader はクエリの意味を知らない(SC 3.5。実行・検証・失敗の分類だけ)。**v0.2 でも Reader は変えない**: `ScoredHit.highlight` は目印のついた断片のまま返し、目印を除いて切り出すのは `derivation`(4.6)。
- **400 の扱い**(SC 10.6。SAM-P-9。確定(ゲート3。SG3-4)): **特別な扱いはしない**。400 は他の読み取りの失敗と同じ `Failed` → `SearchUnavailableError` → 503 `unavailable`(`retryable=true`)。`failure.py` は変えず、`QueryRejectedError`・`guarded_search` は作らない(400 を含め 503 に統一するため)。400 の異常は、既存の `failed_from_exception` が ERROR ログに `error_type` と操作名だけを出して知らせる。入力検証(`q` の上限・`offset + limit`)で防ぐ。SEP-03 の既存 3 Reader も同じ挙動で、適用範囲の区別はない。
- **クライアントの生成は足さない**(確定(ゲート3。SG3-9)): Search の Reader は `main` が作る既存の読み取りクライアント(`create_read_connection`。`retry_on_status` に 429 を含む・プール 16・タイムアウト 10 秒・最大再試行 2 回)に結びつける。**429 は A 5.6 のとおり 2 回再試行される**(SG3-5)。`create_search_connection`・専用プール・`SEARCH_RETRY_ON_STATUS`・`SEARCH_POOL_MAXSIZE` は作らない。

### 4.9 `common`(SAM-P-7)

`common/concurrency.py` に `CATEGORY_SEARCH = "search"` を足し、`DEFAULT_CATEGORY_LIMITS` に 16 で加える(SC 10.1。確定(ゲート3。SG3-9)。値 16 は仮値のまま。SAPI-P-38)。区分の上限の合計は 32 → 48(SC I-156)。`BlockingRunner` の既存の振る舞い(未知の区分は `ValueError`)は変えない。`tests/common/test_concurrency.py` の期待値(`DEFAULT_CATEGORY_LIMITS`)を更新する。**`common` のそのほかは変えない**(`common.http`・`results`・`timestamps` を再利用)。

---

## 5. 主要シナリオ別の呼び出しの流れ

### 5.1 SEP-01 検索(`GET /documents?q=…`)

```mermaid
sequenceDiagram
    participant C as クライアント
    participant MW as 外側(middleware)
    participant R as routers.documents
    participant RI as routers.request_input
    participant CR as criteria
    participant S as DocumentSearchService
    participant HM as 目印を作る関数(services.highlight_marks)
    participant Q as query.builder
    participant RN as BlockingRunner
    participant D as OpenSearchDocumentsReader
    participant DV as derivation
    C->>MW: GET /api/search/v1/documents?q=...
    MW->>R: ルート
    R->>RI: Depends(表記の検査)
    RI->>CR: read_search_criteria(q, source_ids, limit, offset)
    CR-->>RI: SearchCriteria(違反なら InvalidCriteriaError)
    R->>S: search(criteria)
    S->>HM: new_highlight_marks()(要求ごとに 1 回)
    HM-->>S: marks(HighlightMarks)
    S->>Q: build_search_body(criteria, marks)
    Q-->>S: 本文(dict。pre_tags・post_tags は marks)
    S->>RN: run(search, D.search, body)
    RN->>D: search(body)
    D-->>RN: Ok(ScoredPage。highlight は目印つき) / Failed
    RN-->>S: 結果
    S->>DV: ヒット・marks → SearchPage(digest は目印を除いて最大長に切り出す・null の規則。非 null の項目が読めない行は除外して ERROR ログ)
    S-->>R: SearchPage
    R-->>C: 200(schemas に詰め替え)
```

- **正常**: 200。`total` は `track_total_hits: true`(SC 4.9)。`digest` の各断片は S 2.7 の最大長以下で、目印を含まない(SC 5.4)。
- **入力の違反**: `request_input` が違反をすべて集め、`InvalidCriteriaError` → 400 `invalid_request`(`details.errors`。値なし)。**OpenSearch には送らない**(目印も作らない)。
- **OpenSearch の失敗**(429・5xx・タイムアウト・接続エラー・部分的な失敗・形の異常・**400**): `Failed` → `SearchUnavailableError` → 503 `unavailable`・`retryable=true`。429 は A 5.6 のとおり 2 回再試行した後(共有の読み取りクライアント。SC 10.3。再試行は同じ本文を送るので、目印は同じ)。400 も同じ 503 で、ERROR ログ(`error_type` と操作名だけ)で知らせる(SC 10.6。確定(ゲート3。SG3-4))。
- **契約で非 null の項目が読めない(キーなし・型違い)行**: その行だけ除外し、ERROR ログ(`document_id`・`source_id`・項目名だけ。項目と層は設計案)を出す。200 で返り、`total` は除外前のまま(SC 7.1。確定(ゲート3。SG3-3))。未知の `index_status` の文字列は返す(案)。
- **想定外の例外**: 外側の middleware が 500 にして吸収する(A 5.5)。

### 5.2 SEP-02 取得(`GET /documents/{document_id}`)

流れは 5.1 と同じ形で、`routers.documents.get_document` → `Depends`(`document_id` の形式検査 + `offset`・`max_length` の表記と値の規則)→ `DocumentFetchService.fetch` → `documents.get(document_id, FETCH_SOURCE_INCLUDES)`(`reading.fetch_documents` = `mget`)→ `derivation.slice`(コードポイント単位の切り出し・`next_offset`)。

- **存在しない・削除済み**: `Ok(None)` → `DocumentNotFoundError` → 404 `document_not_found`。
- **`document_id` の形式違反**(大文字・長さ・文字種): 400 `invalid_request`(`field=document_id`・`reason=format`)。404 にしない。
- **範囲外の `offset`**: 200・`content` が空・`next_offset=null`(S 4.2。SC 6.2)。
- **OpenSearch の失敗**: 503。**`mget` の文書ごとの `error`**: 503(部分結果にしない)。

### 5.3 SEP-03 データソース一覧(`GET /sources`)

```mermaid
sequenceDiagram
    participant R as routers.sources
    participant S as SourceListService
    participant RN as BlockingRunner
    participant SR as SourcesReader
    participant JR as JobsReader
    participant IR as SearchIndexReader
    participant DV as derivation.source_summary
    R->>S: list_sources()
    S->>RN: run(search, SR.list_all)
    RN-->>S: Ok(レコードの列) / Failed
    Note over S: 0 件なら [] を返して終わる
    S->>RN: run(search, JR.latest_by_source, source_ids)
    RN-->>S: Ok(最新ジョブの要約) / Failed(なら打ち切って全体を失敗)
    S->>RN: run(search, IR.count_by_source, source_ids)
    RN-->>S: Ok(件数) / Failed(なら打ち切って全体を失敗)
    S->>DV: 行・最新ジョブ・件数 → SourceSummary の列
    S-->>R: 列(source_id の昇順)
    R-->>R: schemas に詰め替えて 200
```

- **どれか 1 つが `Failed`**(最初の失敗で打ち切る。直列) → `SearchUnavailableError` → 503(部分結果にしない。S 5.3。Admin は行ごとに `null` + `unavailable` だが、Search は返さない)。
- **データソースが 10,000 件超**: 既存の Reader が `Failed`(上限超過)→ 503(S 5.3)。
- **`connector_type`・`status` が読めない(キーなし・型違い)行**: その行だけ除外し、ERROR ログ(`source_id`・項目名だけ。項目と層は設計案)を出す(確定(ゲート3。SG3-3)。SC 8.5)。未知の文字列は返す(案)。`total` がないので、除外した行はクライアントには分からない。
- **`schedule_cron`・TTL を返さない**: 応答モデル(`schemas/sources.py`)に項目がない(必須)+ **応答のキーの集合を単体テストで固定**する(S 5.2 の項目だけであること)。cron・TTL は `list_all` の結果として api のメモリには載るが、応答・ログ・エラーには出さない(SC 8.4。確定(ゲート3。SG3-14))。

---

## 6. 依存ルール

層・依存のルール(R-S1〜R-S5)、HTTP 非依存の検査、Admin との独立、検査の更新点に分ける。AM の R1〜R12 は**そのまま適用**(`search` を機能パッケージとして加える)。本書が足すのは次の表。すべて導出で、区分は案(SAM-P-15)。

| # | ルール | 根拠 | 検査 |
| --- | --- | --- | --- |
| R-S1 | **HTTP 非依存の 5 モジュール**: `search.base`・`search.criteria`・`search.query`・`search.derivation`・`search.services` は `fastapi`・`starlette`・`common.http` を import しない | SC 2.3・2.4(MCP が同じサービスを使える境界) | import(AST。`common.http` は `infrastructure` と同じ特別扱い) |
| R-S2 | **`criteria`・`query`・`derivation` は純粋**: 時計・I/O・乱数・環境変数・pydantic を使わない(`unicodedata`・`re`・`dataclasses` は可) | AM R7 と同じ | import(`test_derivation_purity_rules.py` の対象ディレクトリを足す) |
| R-S3 | **`search` の内部は一方向**(下の許可表)。**`routers` は `infrastructure`・`derivation`・`query` を import しない** | AM R4 と同じ | import(許可表) |
| R-S4 | **`search` は `admin` を import せず、`admin` も `search` を import しない** | 0000 §4。A 7 章。SAM-K-2 | import(許可表に行がなければ違反。R2) |
| R-S5 | **Search の Reader のファイルは読み取り専用の検査の対象**(`READER_FILES` に登録)。`ReadOnlyOpenSearch` の公開メソッドは 7 つのまま | SC 3.2・3.5。SAM-P-9 | AST |

**許可表(追加・変更分)**。表にない import・分類できないファイル・循環は違反(自分自身と `common` は常に許可)。

| モジュール | import してよい |
| --- | --- |
| `main` | (既存)+ `search`(入口)。`config` の行は変更なし(`search` を import しない。N-1) |
| `search`(直下: `app.py`・`dependencies.py`・`openapi_export.py`) | `search.routers`・`search.services`・`search.schemas`・`search.base`・`infrastructure.*`(Protocol と型だけ) |
| `search.routers` | `search.services`・`search.schemas`・`search.criteria`・`search.base` |
| `search.services` | `search.query`・`search.derivation`・`search.base`・`infrastructure.*`(Protocol と型だけ) |
| `search.criteria`・`search.query`・`search.derivation`・`search.schemas` | `search.base` |
| `search.base` | なし(`common` だけ) |
| `health`・`server`・`admin`・`infrastructure.*`・`common` | 変更なし(`admin` の行に `search` を足さない) |

**自動検査の更新点**(SC 13.9。いずれも `apps/api/tests/`。行番号は 2026-12-06 時点で、10.1 の SAM-F-5):

1. `architecture/dependency_rules.py`:
   - `FEATURE_PACKAGES` に `"search"` を足す(27 行)。
   - `search` の内部モジュールを分類する定数(`SEARCH_SUBMODULES`・`SEARCH_DIRECT_FILES`。`ADMIN_SUBMODULES`・`ADMIN_DIRECT_FILES` に倣う。40〜54 行)と、`module_of` の分岐(`_admin_module_of` に倣う関数。206 行〜)を足す。`__init__.py` だけの名前空間は既存の扱い。
   - `build_allowed` に上の許可表の行を足し(111 行〜)、`main` の行に `search` を加える(`config` の行は変えない)。
   - `_check_internal_import` の「`infrastructure` は `common.http` を import しない」の特別扱い(R12。337〜)を、R-S1 の 5 モジュールにも適用する。`LIBRARIES_FORBIDDEN_IN_INFRASTRUCTURE`(108 行)と同じ形の `fastapi`・`starlette` の検査も、R-S1 の 5 モジュールに適用する(`_check_external_name`。398〜)。
2. `architecture/test_dependency_rules.py`:
   - `test_health_and_admin_are_feature_packages`(71 行)に `search` を足す。
   - `test_only_main_and_config_may_import_the_feature_packages`(96 行)は、`importers` を `main` と `config` に固定している。`config` は `admin` だけを import する(104 行)ままなので、**変更なし**(N-1 は (c') で確定(ゲート3。SG3-11)したので、更新は要らない)。ただし `main` が `search` を import できることは、`test_the_allowed_table_is_fixed` の更新で確認する。
   - `test_the_allowed_table_is_fixed`(107 行)の期待値を更新する(全辺)。
   - `search` の分類・R-S1・R-S4 の合成ソースのテスト(`admin` ↔ `search` の import が違反になること、`search.services` が `common.http` を import すると違反になること)を足す。
3. `architecture/test_read_only_rules.py`: `READER_FILES`(116 行)に `"documents_reader.py": ("OpenSearchDocumentsReader", "DocumentsReader")` を足す。`WRITE_VERBS`(72 行)は変えない(`search`・`get` は含まれない)。「全 Reader ファイルが登録されている」検査(325 行)が漏れを検出する。
4. `architecture/test_http_rules.py`: `test_every_fastapi_call_states_the_http_defaults_explicitly`(330 行)の期待ファイルに `search/app.py` を足す。ルート関数・`Depends` の `async def` の検査は、`search` が自動的に対象になることを確認する(`routers/request_input.py` の `Depends` を空振り防止の確認に足す)。
5. `architecture/test_derivation_purity_rules.py`: 対象を `admin/derivation` だけから、`admin/derivation`・`search/criteria`・`search/query`・`search/derivation` の 4 ディレクトリに広げる。**検査のキーを相対パスにする**ことが必須の変更:
   - 現状の `derivation_sources()`(109 行)は `{path.name: ソース}` の辞書で、`admin/derivation/source_summary.py` と `search/derivation/source_summary.py`、および各ディレクトリの `__init__.py` が**同名で衝突し、片方が検査から静かに外れる**(辞書に 1 つしか残らない)。キーを `admin/derivation/source_summary.py` のような**パッケージルートからの相対パス**にする。
   - `test_actual_derivation_sources_are_pure`(136 行)が `purity_violations(source, f"admin/derivation/{name}")` と相対 import の解決用のパスを固定で組み立てているので、キー(相対パス)をそのまま渡す。`SYNTHETIC_PATH`(23 行。合成ソースのテスト用)は変えない。
   - `test_the_derivation_files_are_found`(119 行)の期待は、Admin のファイル名の集合(10 件)を `admin/derivation/` を付けた相対パスの集合に直す。**Admin の件数・対象のファイルは変えない**(名前の表記が変わるだけ)。Search のファイル(`search/derivation/{digest,document_view,slice,source_summary}.py` ほか)の集合も足す。名前の衝突が起きないこと(キーの数 = ファイルの数)を確かめる検査を足す。
6. `contract/test_schema_contract.py`(SC 13.2。**既存の検査を Search の本文に流用できない点**を踏まえる):
   - `EXPECTED_FIELD_TYPES["search-index"]`(26 行)に `title`・`summary`・`content`(`text`)と `source_updated_at`(`date`)を足す。`test_the_fields_used_by_the_queries_are_mapped_with_the_expected_types`(型の照合)が、実際のマッピング(`infra/opensearch/schema/search-index.json`)と突き合わせる。`index_options: offsets`(`highlight` の対象)の検査は既存にない**新しい検査**として足す。
   - Search の本文は **`bodies_by_index()`(61 行)に足さず**、別の関数(`search_bodies()`。`build_search_body` をキーワードあり・なし・`source_ids` あり・なしで呼ぶ)に置く。`bodies_by_index()` は Admin 用の不変条件(`test_no_query_reads_the_body_text_or_the_summary`: `content`・`summary` を読まない)の対象で、そこに Search の本文を混ぜると、その検査が弱まる(または落ちる)ため。
   - 既存の `collect_field_usages`(107 行)は、`sort` の項目名を**無条件にマッピングの項目として**集める。Search の `sort` は `_score`(マッピングにない擬似項目)を含むので、そのまま使うと `mapped_type(index, "_score")` が `None` で落ちる。**`_score` を許可リスト(`SORT_PSEUDO_FIELDS = {"_score"}`)として集計から除く**(Admin の本文は `_score` を使わないので、既存の期待値は変わらない)。
   - 既存の `_collect` は `multi_match.fields`・`highlight.fields` を集めない。`fields` の各要素は `title^3` のように**重みの接尾辞 `^<数値>`** を持つので、**`^` 以降を除いた項目名**を `text` 型として照合する関数を足す。`highlight.fields` は辞書のキーが項目名(`index_options: offsets` も確認する)。`terms` の `source_id` は既存の `filter` の集計(`keyword`)で足りる。
   - `_source.excludes`(`content`)の項目名は、既存の `test_the_source_fields_the_queries_read_are_mapped_in_a_strict_index` と同じ方法で「マッピングにあること」を確認する(Search の本文用に同じ検査を足す)。

7. `common/test_logging_calls.py`(ログ呼び出しの AST 検査): `source_trees()` が `SOURCE_ROOT.rglob("*.py")` で `src/loreley_api` 配下の**全ファイルを走査する**ので、`search` の追加で自動的に対象になる(**変更不要**。実ファイルで確認)。`search` はログに `extra`・`stack_info`・`exc_info`・`.exception(...)` を使わない(AM R11 と同じ)。行を除外するときの ERROR ログ(`services`)も同じ制約を守る(値・クエリを出さない。項目名と ID だけ)。`failure.py` は変えないので、既存のログの制約のまま。
8. 変更が要らないもの(確認済み): `architecture/test_http_rules.py` の `Depends`・ルート関数の `async def` の検査(`search` を自動的に走査。上の 4 は期待ファイルの追加だけ)、`server/test_mounts.py`・`server/test_app.py`(ダミー機能を使い、Admin に依存しない)。

- **限界**: AST の検査は動的な import・動的な呼び出しを検出できない(AM の限界と同じ)。「検証済みの型は `criteria` の関数だけが作る」(4.5)は機械検査しない。
- **v0.2(`digest` の最大長)で、R-S1〜R-S5・許可表・自動検査は変えない**(導出。実装で確認した事実は SAM-F-12):
  - **R-S2**: 目印を乱数で作る `services/highlight_marks.py` は `services` にあり、R-S2 の対象(`criteria`・`query`・`derivation`)の外。`query/highlight.py`・`query/builder.py`・`derivation/digest.py`・`derivation/document_view.py` は目印を引数で受けるだけで、`secrets`・`random`・`uuid` を import しない。既存の検査(`test_derivation_purity_rules.py` の `FORBIDDEN_MODULES`)が、これらのファイルに乱数の import が入ったときに違反にする。純粋な 3 ディレクトリにファイルを足さないので、`test_the_derivation_files_are_found` の期待も変わらない。
  - **R-S1**: `services/highlight_marks.py` は標準ライブラリの `secrets` と `search.base` だけを import する(HTTP の枠組みを使わない)。
  - **R-S3・許可表**: 新しい import は `query` → `base`・`derivation` → `base`・`services` → `base`・直下(`dependencies.py`)→ `services`・`base` で、どれも既存の許可表にある。`test_the_allowed_table_is_fixed` の期待値は変わらない。
  - **R-S5**: Reader・`ReadOnlyOpenSearch` は変えない(4.8)。
  - 「`search` の中で `secrets` を import するのは `services/highlight_marks.py` だけ」(4.5)を固定する**新しい検査は足さない**(案。純粋な層は既存の R-S2 の検査が守り、`services`・`routers` で乱数を使うことを禁じる要件はないため)。

---

## 7. テスト構成

### 7.1 ディレクトリ(`apps/api/tests/`。追加分)

```
tests/
├── search/                                # 新設。src の構成に合わせる
│   ├── conftest.py
│   ├── factories.py                       # make_search_dependencies(偽物の Reader を結びつけた SearchDependencies。固定の目印を返す関数を渡せる)・文書の記録の作成
│   ├── test_app.py                        # サブアプリの組み立て・共通ハンドラ・404/405・Cache-Control
│   ├── test_openapi.py                    # OpenAPI の構造(operationId・タグ・integer 型・422 なし)・N-2 の結論による書き出しのテスト
│   ├── base/                              # constants(S 2.7 との一致。digest の最大長を含む)・violations・errors
│   ├── criteria/                          # q の正規化・値の規則・全違反の列挙
│   ├── query/                             # 本文が辞書として一致・フィールド表・max_clause_count の静的検査・pre_tags/post_tags が渡した目印であること
│   ├── derivation/                        # digest(目印の除去・最大長の切り出しの各分岐)・切り出し・文書の読み方(`index_status` と `content` の組み合わせの判定を含む)・SEP-03 の導出
│   ├── services/                          # 3 サービス(偽物の Reader で)・失敗の写像・形の異常(SEP-02 の `content`・非 null の項目)が 503 + ERROR ログになること・目印の生成(highlight_marks)と、検索 1 回で同じ目印が本文と digest に渡ること
│   └── routers/                           # 各 EP の入出力・400 の並び・404・503・S の JSON の例との往復・digest の各断片が最大長以下で目印を含まないこと
├── contract/
│   ├── test_schema_contract.py            # 既存(6 章 6)
│   └── test_search_admin_consistency.py   # 新設: 同じデータで Admin の EP-01 と Search の SEP-03 を比べる(SC 8.3)
├── infrastructure/opensearch/
│   ├── test_documents_reader.py           # 新設: 検索・取得(`fetch_documents` の再利用)・応答の検証・400 → `Failed`・429 の再試行(2 回)
│   ├── test_responses.py                  # 既存 + 追加分(`parse_scored_search`)。`test_connection.py`・`test_failure.py`・`test_sources_reader.py`・`test_queries.py` は変更なし
├── server/
│   ├── test_search_openapi.py             # 新設: 外側のアプリ + 両サブアプリ(OpenAPI の分離・同時応答。SC 13.4)
│   ├── test_mounts.py / test_app.py       # 既存(変更なし。Search を足す変更はしない)
│   └── test_blocking_isolation.py         # 既存 + search 区分が飽和しても /healthz と Admin が応答する(SC 13.4)
├── common/test_concurrency.py             # 既存の期待値を更新(search 区分 16)
├── fakes/in_memory_readers.py             # 既存 + DocumentsReader の偽物(`InMemoryReaders.documents`・`OPERATIONS`)
├── test_main.py / test_config.py          # 既存 + Search の組み立て・共有クライアントが 1 度だけ閉じられること・openapi_enabled
└── api_config.py                          # make_api_config に search を足す
```

結合テスト(実 OpenSearch)は `tests/integration/api/`(リポジトリ直下)に Search のシナリオを足す(確定(ゲート3。SG3-19)。合成文書の直接投入 + スモーク 1 本。SC 13.3)。**ポート・排他ロック・compose は既存を共有**し、結合テスト同士は同時に実行できない。

### 7.2 偽物の方針(SAM-P-16)

- **偽物は既存を拡張する**(`tests/fakes/`)。`in_memory_readers.py` に `DocumentsReader` の偽物(`InMemoryReaders.documents`・操作名 `OPERATIONS` への追加)を足し(検索は「全文検索」をしない。台本どおりの `ScoredPage` を返すか、登録した記録からヒットを作る)、Protocol 適合のテスト(`test_in_memory_readers_protocols.py`。Protocol の網羅・メソッド名と引数の一致を検査)に加える。
- 生の OpenSearch クライアントの偽物(`fake_opensearch_client.py`・台本つき)は、`OpenSearchDocumentsReader` の単体テストで使う。**429 のとき呼び出しが 3 回(最初 + 再試行 2 回)になる**ことは、ローカルの HTTP スタブ(`local_http_server.py`)に本物の opensearch-py を通して数える(SC 13.1。確定(ゲート3。SG3-5))。
- サービスのテストは `InlineRunner`(`fakes/inline_runner.py`)を使う。時計は使わない(4.2)。
- **目印の偽物は「固定の `HighlightMarks` を返す関数」**(クラス・Protocol を作らない)。`make_search_dependencies` と `DocumentSearchService` のテストがこの関数を渡し、台本の `ScoredPage` の断片には**同じ固定の目印**を埋めておく(当たりの位置を台本で決められる)。固定の目印は本番の形と同じ形(U+E000・U+E001 + 16 桁の 16 進)にする。偽物の `DocumentsReader` が本文(`body`)の `pre_tags`・`post_tags` を読んで断片に目印を付ける作りにするか、台本だけで済ませるかは実装時に決める(SAM-U-7)。本物の乱数(`new_highlight_marks`)を使うのは、その関数自身の単体テストと、既定の結線を確かめる `tests/search/test_dependencies.py` と、結合テストだけ。

### 7.3 SC 13 章の観点と配置の対応(SAM-P-16)

| SC の観点 | 配置 |
| --- | --- |
| 13.1 クエリ・`q`・ハイライトの目印・`digest`(1 断片の切り出し)・切り出し・文書の読み方(SEP-02 の `index_status` と `content` の組み合わせの判定は `derivation` の `document_view` の単体テスト。形の異常が 503 + ERROR ログ(値・本文を含まない)になることは `services` の `document_fetch` のテスト)・SEP-03・失敗の写像・サービスの境界・応答の契約(`digest` の最大長) | `tests/search/{query,criteria,derivation,services,routers}`・`infrastructure/opensearch/test_documents_reader.py`・`architecture`(R-S1) |
| 13.2 契約(S の JSON の例・フィールドの型・`max_clause_count`・数値の一致・SEP-03 と Admin) | `tests/search/routers`(例の往復)・`contract/test_schema_contract.py`・`tests/search/query`・`tests/search/base`・`contract/test_search_admin_consistency.py` |
| 13.3 結合 | `tests/integration/api/` |
| 13.4 Admin との共存 | `tests/server/test_search_openapi.py`・`test_blocking_isolation.py` |
| 13.5 異常系・13.6 長文・13.7 `q` | `tests/search/{services,routers,criteria}`(異常系・`q`)。長文は結合テスト(`digest` の最大長の分岐そのものは `tests/search/derivation` の単体テスト) |
| 13.9 アーキテクチャ | `tests/architecture`(6 章) |

### 7.4 配置の規則

- `tests/search/` は `src/loreley_api/search/` と同じ構成にする。Admin のテストを `tests/search/` に移さない(Admin のテストは変えない)。
- `search` のテストは `admin` を import しない(Admin との比較は `contract/test_search_admin_consistency.py` だけが両方を import する。`tests/` は許可表の対象外)。
- 結合テスト・実 OpenSearch・Docker を要するテストは、通常の `pytest` に含めない(既存の `tests/integration/` の流儀)。

### 7.5 結合テストと CI の扱い(実装時確認。SAM-U-5)

結合テスト(確定(ゲート3。SG3-19)。SC 13.3)を既存の `tests/integration/api/` に足すときの確認事項。いずれも実装時に決め、決めたら本書の更新ではなく結合テストの README に書く。

- **CI への影響**: `.github/scripts/ci_changes.py` の規則で、`apps/api/` の変更は `it_components={"api"}` を動かす(116〜121 行)。Search のシナリオを足すと、この API の結合テストのジョブの実行時間・使うメモリが増える。
- **実行順**: 既存のファイルは `test_01`〜`test_90`(`test_90_component_failures.py` は他のコンテナを停止する障害系)。Search のファイルを置く番号(障害系の前か後か)と、Search 自身の障害系(OpenSearch の停止。SC 13.3)をどこに置くかを決める。
- **命名**: 既存のシナリオ ID は `AIT-nn`(ファイル冒頭の docstring。テスト関数名には含まれない)。Search のシナリオ ID の接頭辞とファイル名(`test_NN_*.py`)は、既存の規則に合わせて決める。
- **結果の記録先**: 既存は `docs/v0.x/test-results/admin-api-integration.md`(実行結果・観測値。README には書かない規則)。Search の結果を同じ文書に足すか別文書にするかを決める。
- **5 MiB 級の文書・429 の観察(SC 13.6)を CI に載せるか**: CI のメモリ・時間の制約と、後続の Admin の結合テストを不安定にしないか(429・メモリの圧迫が同じ OpenSearch に残る)を確認する。載せない場合は、手元の実行で観察して記録する。

### 7.6 v0.2 で変えるテスト(`digest` の 1 断片の最大長。SC 13.1・13.3・13.6)

v0.1 の実装のテスト(実ファイルで確認した現状は SAM-F-12)に対する変更。観点の正本は SC 13 章で、ここは置き場と、変える・足すの区別だけを書く。テスト関数の名前・分け方は実装時に決める。

| テスト(`apps/api/tests/`。結合は リポジトリ直下の `tests/integration/api/`) | 変更 |
| --- | --- |
| `search/query/test_highlight.py` | **変える**: `highlight_settings(marks)` の期待。「タグが空」の確認を、「`pre_tags`・`post_tags` が渡した目印そのもの」に置き換える。数値・`encoder` を指定しないこと・対象フィールド・毎回新しい辞書であることは維持 |
| `search/query/test_builder.py` | **変える**: `build_search_body(criteria, marks)`。SC 4.2 の 2 つの形(キーワードあり・なし)の辞書の一致を、渡した目印で確かめる |
| `search/derivation/test_digest.py` | **変える・足す**: 「長い断片を切らない」の確認(`test_a_very_long_fragment_is_not_cut`)を除き、SC 13.1 の「`digest` の組み立て」の各分岐を足す(最大長以下は目印だけ除く・目印なしで超過は先頭から・当たりが中央/先頭付近/末尾付近・当たりが最大長以上・終了の目印がない・2 つ目の当たりが窓の外・本文に U+E000・U+E001・別の目印がある・非 BMP 文字と結合文字・空の断片)と、SC 13.1 の**境界値**(目印を除いた長さ 300 と 301、当たりの長さ 299・300・301、`start` がちょうど 0 とちょうど `len − 300`、目印だけの断片、終了の目印だけの断片、最初の開始と終了の間に別の目印がある断片)。件数・並びを変えない・trim しない・連結しない・結果がタプルであることは維持 |
| `search/derivation/test_document_view.py` | **変える**: `read_search_hit` に目印を渡す。目印つきの断片が `digest` で除かれること |
| `search/services/test_highlight_marks.py`(新) | **足す**: 形(U+E000・U+E001 + 同じ 16 桁の小文字 16 進)、呼ぶたびに違う値 |
| `search/services/test_document_search.py` | **変える・足す**: `requested_bodies == [build_search_body(criteria)]`(L177)の期待に、固定の目印を渡す。サービスの組み立てに固定の目印を返す関数を渡す。検索 1 回で関数が 1 回だけ呼ばれ、Reader に渡った本文の `pre_tags`・`post_tags` と、`digest` の組み立てに使われた目印が同じであること(台本の断片に同じ目印を埋め、`digest` に目印が残らないことで確かめる)。目印がログに出ないこと |
| `search/test_dependencies.py` | **変える**: `test_the_builder_takes_the_runner_and_the_readers_and_no_clock`(L57-60)の署名の断言 `list(parameters) == ["runner", "readers"]` を、`["runner", "readers", "<目印を作る関数の引数名>"]`(引数名は実装時に決める。4.2)にし、3 つ目がキーワード専用(`KEYWORD_ONLY`)で既定値を持つことを確かめる(時計を受けないことの確認は維持)。**足す**: 引数を省くと `new_highlight_marks` が結ばれること(2 回の検索で本文の目印が変わる)、渡した関数が使われること |
| `search/base/test_constants.py` | **足す**: `digest` の最大長の定数が S 2.7 の値(300)と一致 |
| `search/factories.py` | **変える**: `make_search_dependencies` が固定の目印を返す関数を結ぶ(7.2)。**固定の目印(テスト用の `HighlightMarks` の値)をここに 1 つ置き**、期待する本文を `build_search_body(…, marks)` で作るテスト(下の `test_request_input.py`・`test_search_documents.py`・`services/test_document_search.py`)が同じ値を import して使う |
| `search/routers/test_request_input.py` | **変える**: 送った本文を `build_search_body(search_criteria(…))` と比べる 4 か所(L152・L172・L317・L362)に、`factories.py` の固定の目印を渡す(`marks` が必須の引数になるため。比べる内容は変えない) |
| `search/routers/test_search_documents.py` | **変える**: 期待する本文を `build_search_body(…)` で作る 2 か所(L161・L172)に、`factories.py` の固定の目印を渡す。あわせて下の行の確認(台本の断片・応答の契約) |
| `search/routers/test_long_digest.py` | **変える**: 「長い断片がそのまま返る」(`test_a_long_fragment_is_returned_whole_and_the_response_stays_valid_json`)を、「最大長を超える断片は最大長に切り出され、当たりを含み、応答が正しい JSON のまま」に置き換える。マークアップに見える文字列がそのまま返ること(`test_a_fragment_with_markup_like_text_is_returned_as_it_is`)は維持(目印だけが除かれる) |
| `search/routers/test_search_documents.py`(上の行に加えて)・`test_spec_examples.py`(`s_examples.json`)・`test_secret_output.py` | **確認して必要なら変える**: 台本の断片・期待値が目印の導入で変わる箇所。応答の `digest` の各断片が最大長以下で、その要求の目印(渡した開始・終了の文字列)を含まないこと(本文にある U+E000・U+E001 は残る)(SC 13.1「応答の契約」)。目印が応答・ログに出ないこと(SC 11.2)。S の JSON の例は v0.2 で変わっていないので `s_examples.json` の値は変えない |
| `contract/test_schema_contract.py` | **変える**: `search_bodies()` が `build_search_body` に目印を渡す(署名の変更への追従だけ。検査の内容は変えない) |
| `fakes/in_memory_readers.py`・`fakes/test_in_memory_documents_reader.py` | **確認して必要なら変える**: 偽物が断片を作る場合の目印の扱い(SAM-U-7) |
| `test_main.py`・`server/test_blocking_isolation.py`・`src/…/search/openapi_export.py` | **変えない**: `build_search_dependencies(runner, readers)` を目印の引数なしで呼んでおり、既定値で動く(実コードで確認。`test_main.py:598-609`・`test_blocking_isolation.py:217`・`openapi_export.py:48`) |
| `search/test_openapi.py` | **確認して必要なら変える**: `digest` の説明文(`description`)を足したことで期待が変わる箇所。`digest` のスキーマに `maxLength` が出ていないことの確認を足す(確定(SG3-34)) |
| `architecture/*` | **変えない**(6 章の末尾。全件が通ることを確認する) |
| 結合 `test_80_search.py` の SIT-86・SIT-87 | **変える**: SIT-86 は `digest` がその要求の目印・強調の印を含まないプレーンな文字列で本文の連続した部分文字列であること(維持 + 目印の確認)。SIT-87(区切りのない長い連続)は「150 を超えて長いまま返る」「キーワードなしの `digest` が OpenSearch の直接のハイライトと一致」を、「各断片が最大長以下・キーワードありは当たりの語を含む・本文の連続した部分文字列・キーワードなしは本文の先頭から最大長」に置き換える(SC 13.6)。本文に U+E000・U+E001 を含む文書の確認を足す(SC 13.3) |
| 結合 `test_85_search_long_text.py`・`test_86_search_measurements.py` | **変える**: 5 MiB 級の `digest` の assertion を、各断片が最大長以下・本文の連続した部分文字列に直す。応答の大きさ(`response_bytes`)が本文の大きさに比例しなくなることを**記録**する(合否の基準は置かない。SC 13.6)。SAA-U-13 の (1)・(4)・(5)(非 BMP 文字(目印がサロゲートペアを割らないこと・割れた場合の挙動)・本番の形の目印・切り出しの CPU 時間の記録)の確認を足す |
| 結合テストの README・`docs/v0.x/test-results/search-api-integration.md` | シナリオの説明(SIT-86・87)と実行結果の更新。本書の範囲外(実装担当・記録の担当が行う) |

- テストの docstring・`apps/api/README.md` が指す設計書の版(`search-api-v0.1.md` ほか)は、実装時に v0.2 に直す(本書の範囲外。実装担当の作業)。

---

## 8. OpenAPI の書き出しと CI(確定(ゲート3。0018 SG3-16)。SAM-P-17。旧 N-2)

S 7 は「書き出しと生成物のコミットの要否は SD'」(SAPI-U-10)とした。実装の事実(SAM-F-8): Admin は `python -m loreley_api.admin.openapi_export <パス>` で `app.openapi()` を書き出し(外部に接続しない代役の依存で組み立てる)、`apps/web/scripts/gen-api.sh` が `apps/web/openapi/admin-v1.json` に書いて型・SDK を生成、`gen-api-check.sh` が再生成との差を検査し、CI の `openapi` ジョブ(`apps/api/.*` か `apps/web/.*` の変更で動く。`.github/scripts/ci_changes.py`)が実行する。**Search View はまだ実装されておらず、Search の OpenAPI を使う利用側がない**。

| 案 | 内容 | 長所 | 短所 |
| --- | --- | --- | --- |
| **(1) 書き出しの口だけ作る(確定)** | `search/openapi_export.py`(`python -m loreley_api.search.openapi_export <パス>`。Admin と同じ作り)と、そのテスト(`tests/search/test_openapi.py` で `app.openapi()` の構造を確認)を足す。**生成物はコミットせず**、`gen-api.sh`・CI は変えない | 利用側がないものを CI で保守しない。Search View の設計が型生成の置き場・形を決めてから足せる。`apps/web`・`.github` に触れない | 契約の意図しない変更は、契約テスト(S の JSON の例との往復・OpenAPI の構造の確認)だけが検出する |
| (2) 書き出し + コミット + CI の差分検査 | (1) に加え、`gen-api.sh` が `apps/web/openapi/search-v1.json` も書き、`gen-api-check.sh` が差を検査する(型の生成は足さない) | OpenAPI の差分がレビューで見え、CI が古い生成物を検出する | 利用側がないファイルが `apps/web` に増える。`apps/web`・`.github` の変更が要る(`ci_changes.py` の表は変えない: `apps/api/.*` で `openapi` が既に動く)。生成物の置き場(`apps/web/openapi/`)の判断が Search View に先行する |
| (3) (2) + TS の型・SDK の生成 | `openapi-ts.config.ts` を複数入力にして生成まで行う | Search View が使える状態になる | 利用側がなく、生成物が未使用のまま残る。Web UI の設計(`web-ui-designer`・FARC)に踏み込む |

**(1) に確定**(ゲート3。0018 SG3-16。旧 N-2)。理由: 要件にない成果物を増やさない(CLAUDE.md の開発ルール)。(1) の口を作っておけば、(2) は `gen-api.sh` に 1 行足して `gen-api-check.sh` の `diff` を 1 つ足すだけで済む(導出)。Search View の設計が決まった時点で (2)(3) を選ぶ(HO-91。10.6)。

- (参考)**(2) を選ぶときの**変更箇所(HO-91): `apps/web/scripts/gen-api.sh`(Search の書き出し 1 行)・`gen-api-check.sh`(`diff -r` に `openapi/search-v1.json`)・`apps/web/openapi/search-v1.json`(新規コミット)・README の CI の説明。Admin の書き出しは変えない。
- **OpenAPI の公開(実行時)** は `LORELEY_API_OPENAPI_ENABLED` で Admin と同時に切り替わる(SC 9.4。確定(ゲート3。SG3-10))。書き出しはこの設定に依存しない。
- 型生成の入力は、外側のアプリではなく**サブアプリの `app.openapi()`** から作る(外側にはサブアプリのスキーマが集約されない。AM 4.12 (c))。

---

## 9. この文書が決めないこと

- **MCP Server の接続方式**: 同じ `api` プロセスでサービスを呼ぶか、別プロセスで SEP-01〜03 を HTTP で呼ぶか。本書は、前者の場合に使える境界(HTTP 非依存の `services`・`criteria`)だけを用意する(SC 2.4 の条件 4。SAM-K-4)。前者のときに MCP が `criteria`・`services`・`base` を import するための許可表の行は、MCP の設計が足す。MCP のパッケージ(`mcp`)の構成・Tool の設計・Streamable HTTP の組み込みは MCP の設計が決める。
- **契約・クエリ・ハイライト・導出の中身**(S・SC が決める)。本書はそれらの置き場だけ。`digest` の最大長の値(S 2.7)、目印の形・乱数の長さ(SC 5.2)、1 断片の切り出しの規則(SC 5.4)も同じ。
- **認証・認可の適用箇所**(#12 と将来の設計。SC 11.1)。`search` に認証の差し込み位置は作らない(SAM-K-3)。
- **Search View の設計・OpenAPI からの型生成**(HO-91。旧 N-2 の (3))。
- **アナライザ・マッピング・再インデックス・検索品質の評価データ**(別タスク。HO-74)。
- **リクエスト全体の期限**(Issue #72。SAPI-P-39。HO-77)。

---

## 10. 確認状況

### 10.1 確認した事実(SAM-F。2026-12-06。読み取りのみ。Docker・実環境への接続・結合テストの実行はしていない)

行番号は 2026-12-06 に `grep -n`・`sed -n` で再計測した値(SAM-F-12 は 2026-12-07。実装後のコード)。

| ID | 内容 | 根拠 |
| --- | --- | --- |
| SAM-F-1 | `main.build_app` は `BlockingRunner()` を `build_admin_dependencies(...)` の引数として 1 回作る。`create_app(routers=[health], mounts=[SubAppMount(ADMIN_API_PREFIX, create_admin_app(..., openapi_enabled=config.admin.openapi_enabled))], ...)`。読み取りクライアントは `create_read_connection`、プローブ用は `create_probe_connection` で、どちらも `closers.append(….close)` する。サブアプリ自身の lifespan は動かず、外側の lifespan が `closers` を閉じる | `main.py:78`(`build_app`)・`:86`・`:123`・`:129-139`(`create_app` と `SubAppMount`)、`:63`(`build_lifespan`) |
| SAM-F-2 | `Settings.openapi_enabled`(環境変数 `LORELEY_API_OPENAPI_ENABLED`)が 1 つあり、`build_config` が `AdminSettings(openapi_enabled=settings.openapi_enabled)` に詰め替える。`ApiConfig` のフィールドは `host`・`port`・`log_level`・`opensearch`・`index_names`・`crawler_client`・`http_probe`・`admin`。`config` は `loreley_api.admin` から `AdminSettings` を import する。`search_index_name`(既定 `loreley-documents`)は既存 | `config.py:116`・`:196-206`・`:209`(`build_config`)・`:237-248`・`:32`・`:99`、`admin/settings.py:25` |
| SAM-F-3 | `BlockingRunner` の区分は 4 つ(`opensearch` 16・`crawler` 4・`probe` 8・`opensearch_request` 4)。`run`・`run_all` を持ち、未知の区分は `ValueError`。`anyio` を使うのは `common/concurrency.py` だけ | `common/concurrency.py:24-35`・`:51`・`:55`・`:84-88`、`tests/common/test_concurrency.py:52-56` |
| SAM-F-4 | 読み取りクライアントの生成は `create_read_connection`(`READ_RETRY_ON_STATUS=(429, 500, 502, 503, 504)`・`READ_POOL_MAXSIZE=16`)・`create_probe_connection` で、共通の `_create` を使う。`ReadOnlyOpenSearch` の公開メソッドは 7 つ(`get`・`source_excludes` はない) | `infrastructure/opensearch/connection.py:21`・`:23`・`:53`・`:63`・`:73`、`readonly_client.py` |
| SAM-F-5 | `tests/architecture` の固定値: `FEATURE_PACKAGES={"health","admin"}`・`ADMIN_SUBMODULES`・`ADMIN_DIRECT_FILES`・`build_allowed`・`module_of`・`_admin_module_of`・`_check_internal_import`(`infrastructure` の `common.http` 禁止)・`LIBRARIES_FORBIDDEN_IN_INFRASTRUCTURE`・`_check_external_name`。`test_the_allowed_table_is_fixed` が全辺を固定。`READER_FILES`(6 つ)・`WRITE_VERBS`・「全 Reader の登録」検査。`EXPECTED_FIELD_TYPES` は `keyword`・`date` だけ。サブアプリの `FastAPI(...)` 検査の期待は `server/app.py`・`admin/app.py`。純粋性の検査は `admin/derivation` だけが対象で、`derivation_sources()` は `path.name` をキーにした辞書(同名のファイルは 1 つしか残らない)。`collect_field_usages` は `sort` の項目名を無条件に集め、`multi_match.fields`・`highlight.fields` は集めない。`bodies_by_index()` は Admin の本文だけ。`common/test_logging_calls.py` は `src/loreley_api` の全 `*.py` を走査する | `architecture/dependency_rules.py:27`・`:40-54`・`:108`・`:111`・`:178`・`:206`・`:337`・`:398`、`test_dependency_rules.py:71`・`:96`・`:107`・`:268`、`test_read_only_rules.py:72`・`:116`・`:325`、`contract/test_schema_contract.py:26`・`:61`・`:107`、`test_http_rules.py:330-335`、`test_derivation_purity_rules.py:21`・`:109`、`common/test_logging_calls.py`(`source_trees`) |
| SAM-F-6 | `create_app` は `SubAppMount(prefix, app)` を受け、サブアプリに `install_common_http(log_access=False)` を設置し、`redirect_slashes` を False にする。Admin のサブアプリは `FastAPI(docs_url=None, redoc_url=None, openapi_url=…, redirect_slashes=False, generate_unique_id_function, servers=[{"url": ADMIN_API_PREFIX}], root_path_in_servers=False)`。`ApiError(status_code, code, message, *, retryable, details)` は `common/http/errors.py`(`fastapi` を import する) | `server/app.py:30-66`、`admin/app.py:28`・`:30`・`:66`・`:100`・`:130`・`:155`、`common/http/errors.py:22` |
| SAM-F-7 | 入力の検査は `admin/routers/request_input.py` の `async def` の `Depends` 関数(`reject_unknown_query` ほか)で、`FieldViolation`・`invalid_request` は `admin/base/errors.py`(`ApiError` の派生を含む)。Admin の `source_catalog` は `read_source_row`・`last_completed_at_of`(`admin/derivation`)を使い、`runner.run(CATEGORY_OPENSEARCH, …)` を直列に呼ぶ。`SourcesReader.list_all()` には引数がない | `admin/routers/request_input.py`、`admin/base/errors.py`、`admin/services/source_catalog.py:97-142`、`infrastructure/opensearch/ports.py:143-146`、`queries.py:77-86` |
| SAM-F-8 | OpenAPI の書き出しは `admin/openapi_export.py`(`_Unconnected` の代役の依存で `create_admin_app(...).openapi()`。112 行)。`apps/web/scripts/gen-api.sh` が `uv run --locked --project ../api python -m loreley_api.admin.openapi_export` で `openapi/admin-v1.json` を書き、`gen-api-check.sh` が再生成との `diff -r` を取る。CI の `openapi` ジョブは `npm run gen:api:check` を実行し、`ci_changes.py` の `apps/api/.*` の規則が `openapi=True` にする | `admin/openapi_export.py:44`(`_Unconnected`)・`:91`(`build_openapi_schema`)・`:101`(`main`)、`apps/web/scripts/gen-api.sh:13`、`gen-api-check.sh`、`.github/workflows/ci.yml:131-160`、`.github/scripts/ci_changes.py:115-121` |
| SAM-F-9 | 既存の `failed_from_exception` は 400(`RequestError`)を含む全 `Exception` を `Failed` にして ERROR のログに `error_type` だけを出す。`guarded_read` はこれを使う。`_parse_search` は `timed_out`・`_shards.failed`・形を検証し、`_parse_hit` は `_id` と `_source` だけを保持する。`fetch_documents`(`mget`)・`search_page` は `reading.py` | `infrastructure/opensearch/failure.py:83-116`、`responses.py:85-104`・`:191-197`、`reading.py` |
| SAM-F-10 | 外側の middleware は想定外の例外を 500 `internal_error` にし、`log_unexpected_error`(クラス名と送出元だけ)を出して再送出しない | `common/http/middleware.py:74-79`、`common/http/errors.py:74`(`log_unexpected_error`) |
| SAM-F-11 | `SearchIndexReader`(Admin 用の Protocol)の公開メソッドは `count_by_source`・`list_extract_failed`・`list_summary_pending`。`JobsReader` は `latest_by_source` ほか。Search の SEP-03 は `count_by_source`・`latest_by_source` だけを使う | `infrastructure/opensearch/ports.py:153-`・`:189-` |
| SAM-F-12 | **v0.1 の実装の現状**(2026-12-07。HEAD `44a2c65`。読み取りのみ): (1) `highlight_settings()` は引数なしで、`pre_tags`・`post_tags` は空のタグの定数 `HIGHLIGHT_TAG = ""`。(2) `build_search_body(criteria)` が `highlight_settings()` を呼ぶ。(3) `digest_of(highlight)` は `tuple(highlight)` を返すだけ(切らない)。(4) `read_search_hit(document_id, source, *, highlight, score)` が `digest_of(highlight)` を呼ぶ。(5) `DocumentSearchService` のコンストラクタは `documents`・`runner` の 2 つで、`build_search_body` → `runner.run(CATEGORY_SEARCH, documents.search, body)` → `read_search_hit` の順。行の除外のログは `services/unreadable_log.py`。(6) `build_search_dependencies(runner, readers)` は 3 サービスを作るだけ。(7) 応答モデルの `digest` は `list[str]`。(8) 純粋性の検査は `admin/derivation`・`search/criteria`・`search/query`・`search/derivation` を対象にし、`random`・`secrets`・`uuid` の import を違反にする(合成ソースの負例つき)。(9) `digest` を切らないことを固定しているテストは `tests/search/derivation/test_digest.py`(`test_a_very_long_fragment_is_not_cut`)・`tests/search/routers/test_long_digest.py`・結合の SIT-87(`test_80_search.py`) | (1) `search/query/highlight.py:14`・`:17-27`、(2) `search/query/builder.py:6`・`:20`、(3) `search/derivation/digest.py:6-12`、(4) `search/derivation/document_view.py:32`・`:49`、(5) `search/services/document_search.py:14-16`・`:24-31`、(6) `search/dependencies.py:38-49`、(7) `search/schemas/documents.py:20`、(8) `tests/architecture/test_derivation_purity_rules.py:26-31`・`:44-46`・`:207-209`、(9) `tests/search/derivation/test_digest.py:21`、`tests/search/routers/test_long_digest.py:39`、`tests/integration/api/test_80_search.py:602` |

### 10.2 確定(SAM-K)

確定にしたのは 0000 §4 の制約だけ。S の SAPI-K・SC の SAA-K は ID で引用し、区分を変えない。

| ID | 内容 | 出典 |
| --- | --- | --- |
| SAM-K-1 | 既存の `server`・`common`・`infrastructure`・`health` 等を再利用する。外側のアプリへの組み込み・OpenAPI の分離・依存性注入・クライアントのライフサイクルを既存の API 基盤と整合させる | 0000 具体的にやること 4 |
| SAM-K-2 | Search API と Admin API の機能固有部分は相互に依存しない | 0000 具体的にやること 4 |
| SAM-K-3 | 共通化は責務と再利用の必要性に基づき、将来のためだけの過度な抽象化はしない | 0000 具体的にやること 4・0001 追加方針 4(SAA-K-8) |
| SAM-K-4 | MCP は Search API の機能を利用する側とし、具体的な接続方式・実装は MCP の設計タスクに委ねる | 0000 具体的にやること 4 |

### 10.3 案・確定(ゲート3)(SAM-P)

ゲート3(SG3-25)で回答のなかったもの(C・N にない構造上の案)は**案のまま**(実装時に確認する)。回答があったものは区分に「確定(ゲート3。0018 SG3-n)」と書いた。現在の区分はこの表の区分欄が正。

| ID | 内容 | 備考 | 章 |
| --- | --- | --- | --- |
| SAM-P-1 | `search` を機能パッケージとして足し、`main` が `SubAppMount("/api/search/v1", …)` を 1 つ足す | 確定(ゲート3。0018 SG3-24)。サブアプリのマウントは Search への個別承認ではなく A の BAPI-P-9 からの導出で、ゲート3で確認して確定した(SAPI-P-1)。パスは確定(SAPI-K-1) | 1・4.1 |
| SAM-P-2 | 最終形の構成: `base`・`criteria`・`query`・`derivation`・`services`・`schemas`・`routers` + 直下の `app`・`dependencies`・`openapi_export`(`settings` は作らない。4.1)。`crawler_mapping`・`failures` は作らない | Admin に合わせる(0000 §4) | 3.1 |
| SAM-P-3 | HTTP に依存する層(`routers`・`schemas`・`app`)と依存しない層を分け、サービスは検証済みのドメインの型を受けてドメインの型を返す。HTTP のエラー型は `routers/api_errors.py` に置く | 確定(ゲート3。0018 SG3-12)。SAA-P-2 の具体 | 1・4.3・4.5 |
| SAM-P-4 | Admin のコードを変えない。既存の変更は 3.2 の表に限る | SAA-P-3・SC 2.3 | 1・3.2 |
| SAM-P-5 | DI: `SearchReaders`・`SearchDependencies`・`build_search_dependencies`。サービスは Reader・`runner` を引数で受ける。時計は受け取らない。検索のサービスは目印を作る関数も引数で受ける(SAM-P-18) | AM 4.1 に倣う。案 | 4.2 |
| SAM-P-6 | 設定: `search` 専用の設定型は作らず、`ApiConfig` に `openapi_enabled: bool` を 1 つ足して `build_config` が既存の `Settings.openapi_enabled` から詰める。環境変数は増やさない | 確定(ゲート3。0018 SG3-11)。旧 N-1 の (c')。HO-87 は取り下げのまま | 4.1 |
| SAM-P-7 | `BlockingRunner` を 1 つ作って共有。`search` 区分を 16 で足す | 区分 16 は確定(ゲート3。0018 SG3-9。仮値のまま。SAPI-P-38)。`BlockingRunner` の共有は案(SG3-25) | 2.2・4.9 |
| SAM-P-8 | 読み取りクライアントは**足さず、Admin と共有の既存のクライアント**(`create_read_connection`。プール 16・429 を含む再試行)に、Search の Reader(SEP-03 の既存 Reader のインスタンスを含む)を結びつける。`closers` に足すものはない。専用クライアント・`create_search_connection`・専用プールは作らない | 確定(ゲート3。0018 SG3-9・SG3-5)。SAA-P-23・P-24。プールの取り合いは実装時に実測(HO-83) | 2.2・4.1 |
| SAM-P-9 | Search 用 Reader は `infrastructure/opensearch/documents_reader.py`。`search` は `guarded_read` で包み `parse_scored_search` で読む。`get` は既存の `reading.fetch_documents` を再利用する(`reading.py`・`failure.py` は変えない)。400 は他の失敗と同じ `Failed` → 503(`QueryRejectedError`・`guarded_search` は作らない) | 確定(ゲート3。0018 SG3-4)。SAA-P-5・P-26 の具体。Reader の分け方(`documents_reader.py`・`parse_scored_search`)は案(SG3-25) | 4.8 |
| SAM-P-10 | OpenAPI の調整は Admin の関数を import せず、`search/app.py` に必要な部分だけを持つ(コードで約 50 行。冪等・失敗後の再試行の約 13 行を含む) | 確定(ゲート3。0018 SG3-17)。旧 N-3 の (a)。(a') は generic な部分だけの共有で、採らなかった | 4.2 |
| SAM-P-11 | 応答モデルはドメインの型とは別に `schemas` に置き、ルーターが詰め替える | SAA-P-2 の具体 | 4.4 |
| SAM-P-12 | `SourceListService` は `list_all()` → `latest_by_source` → `count_by_source` を `runner.run` で直列に呼び、最初の `Failed` で打ち切る。`run_all` は使わない。`list_all` に引数を足さず、応答の組み立てで必要な項目だけを使う。`connector_type`・`status` が読めない(キーなし・型違い)行は除外し ERROR ログ。未知の文字列は返す | `list_all` に引数を足さないことは確定(ゲート3。0018 SG3-14)。行の除外は確定(SG3-3)。未知の文字列を返すことは案(導出)。ログを出す層(`services`)とログの項目は案(SG3-25。0018 の回答は「ERROR ログで異常を知らせる」まで。SAPI-P-45 (d))。直列は SC 3.4(案。SG3-25)。Admin の EP-01 と同じ。期限・`Abandoned` が SAPI-P-39 と衝突しうるため | 4.5 |
| SAM-P-13 | `query` の 4 つの拡張点は定数・関数で、抽象クラスを作らない。`build_search_body` は公開の純粋関数。ハイライトの目印は省略できない引数で受け(`build_search_body(criteria, marks)`・`highlight_settings(marks)`)、`query` の中で作らない | SAA-P-13・P-7 の具体。目印を引数で受けることは SAA-P-34 の具体(案) | 4.6 |
| SAM-P-14 | `base/constants.py` には契約の数値だけを置き、設定の仮値は使う側に置く。`digest` の 1 断片の最大長は契約の数値として `base/constants.py` に置く(SAM-P-19) | SC 9.3 | 4.7 |
| SAM-P-15 | 依存規則 R-S1〜R-S5 と許可表・検査の更新点。v0.2 では変えない(6 章の末尾) | AM R1〜R12 に倣う導出 | 6 |
| SAM-P-16 | テストの配置・偽物の拡張・SC 13 章との対応。v0.2 で変えるテストは 7.6 | SAA-P-31・P-33 の具体 | 7 |
| SAM-P-17 | OpenAPI の書き出し: 口だけ作り、生成物はコミットせず CI も変えない | 確定(ゲート3。0018 SG3-16)。旧 N-2 の (1)。SAPI-U-10 は解決 | 8 |
| SAM-P-18 | ハイライトの目印の置き場と注入: (1) 型 `HighlightMarks`(`start`・`end`)は `base/models.py`。(2) 乱数で作る関数 `new_highlight_marks` は `services/highlight_marks.py`(`search` で `secrets` を import するのはここだけ)。(3) `DocumentSearchService` はコンストラクタで「目印を作る関数」を受け、検索 1 回につき 1 回だけ呼んで、同じ目印を `build_search_body` と `read_search_hit`(→ `digest_of`)に渡す。(4) `build_search_dependencies` は省略できるキーワード引数で関数を受け、既定は本物。`main.py` は変えない。(5) `query`・`derivation` は目印を引数で受ける純粋関数のままで、R-S1〜R-S5・許可表・自動検査は変えず、`secrets` の import の場所を固定する新しい検査も足さない | 案。SAA-P-34(作る場所は案)の具体。「要求ごとの乱数つきの目印にする」ことは確定(SG3-29)で、置き場・注入の形は SG3-29 の回答にない | 3.3・4.2・4.5〜4.7・6 |
| SAM-P-19 | `digest` の 1 断片の最大長の置き場: 定数は `base/constants.py`(契約の数値。S 2.7 が正本)。切り出すのは `derivation/digest.py` で、1 断片の切り出しを別の純粋関数に分ける。応答モデル(`schemas`)の `digest` に `max_length` の制約は付けず、OpenAPI にも `maxLength` を出さない(上限は S 2.7 と `digest` の説明文で伝える) | 最大長の値と API 側で切ることは確定(SG3-29・30。S の SAPI-P-3 (a))。契約の上限として扱うことは確定(SG3-32)。応答モデルに制約を付けず OpenAPI に `maxLength` を出さないことは確定(SG3-34)。定数と切り出しの置き場は案 | 3.3・4.4・4.6・4.7 |

### 10.4 ゲート3の回答(0018。旧仮番号 `C-n`・`N-n` との対応)

ゲート3(2026-12-06)で、本書が前提にした SC の確認候補(旧 `C-n`)と、本書で新しく出した確認候補(旧 `N-n`)に回答があった。**回答の正本は作業記録 0018**。区分は 10.3 の区分欄が正。

| 旧仮番号 | SG3 | 事項 | 回答 | 推奨との関係 | 本書の反映先 |
| --- | --- | --- | --- | --- | --- |
| C-1 | 8 | SEP-03 の導出の置き場 | (a) Search 内に複製 + 契約テスト | 推奨どおり | 4.6。1 章。SAM-P-4 |
| C-2 | 15 | `source_excludes` を足さない | (a) 足さず `source_includes` を列挙 | 推奨どおり | 4.8。3.2 |
| C-3 | 9 | 区分とプール | **共有の読み取りクライアント + 区分 16** | **推奨(専用クライアント)と違う** | 2.2・3.2・4.1・4.8。SAM-P-7・P-8。`create_search_connection` を削除 |
| C-4 | 5 | 429 と A 5.6 | **Search も A 5.6 のとおり 2 回再試行する** | **推奨((i) Search の例外)と違う** | 4.8・5.1・7.2。SAM-P-8。HO-86 取り下げ |
| C-5 | 10 | OpenAPI の有効化変数 | (a) 共有 | 推奨どおり | 4.1・8 章 |
| C-6 | 7 | 並び順 | 2 キーを維持 | 推奨どおり | 4.6(`sort_of`) |
| C-7 | 13 | `q` の NFC の位置 | (A) 検索条件を作るときに通す純粋関数(`criteria`) | 推奨どおり | 4.5・4.6。SAM-P-3 |
| C-8 | 14 | SEP-03 の `_source` の絞り込み | (2) 応答モデル + キー集合のテストだけ(`list_all` に引数を足さない) | 推奨どおり | 3.2・4.5・5.3。SAM-P-12。旧 I-162 は欠番のまま |
| C-9 | 3 | 契約で非 null の項目が読めない | **その行だけ除外し ERROR ログ** | **推奨(全体 503)と違う** | 4.5・4.6・5.1・5.3。SAM-P-12。SEP-02 の単独の取得は SG3-27(追加確認)で 503 + ERROR ログに確定。「読めない行」の範囲(未知の文字列は返す)とログの項目・層は案 |
| C-11 | 19 | 結合テストの置き場 | (a) 既存の `tests/integration/api` に足す | 推奨どおり | 7.1・7.5 |
| C-12 | 18 | 新しい環境変数を足さない | (a) 足さない | 推奨どおり | 1 章 |
| C-13 | 4 | 失敗の写像(400) | **400 も含め一律 503** | **推奨((a) 400 → 500)と違う** | 3.2・4.3・4.8・5.1・7.1。SAM-P-9。SAM-U-2 取り下げ |
| (追加) | 27 | SEP-02 の単独取得で非 null が読めない文書(旧 C-9 の残り) | 503 `unavailable` + ERROR ログ(内容は SG3-3 と同じ) | 推奨どおり(2026-12-07) | 4.5・4.6 |
| C-14 | 12 | サービス層の HTTP 非依存の境界 | (a) HTTP 非依存 | 推奨どおり | 1 章・4.3・4.5・6 章。SAM-P-3。HO-89 は有効 |
| N-1 | 11 | OpenAPI 設定の置き場 | (c') `ApiConfig` に `openapi_enabled: bool` を 1 つ足す | 推奨どおり | 4.1・6 章。SAM-P-6。SAM-U-4 は「設定が増えたとき」の将来項目として残る |
| N-2 | 16 | OpenAPI の書き出し | (1) 口だけ作る | 推奨どおり | 8 章。SAM-P-17。HO-91 は有効 |
| N-3 | 17 | OpenAPI の調整処理 | (a) Search 側に複製 | 推奨どおり | 4.2。SAM-P-10 |
| (追加) | 29・30・31 | 実装タスクでの追加確認(2026-12-07。`digest` の 1 断片の最大長。回答の表の正本は S 8.7) | 要求ごとの乱数つきの目印で当たり位置を保って API 側で切る・最大 300 コードポイント・同じ PR #97 で設計書の改訂と実装を行う | 推奨どおり | 3.3・4.2・4.4〜4.7・5.1・7.6。SAM-P-18・P-19(置き場・注入の形は回答になく、案)。回答の正本は実装タスクの作業記録 0022 |
| (追加) | 32・33・34 | 実装タスクでの追加確認(2026-12-07。回答の表の正本は S 8.7) | 最大長 300 は契約の上限とする(上げるのは `v2`)・省略記号も切り詰めを示す項目も足さない・OpenAPI に `digest` の `maxLength: 300` を出さない | 設計書の案どおり | 3.3・4.4・4.7・7.6。SAM-P-19(応答モデルに制約を付けず OpenAPI に出さないことは確定。定数と切り出しの置き場は案)。回答の正本は実装タスクの作業記録 0023 |

**SG3-25(C・N にない構造上の案)**: SAM-P-2・P-5・P-11・P-13〜16 などは、案のまま記録し、実装時に確認する(0000 の完了条件はこの扱いで満たすとみなす)。

### 10.5 S・SC に直すべき点(本書の作成中に見つけたもの。反映済み)

3 件とも S・SC に反映した(本書は変更していない)。指摘 1 の前提だった「400 → 500」は採らない(SG3-4。400 も含め 503 に統一。S 6.2)。

| # | 対象 | 内容 | 根拠 | 状態 |
| --- | --- | --- | --- | --- |
| 1 | S 6.2(400 → 500) | 「400 → 500」の適用範囲(SEP-03 を除く)の注記 | SAM-F-9・4.8 | 不要(「400 → 500」は採らない。SG3-4) |
| 2 | SC 13.2 | 「`EXPECTED_FIELD_TYPES` の拡張」とあるが、既存の表は `keyword`・`date` の型だけで、`index_options: offsets` の検査はない(`test_schema_contract.py` に `index_options` の記述なし)。`text` 型と `index_options` の確認は、表の拡張ではなく**検査の追加**になる(6 章 6)。矛盾ではなく表現の補足 | SAM-F-5 | **反映済み**(SC 13.2・3.5・SAA-P-5) |
| 3 | SC 2.3 | 変更が及ぶ範囲に、`tests/fakes/in_memory_readers.py`・`tests/api_config.py`・`tests/common/test_concurrency.py` も含まれる(3.2・7.1) | 3.2・7.1 | **反映済み**(SC 2.3。SD' 3.2 の表にも `api_config.py`・`test_concurrency.py` を足した) |

### 10.6 申し送り(正本は A v0.9 の 9 章 9.2.16。HO-73〜93)

内容・種別・緊急度・状態の正本は A v0.9 の 9.2.16。本書は ID と要点だけを持つ。SC が足した HO は HO-86〜88・93(SC 14.8。HO-86・87 は取り下げ)、S が HO-73〜85(S 8.8)。**本書が足す HO**(有効なものはゲート3(SG3-26)で A v0.9 の差分として承認済み。種別・緊急度の仮置きはゲート3の後に見直す):

| HO | 要点 | 依存する回答 |
| --- | --- | --- |
| HO-89 | A 7 章(層規則)に、機能パッケージの内部を「HTTP に依存する層(`routers`・`schemas`)と依存しない層(`services` ほか)」に分けてよいこと、`search` を足したときに `tests/architecture` の許可表・`FEATURE_PACKAGES` を更新することを 1 行足す(SAM-P-3・P-15。低) | SG3-12((a) に確定) |
| HO-90 | AM(Admin のモジュール構成設計書)の R3・R2 の `search` に関する記述が実装と一致したことを、`search` の実装後に確認する(AM の改訂は要らない見込み。低) | — |
| HO-91 | Search View の設計時に、Search の OpenAPI の書き出し・生成物のコミット・CI の差分検査・型生成(旧 N-2 の (2)(3))を決める | SG3-16((1) に確定) |
| HO-92 | `apps/api/README.md`(「Search API・MCP Server は未実装」。I-160)を、`search` の実装後に更新する。実装担当の作業(本書の範囲外) | — |

- v0.2 で新しい HO は足していない。**理由**: 申し送りの置き場は A の 9 章だけで、HO を足すには A の改訂が要るが、今回は A(v0.9)を改訂しない。A v0.9 が Search の設計書を `search-api-v0.1.md` ほかの版で指している件は、**A の次の改訂で、Search の設計書への参照を v0.2 にする申し送り**として扱い、HO の番号は A の次の改訂で採番する(それまでは I-163 が記録の置き場)。

### 10.7 未決・実装時確認(SAM-U)

| ID | 内容 | 決める場所 |
| --- | --- | --- |
| SAM-U-1 | 入力の違反の並べ替え(S 2.4 の並び: パス → `unknown_field` → パラメータごと → またがる検査)を、`base/violations.py` の純粋関数に置く案の細部(表記の違反と値の違反の合流のしかた)。`reason` の `type` と `range` が同じパラメータで両方出ないこと | 実装時(`criteria`・`request_input` の単体テスト) |
| SAM-U-2 | (取り下げ。ゲート3(SG3-4)で `QueryRejectedError` を作らないことになり、確認の対象がなくなった。400 → 503 と、ログに値が出ないこと(`error_type` と操作名だけ)の確認は `test_documents_reader.py` の通常の異常系で行う。ID は再利用しない) | — |
| SAM-U-3 | SEP-03 の応答のキー集合が S 5.2 の項目だけであること(`list_all` の結果の `schedule_cron`・TTL などが応答・ログに出ないこと)と、`source_id` が `StoredRecord.record_id` から取れることの確認 | 実装時(`tests/search/routers`・`derivation` の単体テスト) |
| SAM-U-4 | N-1 は (c') で確定(SG3-11)したので、(a') を選ぶ前提は消えた。将来 Search 固有の設定が増えたときの `SearchSettings`(bool 1 つの dataclass)の妥当性。(c') では作らない。Search 固有の設定が増えたとき(SC 9.1 では増えない)に `SearchSettings` を作り、`config` → `search` の辺を足す | 実装時(設定が増えたとき) |
| SAM-U-5 | 結合テストと CI の扱い(7.5): CI への影響・実行順・命名・結果の記録先・5 MiB 級と 429 の観察を CI に載せるか | 実装時(結合テストの実装) |
| SAM-U-6 | SEP-03 の読み取りの並行化(`run_all`)。期限(`deadline_seconds`)と `Abandoned` の扱いを決めてから、将来のゲート候補にする(SAPI-P-39・HO-77 と整合させる) | 将来(必要になったとき) |
| SAM-U-7 | v0.2 の実装の細部: (1) 偽物の `DocumentsReader` が、本文の `pre_tags`・`post_tags` を読んで断片に目印を付けるか、台本の断片に固定の目印を埋めるだけにするか(7.2)。(2) 名前(`HighlightMarks`・`start`・`end`・`new_highlight_marks`・`build_search_dependencies` の目印を作る関数の引数名・最大長の定数・1 断片の切り出しの関数)。置き場と依存の向きは変えない。(3) `schemas/documents.py` の `digest` の説明文(OpenAPI の `description`)の文面(最大長を書くことは確定(SG3-34)。`tests/search/test_openapi.py` の期待を合わせる) | 実装時(単体テスト) |

### 10.8 既存設計との不整合(I-n。本書の予約範囲 I-160〜169)

| ID | 内容 | 本書での扱い |
| --- | --- | --- |
| I-160 | `apps/api/README.md` は「現在は Admin API を提供する。Search API・MCP Server は未実装」で、`api-base-design-v0.7.md` を指す(実際は v0.8 以降)。`search` の実装後に更新が要る | HO-92。本書は変えない |
| I-161 | (欠番。N-1 を (c') にし(ゲート3で確定)、`config` が `search` を import しなくなったため、`test_only_main_and_config_may_import_the_feature_packages` の更新が不要になった。ID は再利用しない) | — |
| I-162 | (欠番。`list_all` に `fields` を足す前提は、SC の推奨が C-8 (2) に変わって不要になった。ID は再利用しない) | — |
| I-163 | A v0.9(`api-base-design-v0.9.md` の冒頭の版の説明・`/api/search/v1/…` の行・9.2.16)、`docs/v0.x/test-results/search-api-integration.md`、`apps/api/README.md`、結合テストの docstring(`tests/integration/api/test_80_search.py`・`test_85_search_long_text.py`・`test_86_search_measurements.py`)が、Search の設計書を v0.1 のファイル名で指している。v0.2 の作成で最新版ではなくなった(v0.1 のファイルは残るのでリンクは切れない) | 本書・S・SC は変えない(既存の版の文書・コード・実行結果の記録は本書の範囲外)。**A(`api-base-design-v0.9`)の次の改訂で、Search の設計書への参照を v0.2 にする申し送り**(今回は A を改訂しないので HO を足せない。HO は A の次の改訂で採番する。10.6)。README・docstring は実装時に、実行結果の記録は再実行のときに直す |
| I-164〜169 | (予約。未使用) | — |

---

(本書は以上。SC との対応: クエリ = 4.6・4.8、データアクセス = 4.8、設定 = 4.1・4.9、並行性 = 2.2・4.9、ハイライトの目印と `digest` の最大長 = 4.2・4.5〜4.7、テスト = 7 章・6 章、アーキテクチャテスト = 6 章。)
