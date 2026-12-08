# 0004 フェーズ1: 既存設計・実装の確認と技術検証の結果

- 日付: 2026-12-06
- 工程: フェーズ1(0002 の 6 章)
- 担当: 既存の確認 = `general-purpose`(読み取り専用)、技術検証 = `tech-advisor`(使い捨て OpenSearch 3.9.0)
- 変更ファイル: 本記録、`STATUS.md`。リポジトリの文書・コードの変更なし(`git status` は未追跡のタスクディレクトリのみ)
- 区分の凡例: 【実測】=この環境で確かめた / 【確認】=文書・コードを読んで確認 / 【推測】=根拠が弱い / 【未確認】
- 後始末の確認(メイン): `docker ps -a` は既存の `opensearch-opensearch-1`(3 週間前から停止)のみ。19200・19280 の待ち受けなし。検証スクリプトのプロセスなし。スクリプトは `/private/tmp/claude-501/s/449258458272/scratchpad/search-api-verify/`(リポジトリ外)

## A. 既存の設計・実装の確認

### A-1. 前提となる事実

- 【確認】`apps/api/` に Search・MCP のコードはない(`apps/api/README.md` に「未実装」)
- 【確認】使用済み ID: I-番号は I-139 まで(I-140 以降は空き)、HO は HO-72 まで(HO-73 以降は未使用。検証タスク 0003 §9 が「HO-73 以降は作らない」と記録)。`SAPI-`・`SAA-`・`SAM-` は未使用
- 【確認】Issue #12・#72・#88 はいずれも OPEN。#12 は「Search API・MCP を同居させた場合の Admin API の扱い(BAPI-U-3)」を検討事項に含む
- 【確認】api-base-design v0.8: URL は `/api/` のその他が「将来の Search API」(§2.2)、共通規約・エラー形式・OpenAPI 分離(既定無効)・OpenSearch の読み取りタイムアウト 10 秒と再試行 2 回(§5.6)・機能パッケージ同士は依存しない(§7)

### A-2. 既存設計との食い違い(I-n 候補)

S(I-140〜149)

| 候補 | 内容 | 根拠 |
|---|---|---|
| I-140 | SD §5.1・§5.3・§5.4 が本文の取得元を Store 層 `loreley-texts`・`pending_index` としている。現行は `_source.content` | PD §9.1、search-index §2.2、検証 0003 §8-2(HO-2〜4)、Issue #88 |
| I-141 | SD §5.1・§5.3、PD §4.4、0000 §2 の絞り込み(`mime_types`・`updated_after`・`updated_before`)と、0001 の `source_ids` のみとの差 | SD L966・L1004 |
| I-142 | SD §5.2 の応答 `highlights`・`mime_type` と、0001 の `digest`(`mime_type` は将来拡張)との差 | SD §5.2 |
| I-143 | SD §5.1 のパス例(`/api/documents/search` 等)と 0001 のパスの差 | SD §5.1 |
| I-144 | `extract_failed` の取得(E-16/E-17)・分割取得中の変更(C-11)・範囲切り出し(C-23)が Search API 側の申し送り。C-11 は 0001 Q5 で「保証しない」 | indexer-architecture §16.10 |
| I-145 | SD §5.4 は `total_length` の意味と、404 か `content` 不在かの区別が未決。0001 は「200 + `content=null`」 | SD §5.4 |
| I-146 | `url`・`path` は `keyword` で `index:false`(クエリ対象にできない)。`path` の扱いは未決 | search-index §9 U-8 |
| I-147 | PD の「関連箇所」と `digest` の用語対応を明記しないと食い違う | PD §10 |
| I-148 | Admin の `source_id` 正規表現 `^[A-Za-z0-9][A-Za-z0-9._-]{0,255}$` と未知クエリ拒否(`unknown_field`)を Search の `source_ids` にも適用するか | admin-api §2.12 |

SC(I-150〜159)

| 候補 | 内容 | 根拠 |
|---|---|---|
| I-150 | HO-15・AAA-P-5 は Admin が `content`・`summary` を読まない要件。Search は読む。Admin 向けの `queries.py`・`ports.py` とは別に Search 用 Reader が要る | api-base §9、admin-api-architecture §3.6 |
| I-151 | `_parse_hit` は `_id` と `_source` だけ保持し `_score`・`highlight` を捨てる。Search 用パーサが要る | `infrastructure/opensearch/responses.py` |
| I-152 | `ReadOnlyOpenSearch` に `get` がない(7 メソッドのみ)。SEP-02 は `mget` または ids クエリ。`get` を足すとアーキテクチャテストの固定値の更新が要る | `readonly_client.py`、`tests/architecture/test_read_only_rules.py` |
| I-153 | エイリアス名が search-index §4.1・HO-16 で未決のまま(実装は `loreley-documents`) | `init-indices.sh`、compose.yaml |
| I-154 | 検索インデックスに `extend_mapping` がない。マッピング変更(アナライザ導入)は再インデックスが要る | `init-indices.sh` |
| I-155 | `OPENAPI_ENABLED` は 1 変数で Admin のみが使用。Search 用を共有か別にするか | `config.py`、compose.yaml |
| I-156 | OpenSearch 読み取りプール `READ_POOL_MAXSIZE=16` は `opensearch` 区分(16)と新設 `search` 区分(16)で共有される。競合しうる(推測)。区分上限の合計は 32 → 48 | `connection.py`、`concurrency.py` |
| I-157 | api-base §2.3「認証なし」、BAPI-U-3・U-4 は Search 同居時に再検討(HO-49)。nginx の `/` は `/admin/` への 302(暫定) | api-base §10.4、`default.conf` |

SD'(I-160〜169)

| 候補 | 内容 | 根拠 |
|---|---|---|
| I-160 | `FEATURE_PACKAGES = {"health","admin"}` と `ADMIN_SUBMODULES` が固定。`search` の追加に `dependency_rules.py`・`CONFIG` 許可集合・`test_the_allowed_table_is_fixed` の更新が要る | `tests/architecture/dependency_rules.py` |
| I-161 | `config.py` が `loreley_api.admin` から `AdminSettings` を import。`search` の設定も同形で追加 | `config.py` |
| I-162 | `main.py` の `SubAppMount` は admin のみ。`search` を足す | `main.py`、`server/app.py` |
| I-163 | `*_reader.py` は `READER_FILES` に登録が要る。Reader の公開メソッド名に WRITE_VERBS を含められない。Protocol と実装の公開メソッド一致も検査される | `test_read_only_rules.py` |
| I-164 | OpenAPI 書き出し(`admin/openapi_export.py`、`apps/web/scripts/gen-api.sh`)と CI の openapi ジョブは Admin 専用。Search 用の書き出しと生成物のコミットの要否は判断が要る | `ci_changes.py`、`gen-api.sh` |
| I-165 | `apps/api/README.md` が api-base-design-v0.7 を参照(最新は v0.8)。#48・#88 の範囲 | `apps/api/README.md:3` |

### A-3. 申し送り候補(HO-73 以降。置き場は api-base-design の 9 章。番号は仮)

| 候補 | 内容 |
|---|---|
| HO-73 | SD §5・§2.1・§3.6 の旧仕様の追従改訂(補助文書のため、直すか後継に任せるかの方針判断が先)。HO-2〜4・#88 と重なる |
| HO-74 | アナライザ選定・n-gram・カスタムイメージ・再インデックスは別タスク(Search API はアナライザ非依存) |
| HO-75 | 検索インデックスのエイリアス名を search-index §4.1 で確定(HO-16 の閉じ込み) |
| HO-76 | Search 同居時の Admin 破壊的操作の公開範囲(BAPI-U-3)、`/` と Search View の配置(BAPI-U-4)、`search`/`mcp` を `admin` と同階層に置く再検討。HO-49 の続き |
| HO-77 | Search の全体の期限は設けない。#72 で扱う |
| HO-78 | C-11 は「保証しない」で閉じる(indexer-architecture §16.10 の受け側) |
| HO-79 | PD の「関連箇所」と API の `digest` の用語対応(PD §10 に注記) |
| HO-80 | `summary` の出力長に上限がない(Indexer の `summary_input_max_chars=30,000` は入力側のみ。出力側は【未確認】)。Search は全文を返すため応答サイズに影響 |
| HO-81 | MCP の Origin 検証は MCP の設計で扱う |
| HO-82 | `source_ids` の URL 長(下記 B-8) |
| HO-83 | `search` 同時実行区分とプール上限の関係(I-156) |
| HO-84 | `ReadOnlyOpenSearch` に変更を加える場合の影響(既定は `mget`/ids クエリで変更なし) |
| HO-85 | PD §4.4 の絞り込み(文書形式・更新日)は将来拡張 |
| (追加) | 検証で見つかった事項: 429(サーキットブレーカー)の扱い、断片長の上限、`cross_fields` と将来のアナライザ追加、`max_clause_count` と将来のフィールド追加(B 章) |

### A-4. SEP-03 の導出に使える既存部品と制約

- 【確認】使える(`infrastructure`): `OpenSearchSourcesReader.list_all`(`connector_config` だけ除外)、`OpenSearchJobsReader.latest_by_source`(`SourceJobsSummary`)、`OpenSearchSearchIndexReader.count_by_source`(`index_status` を問わず数える)、`common.timestamps.format_instant`
- 【確認】`search` から使えない(`admin` 配下): `last_completed_at_of`・`delete_job_of`・`read_source_row`・`read_job_brief`・`read_str`・`read_choice`・`SourceStatus`・`JobStatus`
- cron・TTL を除くには Search 側で `_source` の includes ホワイトリストが要る
- `last_crawl.status` は保存値で足りる(`stalled` の導出もロックの読み取りも不要)
- 置き場の選択肢: (a) Search 内に小さく複製 + 契約テストで Admin との一致を固定 / (b) `common` へ移動(Admin の変更範囲が広がる) / (c) `infrastructure` に置く((b) を含む)。調査担当の推奨は (a)。最終判断はフェーズ4 以降でユーザー確認

### A-5. 再利用できるものと追加が要るもの

- 使える: `ReadOnlyOpenSearch.search`・`msearch`・`mget`、接続ファクトリ、`guarded_read` と `failure.py` の分類、`parse_mget`・`parse_counted_search`、`Result`、`IndexNames.search`、Admin の 3 Reader(SEP-03 用)
- 追加が要る: Search 用 Reader と Protocol(`READER_FILES` に登録)、クエリ構築(重み・`terms` フィルタ・`highlight`・tie-break)、`_score`・`highlight` を保持するパーサ、`tests/contract/test_schema_contract.py` の `EXPECTED_FIELD_TYPES` 拡張(Search が使うフィールド)
- `search_after` は不要(`offset+limit` ≤ 10,000)

### A-6. 組み立ての事実と Search の追加箇所

- 【確認】`main.py` の `build_app` が `create_app(routers=[health], mounts=[SubAppMount(ADMIN_API_PREFIX, create_admin_app(...))], ...)`。外側は `docs_url`・`redoc_url`・`openapi_url` を None、`redirect_slashes=False`。サブアプリに `install_common_http`。`BlockingRunner()` は 1 つ、`DEFAULT_CATEGORY_LIMITS` は opensearch 16・crawler 4・probe 8・opensearch_request 4。`config.py` は `Settings`(`LORELEY_API_`)と `ApiConfig(admin: AdminSettings)`。`admin/app.py` はサブアプリごとに `openapi_url`・`servers`・`generate_unique_id_function` を設定
- 追加箇所: `search/` パッケージと `create_search_app`・`SubAppMount("/api/search/v1", ...)`、`SearchSettings` と `ApiConfig.search`、`DEFAULT_CATEGORY_LIMITS` に `search`、アーキテクチャテスト更新(I-160・I-163)、`tests/search/`・`tests/fakes`、OpenAPI 書き出しの扱い(I-164)

### A-7. Nginx(`apps/web/nginx/default.conf`)

- 【確認】`/api/` は `proxy_pass http://api:8080`、`proxy_connect_timeout 5s`、`proxy_send_timeout 30s`、`proxy_read_timeout 90s`、`client_max_body_size 2m`。`client_header_buffer_size`・`large_client_header_buffers` は未設定(既定)
- 【確認】api 側 h11 の `max_incomplete_event_size` は 16 KiB(uvicorn 0.54.0・h11 0.16.0)

### A-8. 未確認(調査側)

- `admin-api-module-structure-v0.4.md` は未読(フェーズ4 で確認)、`indexer-api` 詳細は未読
- `summary` の出力長上限(Indexer 実装)、`ci_changes.py` の `docs/`・`agent_tasks/` の扱い

## B. 技術検証の結果(使い捨て OpenSearch 3.9.0 / Lucene 10.5.1、単一ノード・セキュリティ無効、`search-index.json` のマッピング通り、エイリアス `loreley-documents`)

### B-1. 結論(設計に効く順)

1. 【実測】許可リストに `get` は不要。ID 取得は `mget` で足りる。`ReadOnlyOpenSearch.mget` には `source_excludes` 引数がなく、`content` を外すには `source_includes` に全フィールドの列挙が要る(search は body に `_source` を渡せる)
2. 【実測】`digest` は `pre_tags:[""]`・`post_tags:[""]` でプレーン文字列にできる。`encoder: html` は二重エンコード(`&amp;`→`&amp;amp;`)になるので使わない
3. 【実測】unified ハイライタの断片長は `fragment_size`・`no_match_size` で抑えられない。句読点・語区切りのない長い連続(漢字のみ・ひらがなのみ・カタカナ連続・空白なし ASCII)で約 1500 文字が返る。アプリ側で断片長の上限を切る必要がある
4. 【実測】5 MiB 級文書を 1 件以上ハイライトする検索を連続ループで送ると、親ブレーカーで HTTP 429 `circuit_breaking_exception`(`durability: TRANSIENT`)。ヒープ 512m・1g とも発生。1 秒に 2 回程度の間隔なら 0 件。429 を 503 `unavailable` に写す処理が必須。opensearch-py 3.2.0 は 429 専用の例外クラスがなく `TransportError(status_code=429)`。`_source` から `content` を外した search・mget では 429 なし
5. 【実測】`q` は異なる文字が約 340 字を超えると `max_clause_count`(1024)で 400。256 コードポイントなら 3 フィールド + フレーズ加点でも収まる(余裕約 25%)。フィールドを増やすと余裕が縮む(6 フィールドで約 170 字)
6. 【実測】`from + size > 10000` は HTTP 400(`RequestError`)。`max_clause_count` 超過も同じ 400 で例外の種類では区別できないため、送信前の入力検証で防ぐ
7. 【実測】キーワードなし(match_all + filter)の並びは `source_updated_at` 降順 + `document_id` 昇順で期待どおり。日付欠落文書は明示しなくても末尾

### B-2. V-1 search / mget

- 【実測】`mget`(body `{"ids":[...]}`)がエイリアス経由で動く。存在しない ID は `found:false`。`extract_failed`(`content` なし)は `found:true` で `_source` に `content` キーがない。`_source_excludes`・`_source_includes` も動く。リポジトリの `ReadOnlyOpenSearch`(opensearch-py 3.2.0)で `c.mget(index="loreley-documents", ids=[...], source_includes=[...])` が動く。`include_source=False` では `_source` キーなし
- 【実測】ids クエリ `{"query":{"ids":{"values":[...]}},"_source":{"excludes":["content"]}}` でも取得できる。search の `_source` の excludes/includes/false が有効
- 【未確認】再インデックス中(エイリアスが複数の実体を指す間)の `mget` の挙動

### B-3. V-2 ハイライト

使った検索クエリ(設計書へ転記可。実際の重み・フィールドは仮値)

```json
{
 "query":{"bool":{
   "filter":[{"terms":{"source_id":["s1","s2"]}}],
   "must":[{"multi_match":{"query":"<q>","fields":["title^3","summary^2","content"],"operator":"and","type":"cross_fields"}}],
   "should":[{"multi_match":{"query":"<q>","type":"phrase","fields":["title^3","summary^2","content"]}}]}},
 "from":0,"size":10,"track_total_hits":true,
 "_source":{"excludes":["content"]},
 "sort":[{"_score":"desc"},{"source_updated_at":{"order":"desc"}},{"document_id":{"order":"asc"}}],
 "highlight":{"type":"unified","fields":{"content":{}},"fragment_size":150,"number_of_fragments":3,"no_match_size":150,"pre_tags":[""],"post_tags":[""]}
}
```

- 【実測】当たりあり: 断片は文区切り(`。` `.` 改行)単位。日本語の例で断片 2 件(最大 3)、長さ(タグなし)88〜156 文字。英語は複数の当たりを含む断片が 1 件にまとまる
- 【実測】`content` に当たりがない(タイトルだけ等)とき `no_match_size:150` で本文の先頭を返す(150〜154 文字、タグなし)。`no_match_size` を省くと `highlight` キー自体が欠落
- 【実測】`extract_failed`(`content` なし)は `no_match_size` を付けても `highlight` キーが欠落。アプリ側で `hit.get("highlight", {}).get("content")` が None のとき `digest=[]` とする処理が要る
- 【実測】断片長の落とし穴(約 3000 文字のテキスト): 漢字のみ 1506 / ひらがなのみ 1506 / カタカナ連続 1507 / 空白なし ASCII 1507(当たりなし時は約 1500)。漢字かな混じり(句読点なし)156・英語(空白あり)157 は収まる。ひらがなの長い連続では先頭から当たりまで 1004 文字。`boundary_scanner: word` は当たり語だけ(2 文字)になり使えない。`boundary_scanner_locale: ja-JP`・`boundary_max_scan`・`fragmenter` は効果なし
- 【実測】アプリ側で切る場合、当たり位置を保つには `pre_tags`・`post_tags` に PUA 文字(U+E000・U+E001)を使い、位置を取って切り、印を除去する方法が動く。【未確認】本文に PUA 文字が元からある場合の衝突、断片の上限(本文全体が 1 つの長い連続だとほぼ全体が返る可能性)
- 【実測】標準アナライザの日本語: 漢字・ひらがなは 1 文字 1 トークン、カタカナ連続は 1 トークン(`検索サービスの設計`→検/索/サービス/の/設/計)。`ABC-123`→abc/123、`v1.2.3`→1 トークン、`user_id`→1 トークン、`userId`→`userid`
- 【実測】既定タグでは連続する当たりが文字ごとに `<em>検</em><em>索</em>` と並ぶ。空タグにすると印なし
- 【実測】`match_phrase` の should を入れておけば `highlight_query` を別指定しなくてもフレーズが当たる断片が優先された。`highlight_query` に bool should を指定すると逆効果。`highlight_query` は使わない方針を推奨
- 【実測】標準アナライザの限界: `東京都` の AND は `京都の観光`(東・京・都が別位置)も当たる(フレーズ加点で東京都の文書が上位)。`京都` のフレーズは `東京都` 内の `京都` にも当たる

### B-4. V-3 5 MiB 級本文

- 文書: 日本語 5,242,786 byte(1,749,934 文字、句読点あり/なし)と ASCII 5,242,753 byte。当たり語を先頭・中央・末尾に配置。`ensure_ascii=False` の UTF-8 で投入
- 【実測】offsets があるとき、末尾(170 万文字・520 万文字の位置)の当たりも unified で正しく強調。`max_analyzer_offset: 1000` を付けても挙動は変わらない(パラメータ名は `max_analyzer_offset`。`max_analyzed_offset` は 400 `unknown field`)。`type: plain` は 400(`has exceeded [1000000] - maximum allowed to be analyzed for highlighting`)で使えない(Schema §5.2 のとおり)
- 【実測】単発(1 件ヒット): ハイライトあり 日本語 60〜160 ms / ASCII 120〜200 ms、ハイライトなし 40〜60 ms。`content` を除外した応答は約 1.8 KB(日本語)/ 約 0.7 KB(ASCII)
- 【実測】全 `_source` の取得: search(`content` 込み)130〜140 ms・応答 5.25 MB、+ハイライト 170〜230 ms、`mget` 全体 125〜170 ms・応答 5.25 MB、`mget` で `content` 除外 約 35〜50 ms・約 380 B
- 【実測】5 MiB 級が複数ヒットしたときのハイライト所要: 5 件 日本語 約 0.4 s / ASCII 約 0.8〜2.9 s、10 件 約 0.7〜1.3 s / 約 1.2 s、20 件 約 1.2〜1.5 s / 約 2.5〜3.7 s。ほぼ件数に比例(1 件あたり日本語約 65 ms、ASCII 約 125〜185 ms)
- 【推測】全ヒットが 5 MiB 級の最悪ケースで `limit=100` は ASCII 約 12〜19 秒(外挿)で 10 秒タイムアウトを超えうる。実運用でその確率は低い
- 【実測】429: 5 MiB 級のハイライトを連続ループ(待ちなし)で送ると 429。512m で 733 リクエスト中 685 件(3 件ヒット)/ 427 件中 237 件(日本語 1 件)、1g で 388 件中 330 件 / 1059 件中 947 件。1 秒 2 リクエストの間隔なら 512m・1g とも 0 件(各 24 件)。数秒で回復(待った後の `mget` は 200)。ヒープを増やしても連続ループでは解消しなかった。同時 4・8 の試行は増減に決定的な傾向なし
- 【推測】原因は短時間のメモリ確保量(ごみの回収が追いつかない)。全 `_source` の `mget` 連続ループは 429 が出なかったが、全 `_source` 取得を 3 回続けた直後に 429 になった例もあった(大きな応答の連続)

### B-5. V-4 / V-5

- 【実測】`[source_updated_at desc, document_id asc]` で同日時 15 件は `document_id` 昇順。日付なしの文書は末尾(`missing` 未指定でも)。`sort` 値に Long.MIN が出るので API 応答に出さない。7 件ずつのページング連結は一括取得と一致
- 【実測】`track_total_hits`: 未指定は 10000 で `gte`、`true` で 12000 `eq`(所要 9〜15 ms)、`false` で total なし
- 【実測】存在しない `source_ids` は 200・`total=0`。terms フィルタは 50 件・1024 件でも 200
- 【実測】スコア順は `[_score desc, source_updated_at desc, document_id asc]` が動く。明示しない同点は内部順(長さ正規化でスコアが 4.9/4.89 に分かれる例)。安定した順序には明示的な tie-break が要る
- 【実測】深いページ: 100 件ずつの取得は 20〜30 ms、`from=9997` は約 200 ms(約 10 倍)
- 【実測】`index.max_result_window=10000`。`from+size=10000` は 200、10001 は HTTP 400(`illegal_argument_exception`、`search_phase_execution_exception`)

### B-6. V-6 検索語の解釈

クエリ比較: A=AND best_fields、B=AND cross_fields、C=AND cross_fields + phrase should、D=OR、E=AND best_fields + phrase should

| q | AND | OR | 備考 |
|---|---|---|---|
| 東京都 | 2 件 | 2 件 | フレーズ加点で東京都の文書が先頭(スコア 22→42) |
| 全文検索 | 1 件 | 7 件 | OR は無関係な文書が増える(G1-3 の推奨を裏付け) |
| 検索 | 6 件 | 6 件 | — |
| 設計 経費 | 0 件 | 2 件 | AND は 0 件 |
| `ABC-123` | 当たる(abc+123) | `ABC-124` も当たる | — |
| `v1.2.3` | 当たる(1 トークン) | — | `1.2.3` とは別 |
| `user_id` / `userId` | 各 1 トークン | — | 相互に当たらない |

- 【実測】`経理 手順`(経理は title、手順は summary のみ)は best_fields の AND で 0 件、cross_fields の AND で 1 件。cross_fields を推奨。ただし `cross_fields` は全フィールドが同じアナライザのときのみ有効。将来フィールドごとに別アナライザ(n-gram サブフィールド等)を足すと崩れる(アナライザの別タスクで見直す)
- 【実測】`max_clause_count` は既定 1024。異なる漢字で 342 文字(A・B・D)/ 341 文字(C)で失敗(3 フィールド × 341 = 1023)。同一 2 文字の繰り返しは 1026 文字で失敗。異なる英単語は 342 語(A・B・D)/ 341 語(C)。失敗は HTTP 400(`too_many_nested_clauses` または `query_shard_exception`)
- 【未確認】全角・結合文字・絵文字で 1 コードポイントが複数トークンになる場合

### B-7. V-7 HTML・`&`

- 【実測】空タグ + 既定エンコーダ: 原文のまま(`<script>`・`<em>`・`&amp;` もそのまま)。既定タグ: 原文の HTML と `<em>` が区別できず、タグの内側にも強調が入る。`encoder: html`: エスケープされるが二重エンコード。PUA タグ: 本文の `<em>` と区別できる
- 推奨: `digest` は空タグ + 既定エンコーダの原文プレーン文字列。契約に「HTML ではなくテキスト。表示時にエスケープする」と明記する

### B-8. Nginx と URL 長

- 【実測】`nginx:1.30.8-alpine` に `default.conf` を読み取り専用でマウントして検証: リクエスト行(`GET <path> HTTP/1.1`、CRLF 除く)が 8189 バイトまで通過、8191 バイトで 414 `Request-URI Too Large`(Nginx の HTML)。実質約 8 KiB
- 計算: `source_id` は最大 256 文字。繰り返しパラメータ `&source_ids=<id>` は 1 件あたり 12 バイト + ID 長。50 件 × 256 文字 = 約 13.4 KB で超える。`q` が最大(256 文字の日本語をパーセント符号化で約 2.3 KB)のとき、残り約 5.8 KB で 256 文字の ID なら約 22 件が限界。通常の ID(20〜40 バイト程度。【推測】)なら 50 件でも約 1.6〜2 KB
- 【未確認】api 側(uvicorn)の URL 長の上限(h11 の `max_incomplete_event_size` は 16 KiB)

## C. G1-7 の数値に対する根拠の更新(ゲート2で確定する提案)

| 項目 | 現行の仮値 | 検証からの更新案 |
|---|---|---|
| `limit` 既定 | 10 | 10 のまま |
| `limit` 上限 | 100(代替 50) | 50 を推奨。最悪ケース(全ヒットが 5 MiB 級)で 100 件は外挿で 12〜19 秒。20 件は実測約 3.7 秒。Admin の 100 との一貫性とのトレードオフ。ユーザーが選ぶ |
| `offset + limit` 上限 | 10,000 | 10,000 のまま(10,001 以上は 400) |
| `q` 最大長 | 256 コードポイント | 256 のまま。フィールド追加時に再検証が必要と明記 |
| `source_ids` 最大数 | 50 | 50 のまま + 414 を許容するか、20 に下げるか、合計長の上限を設けるかの選択 |
| `max_length` | 既定 10,000 / 上限 100,000 | 変更の根拠なし。そのまま |
| `digest` 断片長・件数・`no_match_size` | 150 / 3 / 150 | 数値はそのまま。ただしアプリ側で各断片を最大 N コードポイント(例 200〜300)に切る規則を契約に加える |
| 重み | 3/2/1 | 変更なし(別タスクで評価) |
| タイムアウト・再試行 | 10 秒 / 接続エラー 2 回 | 10 秒のまま。429 を再試行対象に加えるかは設計判断(回復には間隔が要る) |
| `search` 同時実行区分 | 16 | 大きな文書のハイライトの同時実行は少なく保つ旨を SC に注意として書く。16 が危険かは未確認 |

## D. ゲート2に加える判断事項(既存調査 + 検証)

1. `limit` の上限(50 / 100)
2. `digest` 断片の最大長をアプリ側で切る契約にするか。切る場合の方式(単純に先頭から切る / PUA 文字の印で当たり位置を保つ)と、`digest` 全体の文字数上限
3. 429 を 503 `unavailable`(`retryable` 付き)に写すか、サーバー側の再試行対象に含めるか
4. `ReadOnlyOpenSearch.mget` に `source_excludes` を足すか、フィールドを列挙するか(SD' で決定。`infrastructure` の変更を伴う)
5. `source_ids` の最大数と URL 長への対処(上限 50 + 414 を許容 / 20 に下げる / 合計長の上限)
6. OpenAPI の有効化変数を Admin と共有するか Search 用を別に持つか(I-155)
7. SEP-03 の導出の置き場(複製 + 契約テストを推奨。I-163 は SD' で確認)
8. `search` 同時実行区分とプール上限(I-156)
9. Search 用 OpenAPI の書き出し・生成物のコミットの扱い(I-164)
10. `source_ids` に Admin の `source_id` 正規表現と未知クエリ拒否を適用するか(I-148)
11. SEP-02 の範囲外 `offset`・`extract_failed` のときの値(0002 のゲート2項目)
12. 骨子の名前(エラー code、`source_ids` の渡し方、OpenAPI のパス)(0002 のゲート2項目)
13. G1-2・G1-3 の最終確認(V-6 の結果: AND + フレーズ加点の推奨は実測で裏付けられた。`cross_fields` を採用)

## 未対応事項・次にやること

- フェーズ2a: S の骨子を `document-writer` に依頼する(本記録の A・B・C・D を入力に含める)
- ゲート2: D の項目をユーザーに確認する(1 問ずつ)
- フェーズ4 で `admin-api-module-structure-v0.4.md` を確認する
