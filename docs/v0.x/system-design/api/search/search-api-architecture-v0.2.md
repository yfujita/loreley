# Search API アーキテクチャ設計書 v0.2

- 版: v0.2(`digest` の 1 断片の最大長を API 側で設ける改訂。ゲート3 回答済み(2026-12-06。回答の正本は作業記録 0018)。実装タスクで SAA-P(ゲート3で回答のなかった案)・SAM-P と、SAPI-U・SAA-U・SAM-U を確認する。区分欄が正。実装タスクでの追加確認 SG3-29〜34(2026-12-07)の回答の正本は、実装タスクの作業記録 0022(SG3-29〜31)・0023(SG3-32〜34))
- 更新日: 2026-12-07
- 前版: v0.1(`search-api-architecture-v0.1.md`)
- 改訂履歴(v0.2。2026-12-07): S v0.2 の SAPI-P-3(`digest` の 1 断片を最大 300 コードポイントに切る。SG3-29・30。省略記号を付けないのは SG3-33、最大長を契約の上限とするのは SG3-32)の実現方法を定めた。ハイライトの印を要求ごとの乱数つきの目印にし(5.2。SAA-P-34)、`digest` の組み立てで最初の当たりを中心に切り出す(5.4。SAA-P-15・P-35)。変えた箇所: 2.4(条件 3 に注を足した。条件の本文は変えていない)・4.2(本文の例の `pre_tags`・`post_tags`)・4.10・5.2〜5.4・9.3・10.5・10.8・11.2・12・13.1・13.3・13.6・14.2(SAA-F-13)・14.4(SAA-P-14・15・25 の更新、P-34・35 の新設)・14.5(SAA-U-4・U-11 の状態、U-13 の新設)。
- 位置づけ: Search API(`api` コンテナの `search` パッケージ)の**実装レベルの設計**。S(`search-api-v0.2.md`)が「SC が決める」とした事項(クエリの組み立て・ハイライトの設定・取得の切り出し・SEP-03 の導出・読み取り単位・設定の仮値・並行性・障害時の動作・セキュリティ・テスト方針)を定める。エンドポイント・パラメータ・応答項目・エラー code・契約の数値・用語の定義は S が、エラー形式・共通 code・タイムアウトと再試行の共通方針は `../api-base-design-v0.9.md`(以下 A。共通規約の本文は v0.8 と同じ)が正本で、本書は**参照のみ**(結果の再掲は最小限)。パッケージ・ディレクトリ・依存規則の検査・DI・テストの配置は SD'(`search-api-module-structure-v0.2.md`)が正本。MCP Server の接続方式・Tool の設計は含まない。
- 改訂履歴(v0.1。2026-12-06。SG3-27 は 2026-12-07): 初版。S(v0.1)と、作業記録 0000〜0020 を入力にした。S に書いた事項は ID で参照した。確定(K)は 0000 のユーザー記載・0001 の回答だけで、他は承認済みの案(S の引用)・案・実装で確認した事実・導出・未決。ゲート3(0018)の回答を反映し、回答した項目の区分は「確定(ゲート3。0018 SG3-n)」(ID の接頭辞は変えない)。14.7 は旧仮番号 `C-n` と SG3-n の対応表。HO-86 は取り下げ。
- 出典の略記: 「0000〜0011」は、タスク `20261206_create_search_api_design_doc` の作業記録(S の冒頭と同じ。0010 = R1 の結果と対応、0011 = R1 の再レビューと S の仕上げ)。0012 以降(0018 ゲート3の回答など)も、断りがなければ同じタスクの作業記録を指す。**実装タスク `20261207_implement_search_api` の作業記録は「実装タスクの作業記録 NNNN」(略して「実装タスクの NNNN」)と書く**(番号が重なるため)。「V-n」「B-n」は 0004(B 章 = 技術検証)・0008(V-8)の節。

## 0. この文書について

- 対象: Search API の内部の設計(`api` プロセス内の配置と境界、データの読み方、クエリ・ハイライト・取得・SEP-03 の導出、設定、並行性、障害時の動作、セキュリティ、テスト方針)。
- 範囲外(参照のみ): API の契約(S)、モジュール・ディレクトリ・DI・テストの配置(SD')、MCP の接続方式・Tool、Search View の設計、認証・認可(#12 と将来の設計)、アナライザの選定・マッピング変更・再インデックス(別タスク。HO-74)、検索品質の評価データセットの作成(別タスク)、Embedding・ベクトル検索・Reranking・チャンク分割の設計。
- 読み方: 1 章で原則、2 章で責務と境界、3 章でデータアクセス、4〜8 章で検索・ハイライト・取得・文書の状態・SEP-03、9 章で設定、10 章で並行性・障害時の動作、11〜12 章でセキュリティ・ログ・ヘルスチェック、13 章でテスト方針、14 章に確認状況(ID・ゲート3の回答)。
- コード・設定ファイルは作らない。クエリの JSON・表は形を示すもので、実装の正本ではない。コード上の名前(`SEARCH_FIELDS` など)は説明のための例で、実際の名前は SD' が決める。
- 例の値は設計上の仮の値(S の 0 章と同じ)。

### 区分の凡例(S の凡例と同じ定義)

| 区分 | 意味 |
| --- | --- |
| 確定(`-K-`) | 0000 にユーザーが書いた事項、0001 のユーザー回答、0007 で確定とした SG2-13・SG2-16、承認済みの既存設計の確定事項の引用、ゲート3の回答(0018)で確定した事項((v)。下の行)。**本書の K は 0000・0001 に由来するものだけ**(14.3)。S の SAPI-K は ID で引用し、本書で区分を変えない |
| 確定(ゲート3。ID は `-P-`・`-U-` のまま) | ゲート3(2026-12-06。記録は 0018)でユーザーが選択肢を選んで回答した事項(S の同名の区分と同じ)。区分欄に「確定(ゲート3。0018 SG3-n)」と書く。ユーザー確認済みという点で `-K-` と同じ強さで、**ID の接頭辞は変えない**(参照が多く、ID は再利用しないため)。**現在の区分は 14.4 の区分欄が正** |
| 承認済みの案 | ユーザーがゲート1・2 で承認した案(S の SAPI-P の引用を含む)。ゲート3で最終確認したものは「確定(ゲート3)」に移した。この区分が残るのは A の「承認済みの案」の引用だけ |
| 案 | ユーザーが承認していない提案。本書の作成者が出したもの。ゲート3で回答のなかったもの(実装タスクで確認する)がここに残る |
| 未決 | 決めていない |
| 実装で確認した事実 | コード・設定・使い捨ての OpenSearch 3.9.0 での検証(0004・0008)で確かめた事実。ユーザーの確認ではない(14.2 の SAA-F) |
| 推測 | 根拠が弱い想定 |
| 導出 | 他の記述から導いた事項 |

**「ゲート3」の語**は、本タスクの最終確認(2026-12-06。回答済み。記録は 0018)だけを指す。A の過去のゲートは「A のゲート3(2026-11-23)」または「承認済みの案(A。BAPI-P-n)」と書く。

昇格(案 → 承認済みの案・確定)は、ゲートの回答を受けてメインエージェントが依頼したときだけ行う。本書の作成者は昇格しない。

### ID 体系

- 判断: `SAA-K-n`(確定)/ `SAA-P-n`(案・承認済みの案)/ `SAA-U-n`(未決・実装時確認)/ `SAA-F-n`(実装で確認した事実)。欠番の ID は再利用しない。
- 読み取りの単位: `SR-1`〜`SR-5`(3.4)。
- 既存設計との不整合: `I-n`(本書の予約範囲は I-150〜159。S は I-140〜149、SD' は I-160〜169)。
- 申し送り: A v0.9 の 9 章(9.2.16)が唯一の置き場(HO-73〜93。内容の正本はそこで、本書の 14.8 は ID と要点だけ)。S の HO-73〜85 を引用し、本書が足す HO は HO-86〜88・93(14.8。HO-86・87 は取り下げ)。
- ゲート3の回答: 本書の旧仮番号 `C-1`〜(14.7)は `SG3-n` に対応する(14.7 の表)。回答は 0018。
- 他文書の ID は `SAPI-*`(S)、`BAPI-*`(A)、`AAPI-*`(Admin API 仕様書)、`AAA-*`(Admin API アーキテクチャ設計書)のように引用する。

### 関連文書(いずれも `docs/v0.x/` 配下)

| 略称 | 文書 | 本書との関係 |
| --- | --- | --- |
| S | `system-design/api/search/search-api-v0.2.md` | 契約(SEP-01〜03・用語・数値・エラー)の正本。本書の上位 |
| SD' | `system-design/api/search/search-api-module-structure-v0.2.md` | 本書の設計を担うモジュール・依存規則・DI・テストの配置 |
| A | `system-design/api/api-base-design-v0.9.md` | 共通規約(2.2 URL、4 設定、5.2 エラー、5.4 OpenAPI、5.5 ログ、5.6 タイムアウト・再試行、6 ヘルスチェック、7 層規則、9 申し送り(本書に関わるものは 9.2.16 の HO-73〜93)) |
| B | `system-design/api/admin/admin-api-v0.6.md` | EP-01 の `document_count`・`last_completed_at` の定義(AAPI-P-4・P-23)。書式の手本 |
| C | `system-design/api/admin/admin-api-architecture-v0.6.md` | 書式・ID の手本。Admin の同時実行区分・読み取りの規則(AAA-P-5・P-33 など) |
| Schema | `system-design/opensearch/schema/search-index-v0.10.md` | フィールド・ハイライトの方針(5.2)・エイリアスの切り替え(6 章) |
| 実装 | `apps/api/src/loreley_api/`・`apps/api/tests/`・`infra/opensearch/schema/search-index.json`・`deploy/compose/compose.yaml`・`apps/web/nginx/default.conf`・`tests/integration/api/` | 14.1 に確認した範囲 |

---

## 1. 位置づけ・設計原則

Search API は、Search View・MCP Server・外部クライアントのための**読み取り専用**の窓口で、状態を持たない。次の原則に従う(出典は各行)。

| # | 原則 | 出典・区分 |
| --- | --- | --- |
| 1 | **何にも書かない**。OpenSearch へは読み取り専用のラッパー経由で、検索インデックスはエイリアスで読む。Crawler・Indexer の処理に介入しない | SAA-K-1 |
| 2 | **検索処理は 1 か所(`search` のサービス層)に集める**。クエリの組み立て・並べ替え・ハイライトの解釈をクライアント(Search View・MCP・外部)に持たせない | SAA-K-9 |
| 3 | **アナライザに依存しない**。対象フィールドと重みは 1 つの定数表に置く。ただし解釈(AND + `cross_fields` + フレーズ加点)は標準アナライザのときのもので、アナライザを変えるときに見直す(SAPI-K-20 の前提) | SAA-K-4 |
| 4 | **過度に抽象化しない**。抽象クラス・プラグインの機構は作らない。拡張点は「関数の並び」「定数表」だけ(4.10) | SAA-K-8、SAPI-P-19 |
| 5 | **部分結果を返さない**。応答に必要な読み取りが 1 つでも失敗したら全体を 503(SEP-01・02・03 とも) | SAPI-P-6・P-32 |
| 6 | **クエリ・本文・秘密情報をログ・エラーに出さない**。テキスト項目は非信頼(表示側でエスケープ) | SAA-K-6、SAPI-P-44 |
| 7 | **Admin API と `/healthz` に迷惑をかけない**。Search 専用の同時実行区分を持つ(読み取りクライアントは Admin と共有。10 章・12 章) | SAPI-P-38、SAA-P-22・P-23 |
| 8 | **測っていないことを決めない**。実測(0004・0008)で確かめた事実と、推測・未確認を分ける。品質目標・調整値は根拠なく確定しない | SAA-K-7 |

---

## 2. 責務と境界

### 2.1 論理構成

```text
Search View(ブラウザ)/ 外部 API クライアント        将来の MCP Server(2.4)
   │ HTTP(同一オリジン。CORS なし)
   ▼
web コンテナ(Nginx。ホストへは 127.0.0.1:8090 だけ)── /api/ を api へ中継(追加の設定なし)
   │ /api/search/v1/…
   ▼
api コンテナ(uvicorn 単一プロセス)
   ├ /healthz              health(何も呼ばない)
   ├ /api/admin/v1/…       admin パッケージ(既存。C)
   └ /api/search/v1/…      search パッケージ(本書)
         ルーター ─▶ サービス ─▶ Reader(Protocol)─▶ ReadOnlyOpenSearch ─▶ OpenSearch
         (HTTP の表記)(検索の処理)(infrastructure)                         ├ 検索インデックス(エイリアス)SR-1・SR-2・SR-5
                                                                           ├ loreley-sources              SR-3
                                                                           └ loreley-jobs                 SR-4
```

- **Search API が依存するのは OpenSearch の読み取りだけ**。Crawler・Indexer・Admin API の HTTP は呼ばない(SAA-K-2。S 6.1)。
- ブラウザは `web` だけに接続する。`web` の `location /api/` は `/api/` 配下をそのまま `api` へ中継する(`apps/web/nginx/default.conf`。SAA-F-9)ので、`/api/search/v1/` は Nginx の設定を変えずに届く(S 2.1。導出)。`api` はホストへ publish しない(SAA-F-10)。

### 2.2 責務

| Search API が持つ | Search API が持たない |
| --- | --- |
| `q` の正規化、クエリの組み立て、検索の実行、並べ替えの指定(4 章) | 文書の登録・更新・削除、要約の生成(Indexer) |
| ハイライトの設定と、`digest` の組み立て(5 章) | アナライザの選定・マッピング・再インデックス(別タスク。HO-74) |
| 文書の取得と本文の範囲の切り出し(6 章) | 本文の保存(正本は `_source.content`。SAPI-K-13) |
| SEP-03 の導出(8 章)。Admin の EP-01 と同じ定義 | データソース・ジョブ・ロックの管理(Crawler)、削除の判断(Indexer) |
| 入力の検証(値の規則)、OpenSearch の失敗の分類と 503 への写像(10 章) | 認証・認可(#12・将来)、レート制限、リクエスト全体の期限(#72。SAPI-P-39) |

### 2.3 依存の方向と境界(SAA-P-2・P-3)

- **依存の方向**: ルーター → サービス → Reader の Protocol(`infrastructure.opensearch` の `ports`)→ `ReadOnlyOpenSearch`。`search` が import してよいのは、`common` と `infrastructure.opensearch` の Protocol・型・失敗の型だけ(A 7 章の層規則。承認済みの案(A のゲート3。2026-11-23。BAPI-P-18))。
- **`search` は `admin` を import しない**(機能パッケージどうしは依存しない。A 7 章)。Admin の導出関数(`admin.derivation`)は使えない(8 章で再利用の方法を比べる)。`admin` も `search` を import しない。変更が及ぶのは、`main`(組み立て)、`config`(設定の読み込み)、`common/concurrency.py`(区分の追加)、`infrastructure.opensearch`(Reader の追加)、`tests/architecture` と `tests/contract`(許可表・期待表の更新。13.9)、`tests/fakes/in_memory_readers.py`(`DocumentsReader` の偽物の追加)・`tests/api_config.py`・`tests/common/test_concurrency.py`(`search` 区分の追加に伴う更新。SD' 3.2・7.1)。**Admin API のコードの変更を前提にしない**(8 章で (b) を採るとき以外)。
- **サービス層は HTTP の枠組みを import しない**(`fastapi`・`starlette`・`common.http` を使わない。確定(ゲート3。0018 SG3-12))。理由: MCP が同じサービスを呼べる境界にするため(2.4)。HTTP のエラー形式(`ApiError`)への写像はルーター側で行う。AST 検査の追加は SD'(13.9)。

### 2.4 サービス層と MCP が使える境界(SAA-P-2)

サービス層は 3 つの操作を持ち、SEP-01〜03 と MCP の 3 Tool に 1 対 1 で対応する(S 1.2)。

| 操作 | 入力(HTTP に依存しない型) | 出力 | 失敗(ドメインの例外) |
| --- | --- | --- | --- |
| 文書の検索 | 検証済みの検索条件(keyword または `None`・`source_ids`・`limit`・`offset`) | 項目の列・`total`・`limit`・`offset`(契約で非 null の項目が読めない行は除外する。7.1) | OpenSearch の失敗 → 「利用不可」 |
| 文書の取得 | `document_id`・`offset`・`max_length` | 文書の項目と本文の範囲 | 文書なし → 「見つからない」、利用不可 |
| データソース一覧 | なし | 項目の列 | 利用不可 |

MCP が同じサービスを使えるための条件(確定(ゲート3。0018 SG3-12)。SAA-P-2):

1. 値の規則(範囲・形式。S 2.4・3.6・4.5 の表)と `q` の正規化(4.6)は、**HTTP に依存しない検証関数**に置く。ルーターは「表記」(整数の表記・未知のパラメータ・繰り返し)だけを扱い、値の規則はこの関数を呼ぶ。違反は `field` と `reason` の列(S 2.4 の形)で返し、ルーター(HTTP)は 400 に、MCP は Tool のエラーに写す。
2. サービスの入力は検証済みの型にし、サービスの出力は S 2.6 の `null` 規則に沿った値(読めない値は `None`)にする。JSON のスキーマ(応答モデル)への詰め替えはルーターが行う。
3. Reader・同時実行の制御・時計は `main` から渡す(サービスが自分で作らない)。
   - ハイライトの目印を作る関数(5.2。SAA-P-34)も、同じ考え方でサービスの外から渡す(案。この条件の確定の範囲には含まれない)。結ぶのは `build_search_dependencies` で、`main` は変えない(SD' 4.2)。
4. MCP が同じ `api` プロセス内でサービスを呼ぶ場合も `search` 区分を共有する(10.1)。MCP が別プロセスで HTTP を呼ぶ場合は、SEP-01〜03 を呼ぶだけでこの境界は使わない。**どちらにするかは MCP の設計が決める**(S 1.3)。

### 2.5 公開経路・共通の仕組み

- パス: `web`(Nginx)→ `/api/` → `api:8080` → 外側アプリ(`create_app`)→ サブアプリ(`/api/search/v1`)。Admin と同じ組み立てで、`SubAppMount` を 1 つ足す(SAA-F-8。SAPI-P-1)。例外ハンドラ・OpenAPI は Admin と分かれる。
- 共通の処理は外側が設置する: エラー形式(A 5.2)、未定義パスの 404・メソッドの 405、`Cache-Control: no-store`(`/api/` 配下)、アクセスログ(メソッド・ルートのテンプレート・ステータス・所要時間だけ。A 5.5)、想定外の例外の吸収(500)。Search は何も足さない(導出)。
- Cookie・セッション・状態を持たない。ワーカーは 1 のまま(A 2.1)。

### 2.6 SEP と読み取り・章の対応

| SEP | 読み取り(3.4) | 組み立て・導出 | 失敗の写像 |
| --- | --- | --- | --- |
| SEP-01 `GET /documents` | SR-1 | 4 章(クエリ)・5 章(`digest`)・7 章 | 10.6 |
| SEP-02 `GET /documents/{document_id}` | SR-2 | 6 章・7 章 | 10.6 |
| SEP-03 `GET /sources` | SR-3・SR-4・SR-5 | 8 章 | 10.6 |

---

## 3. データアクセス

### 3.1 読む索引

索引名は設定で与える(9 章。環境変数の既存の名前を使う)。**検索インデックスはエイリアスで読み、実体名は使わない**(SAA-K-1。SAPI-K-15)。

| 索引 | 読む内容 | 読む SEP | 書く者(参考) |
| --- | --- | --- | --- |
| 検索インデックス(エイリアス。`LORELEY_API_SEARCH_INDEX_NAME`。既定 `loreley-documents`) | 文書(検索・取得)、`source_id` ごとの文書数 | SEP-01・02・03 | Indexer |
| `loreley-sources` | データソース設定(`connector_config` は除く) | SEP-03 | Crawler |
| `loreley-jobs` | 最新の `crawl` ジョブ、`last_completed_at` の元 | SEP-03 | Crawler |

`loreley-deletions`・`loreley-texts` は読まない(SAPI-K-13)。ロック文書も読まない(`stalled` を返さないため。S 5.2)。

### 3.2 `ReadOnlyOpenSearch` の許可リストと Search の使い方(SAA-F-1)

実装(`readonly_client.py`)の公開メソッドは 7 つで、生のクライアントの呼び先は名前空間つきで固定されている(`tests/architecture` が検査する。SAA-F-7)。

| 公開メソッド | Search での使用 | 備考 |
| --- | --- | --- |
| `search(index, body)` | **使う**(SR-1・SR-3・SR-4・SR-5) | `body` に `_source`・`highlight`・`sort` を含められる。引数は `index`・`body` だけ |
| `mget(index, ids, source_includes, include_source)` | **使う**(SR-2) | `get` を呼ぶメソッドはない。`source_includes`(列挙)はあるが **`source_excludes` はない** |
| `msearch`・`cluster_health`・`cat_*` | 使わない | — |

**`ReadOnlyOpenSearch` は変更しない**(SAA-P-4。確定(ゲート3。0018 SG3-15)。SG2-4):

- `get` は要らない。`mget`(エイリアス経由)で足りる(0004 B-2。実測)。`get` を足すとラッパーの公開メソッドの集合の検査(R8 (b))と固定値の更新が要る。
- `source_excludes` も要らない。SEP-02 は**必要な項目を読む**(`content` を含む)ので、`source_includes` に項目を列挙すればよい(3.3)。SEP-01 の `content` の除外は `search` の本文の `_source` で指定できる(0004 V-1)。`content` を除いて `mget` する場面(存在確認)は Search にない(存在は `found` で分かる)。
- 採らなかった案: `mget` に `source_excludes` を足す。将来、項目が増えたときも `content` 以外を全部読めるが、ラッパー・偽物(`fake_opensearch_client`)・検査・テストの変更が要り、Search の要件では使わない。必要になったとき(例: 本文を含まない一括取得)に足す。HO-84 の「変更なし(想定)」を確認した。

### 3.3 `_source` の絞り込み(SAA-P-6)

| 読み取り | 指定 | 読む項目 | 理由 |
| --- | --- | --- | --- |
| SR-1(検索) | `_source: {"excludes": ["content"]}` | `content` 以外 | 本文(最大 5 MiB 級)を読まない。ハイライトは `_source` の絞り込みと独立に本文から作られる。**実測済み**(0004 B-3・B-4: `content` を除いた応答は約 1.8 KB、ハイライトは動く)。`includes`(必要な 7 項目)は最小化の点で望ましいが、ハイライトとの併用は未実測なので結合テストで確認し、動けば切り替えてよい(SAA-U-7) |
| SR-2(取得) | `source_includes`(列挙) | `source_id`・`title`・`url`・`path`・`index_status`・`content`・`truncated` | 応答に必要な項目だけ。`document_id` は `_id`(要求した ID。`parse_mget` が一致を確かめる) |
| SR-3(データソース) | 既存の `list_all`(`connector_config` を除く) | 全項目(cron・TTL・しきい値を含む)を読む。応答モデルが S 5.2 の項目だけに限る(8.4) | 絞り込みの引数は足さない(確定(ゲート3。0018 SG3-14)) |
| SR-4(最新ジョブ) | 既存(`JOB_BRIEF_FIELDS`) | ジョブの短い項目 | 既存の Reader のまま。応答に使うのは `status`・`started_at`・`finished_at` だけ |
| SR-5(文書数) | 集計(`size: 0`) | — | 既存 |

`content` は SEP-01 では**読まない**が、SEP-02 では**全体を読む**(約 5 MiB。実測 125〜170 ms・応答 5.25 MB。0004 B-4。6 章)。

### 3.4 読み取りの単位(SR)

| SR | SEP | 呼び先 | 内容 | Reader の呼び出し(再利用 / 新設) |
| --- | --- | --- | --- | --- |
| SR-1 | 01 | `search`(エイリアス) | 検索・一覧。`from`・`size`・`track_total_hits: true`・`sort`・`highlight`(4・5 章) | 新設(Search 用 Reader) |
| SR-2 | 02 | `mget`(エイリアス)`ids=[document_id]` | 1 文書の全項目(3.3) | 再利用(`reading.fetch_documents`。`source_includes` に 3.3 の項目を渡す。`get` はこの結果から 1 件を返す。3.5) |
| SR-3 | 03 | `search`(`loreley-sources`) | 全件(`source_id` 昇順・`size` 10,000・`connector_config` を除く) | 再利用(`SourcesReader.list_all`。引数は足さない。確定(ゲート3。0018 SG3-14)。8.4) |
| SR-4 | 03 | `search`(`loreley-jobs`) | ソースごとの最新 `crawl` と `last_completed_at` の元 | 再利用(`JobsReader.latest_by_source`) |
| SR-5 | 03 | `search`(エイリアス。集計) | `source_id` ごとの文書数(`index_status` を問わない) | 再利用(`SearchIndexReader.count_by_source`) |

- SEP-03 の 3 つの読み取りは**順に**実行し(SR-3 → SR-4 → SR-5。Admin の EP-01 と同じ)、**どれかの読み取りが失敗したら打ち切って全体を 503**(S 5.3。SAPI-P-6。読めた行の非 null の項目が読めないときは行を除外する。7.1・8.5)。データソースが 0 件なら SR-4・SR-5 は呼ばない(S 5.3 の `items=[]`)。**並行実行はしない**: `BlockingRunner.run` を順に呼び、`run_all` は使わない(期限が必須で、`Abandoned` の扱いが「リクエスト全体の期限なし」(SAPI-P-39)と衝突しうるため。Admin の `source_catalog.py` も直列)。
- SR-1・SR-2 は 1 回の呼び出しで完結する。

### 3.5 既存 Reader の再利用の範囲と追加するもの

**再利用する**(挙動を変えない):

| 部品 | 使い方 |
| --- | --- |
| `ReadOnlyOpenSearch`・`readonly_client.py` | 3.2 |
| `responses.parse_mget`・`responses.parse_counted_search` の検証部(`timed_out`・`_shards.failed`・形の異常) | SR-2 の応答の検証(`parse_mget`)、SR-1 の応答の検証の土台 |
| `reading.fetch_documents`(`mget` + `parse_mget` + 失敗の分類) | **SR-2 で再利用する**(確定(ゲート3。0018 SG3-4))。内側の `except Exception` が 400 を含む例外を `failed_from_exception` で `Failed`(→ 503)にし、400 は `error_type` を ERROR でログに出す。ゲート3で 400 も 503 に統一したので、そのまま使える。`ids=(document_id,)`・`source_includes`(3.3)・`target="search_index"` を渡し、戻りの辞書から 1 件を取る。`reading.py` は変えない(SAA-F-5) |
| `failure.guarded_read`・`failure.failed_from_exception`・`results.Result`(`Ok`・`Failed`) | 失敗の分類(10.6)。**400 も含めて既存どおり**(Search 専用の扱いはない。SAA-P-26) |
| `IndexNames`・`OpenSearchConnectionConfig` | 索引名・接続の設定 |
| `OpenSearchSourcesReader`・`OpenSearchJobsReader`・`OpenSearchSearchIndexReader` の各 Protocol と実装 | SEP-03(SR-3〜SR-5)。**Admin と共有の読み取りクライアントに結びつけて、Search 用のインスタンスを作る**(10.2) |

**追加する**:

| 追加するもの | 内容 |
| --- | --- |
| Search 用 Reader と Protocol(SAA-P-5) | 検索(クエリ本文を受けて、ヒットを返す。`guarded_read` で包む)と取得(`document_id` で 1 件。`reading.fetch_documents` を呼ぶ)の 2 メソッド。Admin 用の Reader とは別(Admin は `content`・`summary` を読まない規則。I-150)。**公開メソッドの名前に `index`・`update`・`add`・`set`・`open`・`close`・`start`・`clear` など書き込みを表す語を含めない**(`tests/architecture` の `WRITE_VERBS` が `_` 区切りの語で判定する)。Protocol と実装の公開メソッドは一致させる。実装ファイルを `READER_FILES` に登録する |
| `_score`・`highlight` を保持するパーサ(SAA-F-2。I-151) | 既存の `_parse_hit` は `_id` と `_source` だけ保持し、`_score`・`highlight`・`sort` を捨てる。Search 用に `_score`(数値または `null`)と `highlight.content`(文字列の配列)を持つヒットの型を足す。`sort` は読まない(4.8)。検証(`timed_out`・`_shards`・`hits.total` が `relation: eq`)は既存と同じ |
| クエリ本文の組み立て(4 章) | Reader の外(`search` 側の純粋関数)に置く(SAA-P-7)。Reader は本文を受けて実行・検証・失敗の分類だけを行う |
| `EXPECTED_FIELD_TYPES` への項目の追加と、検査の追加(SAA-P-5) | 既存の表(`keyword`・`date` の型だけで、`text` はない)に、`title`・`summary`・`content`(`text`)・`source_updated_at`(`date`)を足す。さらに、検索の本文から `multi_match` の `fields`(`text` 型。`title^3` の `^` 以降の重みを除いた項目名)・`highlight` の `fields`(`text` 型・`index_options: offsets`)・`terms` の `source_id`(`keyword`)・`sort` の項目(`source_updated_at`・`document_id`)を集めて `infra/opensearch/schema/search-index.json` と突き合わせる**検査を追加する**。既存の検査は `multi_match.fields`・`highlight.fields`・`index_options` を集めず、`sort` の `_score` も扱えない(表の拡張だけでは足りない。SD' 6 章 6。13.2) |

**Reader の置き場(`search` 側か `infrastructure` 側か)**: クエリの組み立ては `search`、Reader は `infrastructure.opensearch`(Admin の `queries.py` は `infrastructure` にあるが、Search はクエリの組み立てが機能の中心で拡張点(4.10)を持つため、`search` に置く)。具体的な置き場・名前は SD'(SAA-P-7)。

---

## 4. 検索クエリの組み立て(SEP-01)

### 4.1 責務

`q`(正規化済み)・`source_ids`・`limit`・`offset` から、OpenSearch の本文(Python の `dict`)を組み立てる**純粋関数**(I/O なし)。SAA-K-3 のとおり、本文はサーバー側のコードだけが作り、外部から DSL を受けない。Reader が実行する。評価(13.8)・単体テストが同じ関数を直接呼べるよう、公開の関数にする(案)。

### 4.2 本文の構造(SAA-P-8)

キーワードあり(`q=経費精算 手順`・`source_ids=docs-share`・`limit=10`・`offset=0` の例。検証した形は 0004 B-3):

```json
{
  "query": {
    "bool": {
      "filter": [
        { "terms": { "source_id": ["docs-share"] } }
      ],
      "must": [
        { "multi_match": { "query": "経費精算 手順", "type": "cross_fields", "operator": "and",
                           "fields": ["title^3", "summary^2", "content"] } }
      ],
      "should": [
        { "multi_match": { "query": "経費精算 手順", "type": "phrase",
                           "fields": ["title^3", "summary^2", "content"] } }
      ]
    }
  },
  "from": 0,
  "size": 10,
  "track_total_hits": true,
  "_source": { "excludes": ["content"] },
  "sort": [ { "_score": "desc" }, { "document_id": { "order": "asc" } } ],
  "highlight": {
    "type": "unified",
    "fields": { "content": {} },
    "fragment_size": 150,
    "number_of_fragments": 3,
    "no_match_size": 150,
    "pre_tags": ["\ue0003f9a0c1d2b4e6a78"],
    "post_tags": ["\ue0013f9a0c1d2b4e6a78"]
  }
}
```

キーワードなし(`source_ids=wiki-sample` の例。`q` なし):

```json
{
  "query": { "bool": { "filter": [ { "terms": { "source_id": ["wiki-sample"] } } ] } },
  "from": 0,
  "size": 10,
  "track_total_hits": true,
  "_source": { "excludes": ["content"] },
  "sort": [ { "source_updated_at": { "order": "desc" } }, { "document_id": { "order": "asc" } } ],
  "highlight": {
    "type": "unified",
    "fields": { "content": {} },
    "fragment_size": 150,
    "number_of_fragments": 3,
    "no_match_size": 150,
    "pre_tags": ["\ue0003f9a0c1d2b4e6a78"],
    "post_tags": ["\ue0013f9a0c1d2b4e6a78"]
  }
}
```

- `pre_tags`・`post_tags` の値は**要求ごとに作る目印**(5.2。SAA-P-34)。例の値の先頭は、JSON のエスケープ表記で、`pre_tags` が `\ue000`(U+E000)、`post_tags` が `\ue001`(U+E001)の 1 文字(私用領域の文字)。続く `3f9a0c1d2b4e6a78` は乱数の部分の仮の値で、要求ごとに変わる(開始と終了で同じ値)。

- **句の出し分け**: `must`・`should` は keyword があるときだけ。`filter`(`terms`)は `source_ids` があるときだけ。keyword も `source_ids` もなければ `query` は `{"match_all": {}}`(V-8a で確認したのは `filter` あり、および `match_all` + `filter` の形。`filter` なしの `match_all` 単独は結合テストで確認する)。キーワードなしでは `_score` を使わず、`score` は応答で `null`(S 3.4)。
- **`sort` の検証状況**: 0004 B-5 の実測は 3 キー(`_score` → `source_updated_at` → `document_id`)で、S の 2 キー(`_score` → `document_id`)そのものは実測していない(`document_id` は `keyword`・`date` の欠落は末尾、という個々の挙動は確認済み)。**この組み合わせは結合テストで確認する**(13.3)。
- **ハイライトはキーワードの有無を問わず同じ設定**を付ける(キーワードなしでも本文の先頭が返る。V-8a。実測)。
- **付けないもの**: `zero_terms_query`(`all` を付けると、記号のみの `q` で全件になる。V-8b)、`minimum_should_match`(`should` は加点だけ)、`highlight_query`(逆効果。0004 B-3)、`_source.includes`(SAA-U-7)、`search_after`・scroll・PIT・スクリプト(使わない。SAPI-P-41)。

### 4.3 フィールドと重み(SAA-P-9・P-8)

| フィールド | 重み | 型・保存 |
| --- | --- | --- |
| `title` | 3 | `text`・`offsets`(標準アナライザ。マッピングにアナライザの指定なし) |
| `summary` | 2 | 同上 |
| `content` | 1 | 同上 |

- **コードの定数表 1 か所**(確定(ゲート3。0018 SG3-24。SAPI-P-5)。値は仮値で、評価(別タスク)で調整)。`must`・`should` の両方が同じ表から `fields` を作る。環境変数にしない(9 章)。
- **`cross_fields` を採る理由**(SAPI-K-20。実測 0004 B-6): `経理 手順`(`経理` がタイトルだけ、`手順` が要約だけ)は、`best_fields` の AND で 0 件、`cross_fields` の AND で 1 件。語が別のフィールドにあっても「すべての語を含む」を満たせる。
- **崩れる条件(注意)**: `cross_fields` は**全フィールドが同じアナライザのときだけ**意図どおり動く。フィールドごとに別のアナライザ(n-gram サブフィールド・kuromoji など)を足すと、グループの分け方が変わり、AND の意味が崩れる。**アナライザを変える別タスクで、AND・`cross_fields`・フレーズ加点の組み合わせごと見直す**(SAPI-K-20 の前提。HO-74)。フィールドを足すときは `max_clause_count`(4.9)の再検証も要る。

### 4.4 AND + フレーズ加点(SAA-P-8)

- `must` に `cross_fields` + `operator: and` を置き、**すべての語**を必須にする(`全文検索` は AND で 1 件、OR で 7 件。0004 B-6)。語の単位はアナライザが決める(SAPI-K-12)。
- `should` に同じフィールドの `phrase` を置き、**同じ語順で並ぶ文書に加点**する(`東京都` で、`東京都` を含む文書が `京都の観光` より上位。0004 B-6)。
- **`must` を外さない**(V-8b。実測): `must` を省いて `filter` + フレーズの `should` だけにすると、`should` が必須でなくなり、`---` のような `q` でも全件が返る。**`q` があるときは必ず `must` を置く**。単体テストで「`q` があるとき `must` がある」「`q` がないとき `must`・`should` がない」を固定する(13.1)。
- 記号のみの `q`(解析後 0 語)は、`must` の AND が何にも当たらず 0 件になる(200)。API 側で語数を判定しない(SAPI-P-35)。

### 4.5 日英・識別子・型番(標準アナライザの挙動。0004 B-3・B-6・V-8b・V-8d の実測)

| 入力 | 標準アナライザの語 | 当たり方 |
| --- | --- | --- |
| 日本語(`検索サービスの設計`) | `検`・`索`・`サービス`・`の`・`設`・`計`(漢字・ひらがなは 1 文字ずつ、カタカナ連続は 1 語) | AND は文字単位の一致なので、`東京都` が `京都の観光`(東・京・都が別位置)にも当たる(AND の限界)。フレーズ加点で `東京都` の文書が上位になる。品質はアナライザの別タスクで改善する |
| 英語・数字 | 小文字にして語に分ける | 大文字小文字を区別しない。`ABC-123` は `abc`・`123` の 2 語になり、AND で `ABC-123` を含む文書に当たる(`ABC-124` には当たらない) |
| バージョン・識別子 | `v1.2.3` は 1 語、`user_id` は 1 語、`userId` は `userid` | `v1.2.3` は `1.2.3` に、`user_id` と `userId` は互いに当たらない(完全一致の `keyword` のようには扱えない。別タスク) |
| 記号のみ(`---`・`!!!`) | 0 語 | 200・0 件(SAPI-P-35)。`ー`(長音記号のみ)は 1 語 |
| NFD の `q`(`カ` + 結合の濁点など) | 正規化しない | NFC の索引に当たらない。**`q` を NFC にして送る**(4.6) |
| 半角カナ・全角英数 | 正規化しない | `ｶﾞｲﾄﾞﾗｲﾝ` は `ガイドライン` に当たらない。NFKC は本文の索引が NFC だけなので使わない(SAPI-P-34) |

### 4.6 `q` の処理と NFC の実装位置(SAA-P-10)

処理の順は S 2.4(SAPI-P-36): **(1) 前後の空白を除く → (2) NFC → (3) 空ならキーワードなし → (4) 256 コードポイントを判定**。以降の検索・ハイライトには (2) の後の文字列を使う。

- 空白の除去は、Python の `str.strip()`(`str.isspace` が真の文字。全角空白 U+3000 を含む)を使う(案。ゲート3で個別には問うていない)。コードポイントの数は `len`。U+200B(ゼロ幅スペース)などは空白と判定されない(そのまま OpenSearch に渡り、0 語なら 0 件。SAPI-P-35 と同じ)。
- **実装位置の案**:

| 案 | 内容 | 長所 | 短所 |
| --- | --- | --- | --- |
| **(A) サービスに渡す検索条件を作るときに通す純粋関数(確定)** | 「空白除去 → NFC → 空判定 → 長さ判定」を 1 つの関数(`criteria`)にし、検索条件を作るときに必ず通す。HTTP(ルーター)も MCP も同じ関数を呼ぶ。サービスは `criteria` を呼ばず、正規化・検証済みの型だけを受ける(サービスが正規化を保証するのではない) | HTTP と MCP で同じ規則。NFC 後の長さ判定(S の順序)を 1 か所で保証。単体テストが容易 | 呼び出しを忘れると NFC が抜ける(**慣習とテストで防ぐ**。検索条件の型を「正規化済みの文字列」にしても、型の外で作れるので AST 検査では強制できない。NFD の `q` が `criteria` の関数で NFC になる単体テストで固定する) |
| (B) ルーターの入力処理 | HTTP の入力検証の中で NFC | 検証と同じ場所 | MCP がサービスを直接呼ぶと NFC が抜け、NFD の `q` が当たらない |
| (C) クエリの組み立て関数の中 | 本文を作るときに NFC | 抜けにくい | 長さの判定(NFC 後)が組み立ての後になり、検証の順序(S 2.4)と合わない |

**(A) に確定**(ゲート3。0018 SG3-13。旧 C-7)。SG3-13 の回答の文言は「サービス層の入口(純粋関数)」だが、意味(実装位置は HTTP から独立した `criteria` で、ルーターの中ではない)は変わらない。文言の明確化であって解釈の変更ではない。(B) のルーター配置と違うのは、`criteria` が HTTP に依存せず、MCP も同じ関数を呼ぶ点。

### 4.7 `source_ids` のフィルタ

`{"terms": {"source_id": [...]}}`(`filter`)。`source_id` は `keyword`(実測: 50 件・1,024 件でも 200。0004 B-5)。複数は OR。存在しない ID は 0 件(SAPI-P-7。エラーにしない)。重複した ID は除いて渡してよい(結果は変わらない。件数の検査は S のとおり重複を除かずに数える。SAPI-P-33)。`source_ids` に NFC は適用しない(入力側は ASCII だけを通す正規表現(S 2.4)なので確定的。**推測なのは保存側**で、Crawler が保存する `source_id` が ASCII だけという前提)。

### 4.8 スコア・並べ替え・同点(SAA-P-11・P-12)

- **並び順は S 3.3 のとおり**(キーワードあり = `_score` 降順 → `document_id` 昇順、なし = `source_updated_at` 降順 → `document_id` 昇順)で、**コード上は 1 つの関数が決める**(4.10)。同点の `document_id` を必ず入れる(入れないと同点の並びが内部順になる。0004 B-5)。
- `source_updated_at` が欠落(`null`)の文書は降順で末尾(`missing` の指定なし。実測 B-5・V-8c)。このとき `hit.sort` に OpenSearch の内部値(Long.MIN)が出るので、**`sort` は読まず、応答に出さない**(Reader のパーサが `sort` を捨てる。SAA-F-2)。
- `score` は `hit._score` をそのまま返す(キーワードなしは使わず `null`。SAPI-P-31)。ページ間でスコアが変わりうる(更新で語の出現頻度が変わる)ので、ページをまたいだ取りこぼし・重複は更新・削除と同時には保証しない(7 章。導出)。
- **2 キーか 3 キーか**(**2 キーのまま**。ゲート3。0018 SG3-7。旧 C-6)。S は 0001 Q8 に従い 2 キー(SAPI-K-7)。実測で 3 キー(`_score` → `source_updated_at` → `document_id`)も動く(0004 B-5)。変更の要否の判断材料:

| 観点 | 2 キー(S。現行) | 3 キー(`source_updated_at` を間に入れる) |
| --- | --- | --- |
| 同点のときの順序 | `document_id` の昇順(出典と無関係。決定的) | 新しい文書が先(意味がある) |
| 同点が起きる頻度 | **未測定**。BM25 は長さ・語の出現頻度に依存するので、同じ長さ・同じ出現の文書以外は同点になりにくい(推測) | 同左 |
| 費用 | なし | `sort` に日付が増える。`source_updated_at` の欠落は末尾。性能への影響は測っていない |
| 変更の費用 | — | 並び順を決める関数 1 つの変更。S 3.3・SAPI-K-7(確定)の変更が要る |
| 結論 | **維持**(ゲート3で確認)。同点の頻度と、新しさを優先したい要望が評価データ(別タスク)で出たら再検討 | |

### 4.9 件数・窓・`max_clause_count`(SAA-P-12)

- **`total`**: `track_total_hits: true`(正確な件数。実測で 12,000 件でも 9〜15 ms。S 2.2。SAPI-P-27)。`hits.total.relation` が `eq` でなければ形の異常(既存の `parse_counted_search` と同じ検査)。
- **`from + size` ≤ 10,000**(SAPI-K-21): **送信前に入力検証で弾く**(S 2.4)。`index.max_result_window`(既定 10,000)を超えると OpenSearch は 400(実測 B-5)。深いページは遅い(`from=9997` で約 200 ms。100 件ずつの通常のページは 20〜30 ms)。
- **`max_clause_count` と `q` ≤ 256 の関係**(SAPI-K-22。実測 B-6): OpenSearch の既定は 1024。節の数は「語数 × フィールド数」にほぼ比例し(異なる文字 342 字で失敗。3 フィールド × 342 = 1,026)、フレーズ加点を含めると 341 字で失敗する。256 コードポイントなら 3 × 256 = 768(+ フレーズ分)で、余裕は約 25%。**フィールドを 1 つ足す(4 フィールド)だけで 256 字でも 1,024 に達して失敗する**(6 フィールドで約 170 字)。そこで、`len(フィールド表) × 256 + 1 < 1,024` を**静的なテストで固定**する(「+ 1」は、実測の失敗が 3 × 341 = 1,023 と境界に近いことから余裕を持たせた安全側の式。厳密な導出ではない)(13.2。OpenSearch の実際の設定は許可リスト外で実行時に読めない。9 章)。フィールドを足す・アナライザを変えるときは、`q` の最大長ごと再検証する。
- 全角・結合文字・絵文字で 1 コードポイントが複数の語になる場合の `max_clause_count` は**未確認**(SAA-U-6。S の SAPI-U-4)。超過すると OpenSearch が 400 を返し、利用者の入力起因でも 503 `unavailable`(`retryable=true`)になりうる(S 6.4 R-7。10.6)。

### 4.10 拡張点(SAA-P-13。確定(ゲート3。0018 SG3-24))

抽象クラス・プラグインは作らない。本文の組み立てを、次の 4 つの「置き換えやすい部品」に分ける。将来の機能は、部品を足す・差し替えるだけで入れられる形にする(インターフェースは作らない)。

| 部品 | 現状(MVP) | 足す・変えるとき |
| --- | --- | --- |
| フィールドと重みの定数表 | `title^3`・`summary^2`・`content`(4.3) | フィールド・サブフィールドの追加、重みの調整。`max_clause_count` の再検証(4.9)。アナライザ変更時は 4.3 の注意 |
| フィルタ句を作る関数の並び | `source_ids` の `terms` 1 つ | 文書形式(`mime_types`)・更新日(`updated_after`・`updated_before`)・ACL(`acl`。Schema の予約項目)を、関数を 1 つ足し、入力のパラメータ(予約名。S 2.3)を有効にするだけで足せる。互換の変更(S 2.3) |
| 並び順を決める関数 | キーワードの有無で 2 通(4.8) | `sort` パラメータ(予約名)を足すときに、この関数が入力で分岐する。同点の `document_id` は常に最後に入れる |
| ハイライトの設定 | 定数と、要求ごとの目印を受ける関数 1 つ(5.2) | 断片の長さ・件数・対象フィールドの変更。`digest` の位置情報(構造化)・切り出したことを示す項目(S の SAPI-U-16)・複数の当たりを含む切り出し(S の SAPI-U-15)を足すときは、この設定と `digest` の組み立て(5.4)を変える |

ベクトル検索・ハイブリッド検索(将来)は、`must`・`should` を組み立てる部分に別の句(`knn` など)を足すか、別の読み取りにするかを、そのときに決める。**本書は位置を示すだけで、インターフェースは作らない**(SAA-K-8)。

---

## 5. ハイライトと `digest`

### 5.1 方針

- `digest` は本文(`content`)の断片から作る(SAPI-K-8)。**unified ハイライタ**を、マッピングの**オフセット**(`index_options: offsets`)で使う。オフセットがあれば本文を再解析せず、解析上限(100 万文字)が適用されない。**plain は大きな本文で 400 になるので使わない**。本文を解析上限で切り詰めない(SAPI-F-3・SAPI-P-41)。
- 対象は `content` だけ(`title`・`summary` はハイライトしない)。当たりが本文になく、タイトル・要約だけに当たる文書は、`no_match_size` により**本文の先頭**が返る(SAPI-K-8。実測 0004 B-3)。

### 5.2 設定(SAA-P-14。確定(ゲート3。0018 SG3-24。値は仮値のまま)。値は S 2.7 と一致。仮値は実装・評価で見直す)

| 項目 | 値 | 理由・実測 |
| --- | --- | --- |
| `type` | `unified` | 上記 |
| `fragment_size` | 150 | OpenSearch の既定(100)を一覧表示向けに調整。日本語の断片は 88〜156 文字(0004 B-3) |
| `number_of_fragments` | 3 | 既定(5)より少なく |
| `no_match_size` | 150 | 当たりがないとき本文の先頭を返す。**付けないと `highlight` キー自体が欠落する**(0004 B-3)。`0` にすると全文書で欠落する(V-8a) |
| `pre_tags`・`post_tags` | **要求ごとの目印**(下の「目印」。SAA-P-34) | 当たりの位置を `digest` の組み立て(5.4)に伝えるため。目印は応答に出さず、5.4 で除いてプレーンな文字列にする(SAPI-K-8・P-2・P-3)。目印を除いた断片は、空のタグのときの断片と同じ(実測。SAPI-F-5) |
| `encoder` | 指定しない(既定) | `html` にすると `&amp;` が `&amp;amp;` になり二重エンコードになる(0004 B-3・B-7)。原文のまま返す。既定のエンコーダは目印以外の文字を変えない(実測。SAPI-F-5) |
| `highlight_query`・`boundary_scanner`・`fragmenter` | 使わない | `highlight_query` は逆効果、`boundary_scanner: word` は当たり語だけになる、他は効果なし(0004 B-3)。`should` のフレーズ句があれば、フレーズの当たる断片が優先される(実測) |

数値は**コードの定数 1 つ**(環境変数にしない。9 章)。調整は評価(別タスク)で行う。

**用語**(本書と SD' で共通。S の用語(S 2.2)には足さない内部用語):

| 用語 | 意味 |
| --- | --- |
| 目印 | api が OpenSearch のハイライトの `pre_tags`・`post_tags` に指定する**内部用の文字列**(開始の目印 `P`・終了の目印 `Q`)。当たりの位置を api に伝えるためだけに使い、5.4 で除く。**応答・ログに出ない** |
| 強調の印 | クライアントに見せるための、当たりの語を囲むタグ(`<em>` など)。Search API は**返さない**(`digest` はプレーンな文字列。S 2.2・SAPI-P-2) |
| 省略記号などの印 | 断片が切り出されたことを示す、断片の前後に付ける文字(`…` など)。Search API は**付けない**(確定(SG3-33)。S の SAPI-P-3 (c)) |

**目印**(SAA-P-34。案。SG3-29 で確定したのは「要求ごとの乱数つきの目印にする」ことまでで、形・乱数の長さ・作り方は案):

| 項目 | 内容 | 理由 |
| --- | --- | --- |
| 形 | 開始の目印 = U+E000 + 乱数の文字列、終了の目印 = U+E001 + 乱数の文字列(同じ要求では同じ乱数) | 先頭の 1 文字を私用領域(PUA)にして、本文に偶然現れにくくする。0004 B-3 と実装タスクの作業記録 0021 の実験と同じ PUA にする。開始と終了を別の文字にするのは、当たりの終わり(5.4 の 4)を開始と区別して取るため。乱数の部分まで PUA の文字にする形(実装タスクの 0021 の実験の形)は採らない: 16 進のほうがテスト・デバッグで読め、衝突の確率は乱数の長さで足りる(導出) |
| 乱数 | 16 桁の小文字 16 進(64 ビット)。暗号論的な乱数(`secrets.token_hex(8)`)で、**要求(検索 1 回)ごとに作る** | 固定の目印は本文に同じ文字列があると最初の目印がずれる(12 ケース中 4。SAPI-F-5)。乱数があれば、本文が目印と一致するのは偶然(1 位置あたり約 2^-64)に限られ、要求ごとに変わるので文書の作成者が狙って一致させられない(目印は応答・ログに出ない。11.2)。実装タスクの 0021 の実験の乱数は 6 文字で、**この形(U+E000・U+E001 + 16 桁の 16 進)そのものは実測していない**(結合テストで確認する。SAA-U-13 (4))。長さを 16 にしても OpenSearch の処理量への影響は断片 1 つあたり目印 2 組ぶん(推測。無視できる)。`random`(暗号論的でない乱数)・`uuid4` でも衝突の確率は足りるが、文書の作成者が予測できないことを標準ライブラリだけで満たす `secrets` にする |
| 作る場所 | `services`(検索のサービス)が要求ごとに 1 回作り、クエリの組み立て(`query`)と `digest` の組み立て(`derivation`)に**同じ目印を引数で渡す**。作る関数(乱数の生成元)は `services` に置き、`build_search_dependencies` がサービスに渡す。テストは固定の目印を返す関数に差し替える(置き場と型は SD' 4.2・4.5) | `query`・`derivation` は乱数を使わない純粋関数のまま(SD' 6 章 R-S2)。2.4 の条件 3 の注 |
| 一致したとき | 本文に目印と同じ文字列が偶然あると、切り出す位置がずれ、その文字列が `digest` から除かれる(断片が本文の部分文字列でなくなる)。発生は上の確率に限られ、応答は常にプレーンな文字列のまま | 受け入れる(導出) |
| 非 BMP 文字の途中に入ったとき | OpenSearch(Java。文字列は UTF-16)が目印をサロゲートペアの途中に入れると、ペアが割れる。失敗の形(推測。未確認): OpenSearch の応答に孤立サロゲートが残り、api が目印を除いても元の文字に戻らなければ、応答の UTF-8 への変換で失敗して 500 になりうる(または置換文字 U+FFFD に化ける)。目印は語の境界(オフセット)に入るので起きない見込みだが、実測していない | 未決(SAA-U-13 (1)。起きないことと、割れた場合の挙動を結合テストで確かめる。割れることが分かったら対処を設計に戻す) |

### 5.3 キーワードなしのとき

キーワードなしでも**同じ設定**(目印を含む)を付けると、本文の先頭(日本語は文区切りまでの約 150 文字、英語は 150 文字。区切りのない連続では本文全体まで伸びる。SAPI-F-5)が返る(V-8a。実測。S 3.5)。当たりがないので目印は付かず、5.4 の規則で**先頭から最大 300 コードポイント**になる。`extract_failed`(本文なし)は `highlight` キーごと欠落する。この処理(`highlight` が無ければ `digest=[]`)は、キーワードあり・なしで共通。5 MiB 級の本文での所要時間・429 は実測済み(S の SAPI-U-14。SAA-U-4)。キーワードなしでも目印を付けるのは、組み立てを 1 通りにするため(案。付けなくても結果は同じ)。

### 5.4 `digest` の組み立て(SAA-P-15)

- `hit.highlight.content`(文字列の配列)の**各断片を、並びと件数を変えずに**次の規則で 1 つの文字列にし、`digest` にする(連結・trim をしない。件数を減らさない。SAPI-P-3 (b))。`highlight` がない、`content` のキーがない、配列でないとき(読めない値)は `[]`。`extract_failed` は欠落するので `[]`(SAPI-P-24)。
- **1 断片の切り出し**(SAA-P-35。最大長 `N` = 300 コードポイント(S 2.7)。開始の目印 `P`・終了の目印 `Q`(5.2)。長さ・位置はすべて Python の `str` のコードポイント):
  1. `plain` = 断片から `P` と `Q` をすべて除いた文字列(目印を除いた断片は、空のタグのときの断片と同じ。SAPI-F-5)。
  2. `len(plain)` ≤ `N` なら `plain` をそのまま返す(通常の断片はここで終わる。実測で 300 を超える通常の断片は 0 件。SAPI-F-5)。
  3. 断片に `P` がない(キーワードなし・当たりがタイトル・要約だけ・当たりのない断片)なら `plain[0:N]`(先頭から `N`。確定(SG3-29))。
  4. `P` があれば、最初の `P` の位置を `plain` の座標に直した `s`(最初の `P` より前の部分から目印を除いた長さ)と、その後の最初の `Q` の位置を直した `e`(その `Q` より前の部分から、**開始・終了の目印をすべて**除いた長さ。最初の `P` とその `Q` の間に別の目印があっても、それらを除いて数える)を求める(`Q` がなければ `e = s`)。当たりの長さ `h = e − s`(常に 0 以上)。
  5. `h` ≥ `N` なら `start = s`(当たりの先頭から `N`)。そうでなければ `start = s − (N − h) // 2`(当たりを中央に置く)。
  6. `start` を `0` 以上 `len(plain) − N` 以下に収め(**本文の端では反対側へ寄せて、常に `N` コードポイントを返す**)、`plain[start : start + N]` を返す。
  - 手順 1〜6 の擬似コード(規則を一意にするための表記で、実装の書き方は指定しない。`frag` = OpenSearch の 1 断片、`strip(x)` = `x` から `P` と `Q` をすべて除いた文字列):

    ```text
    plain = strip(frag)                                  # 1
    if len(plain) <= N: return plain                     # 2
    p_idx = frag.find(P)
    if p_idx < 0: return plain[0:N]                      # 3(Q だけがある断片もここ)
    q_idx = frag.find(Q, p_idx + len(P))                 # 4(最初の P より後ろの、最初の Q)
    s = len(strip(frag[:p_idx]))
    e = len(strip(frag[:q_idx])) if q_idx >= 0 else s
    h = e - s
    start = s if h >= N else s - (N - h) // 2            # 5
    start = max(0, min(start, len(plain) - N))           # 6
    return plain[start : start + N]
    ```

  - 窓の中心にするのは**最初の当たり**(確定(SG3-29))。2 つ目以降の当たりを窓に入れる工夫はせず、窓の外になりうる(案。S の SAPI-U-15)。窓の端での寄せ方(6)・当たりが `N` 以上のときの扱い(5)は案(SAA-P-35)。
  - **省略記号などの印を付けない**(確定(SG3-33)。S の SAPI-P-3 (c)。断片は、通常は本文の連続した部分文字列のまま。目印が本文と衝突した場合を除く。5.2)。切り出したかどうかを応答に出さない(確定(SG3-33))。
  - 空の断片(`""`)は `""` のまま返す(現行と同じ。除かない)。
- **単位と正規化**: 切り出しは**コードポイント単位**(S 2.2。Python の `str` のインデックス。サロゲートペアは 1 つの文字なので途中で切れない)。書記素は考慮しない(結合文字・絵文字の列の途中で切れうる。SEP-02 の切り出し(SAPI-P-29)と同じ扱い。案)。`digest` を NFC に正規化しない(本文は Indexer が NFC にしている。切り出しで正規化の状態は変わらないが、結合文字の途中で切ると先頭が結合文字になりうる。導出)。OpenSearch が目印を入れる位置は語の境界(オフセット)で、UTF-16 のサロゲートペアの途中には入らない見込み(推測。入った場合の失敗の形は 5.2 の表。非 BMP 文字での確認は SAA-U-13 (1))。
- **効果と限界**: OpenSearch の断片が本文全体(最大 5 MiB 級)になっても、`digest` は 1 断片 300 コードポイントになる。`limit=100`・3 断片の `digest` の大きさは、日本語中心(1 文字 3 バイト)の見積りで約 270 KB、4 バイト文字では約 360 KB(導出。`digest` だけの値で、JSON のエスケープでさらに増えうる。S 2.7・6.4 R-1)。**OpenSearch のハイライトの処理と OpenSearch → api の転送量は減らない**(本文全体の断片を api が受け取ってから切る。5 MiB の漢字 20 件で約 100 MiB。SAPI-F-5)。api のメモリは、切り出す前の断片(最大で本文全体)を一時的に持つ(10.5・12)。`limit=100` の全件が 5 MiB 級の区切りのない本文なら、api は約 500 MiB 級の JSON を一時的に持ちうる(外挿・未測定。GitHub Issue #98)。切り出しはイベントループ上で動くので、その CPU 時間も確認する(SAA-U-13 (5))。`summary` は切らない(S 6.4 R-2)。
- `digest` は HTML ではなくテキストで、表示側がエスケープする(S 2.2・SAPI-P-44。本文に `<script>`・`<em>`・`&amp;` が含まれても、目印を除けば原文のまま。0004 B-7)。

---

## 6. 文書取得の切り出し(SEP-02)

### 6.1 読み方(SAA-P-16)

- **`mget`(エイリアス経由)で 1 文書の必要な項目を読む**(`source_includes` を列挙。3.3)。`found=false`(`_source` なし)は 404 `document_not_found`(存在しない・削除済みを区別しない。SAPI-P-42)。`parse_mget` が `_id` の一致・`found` の型・文書ごとの `error` を検査し、異常は 503(10.6)。
- **全文を読む**: 既定(`MAX_CONTENT_BYTES` = 5 MiB・UTF-8)の上限いっぱいの文書で、`mget` は約 125〜170 ms・応答約 5.25 MB(実測 0004 B-4)。取得のたびに全体を読んで範囲を切り出す。OpenSearch 側で部分取得する手段は使わない(スクリプト・`script_fields` は使わない。SAPI-P-41)。Indexer に取得用の API は足さない(SAPI-P-40)。
- **前提**: `MAX_CONTENT_BYTES` の既定 5 MiB(上限は 50 MiB で設定できる)。上げると、所要時間・メモリ・応答サイズが比例して増える(S 6.4)。50 MiB 級の文書を許す運用では、`search` 区分の上限(10.1)・api のメモリを見直す(SAA-U-10)。

### 6.2 切り出し

- `content`(Python の `str`)を**コードポイント単位**で `content[offset : offset + max_length]` と切り出す(SAPI-P-40。書記素は考慮しない。結合文字・絵文字の列の途中で切れうる。SAPI-P-29)。
- `total_length` = `len(content)`、`length` = 切り出した部分の `len`、`next_offset` = `offset + length < total_length` のとき `offset + length`、そうでなければ `null`。
- **`offset` ≥ `total_length`**(本文が空の文書を含む): 200・`content=""`・`length=0`・`total_length` は保存された本文の長さ・`next_offset=null`(SAPI-P-17)。`offset` は int64 まで受けるが、Python の `str` のスライスは範囲外の指定でも例外にならない(導出)。
- `extract_failed`(`content` なし): 200・`content=null`・`length=0`・`total_length=null`・`next_offset=null`・`truncated` は索引の値(SAPI-P-24。S 4.4)。
- `truncated` は常に索引の値(範囲外の `offset` でも変えない。SAPI-P-25)。

### 6.3 費用

| 項目 | 値 | 根拠 |
| --- | --- | --- |
| OpenSearch の応答 | 約 5.25 MB(既定の上限いっぱいの文書) | 実測 0004 B-4 |
| OpenSearch の所要時間 | 125〜170 ms(`mget` 全体) | 同上 |
| api のメモリ | JSON の文字列(約 5 MB)と、読み出した `str`。同時 16 で約 100 MB 級(推測) | 導出。実測なし(SAA-U-10) |
| 返す応答 | 最大 100,000 コードポイント(約 300 KB。UTF-8) | S 2.7 |
| 大きな応答の連続 | 直後に 429 になった例がある(`mget` 全体を 3 回続けた直後) | 実測 0004 B-4(R-5) |

---

## 7. 文書の状態と競合

### 7.1 文書の状態ごとの扱い

読み方の規則: `_source` の**欠落と `null` は同じ「なし」**として扱い、応答では `url`・`path`・`summary`・`source_updated_at` を `null`、`title` を `""` に揃える(SAPI-P-37。実測 V-8c: 書いたとおりに見える)。

| 状態 | SEP-01 | SEP-02 | 根拠 |
| --- | --- | --- | --- |
| `indexed`・要約あり | タイトル・要約・本文が対象。`summary` は全文 | 本文の範囲 | — |
| `indexed`・要約なし(`summary` キーなし) | `summary=null` | 同じ | Indexer は要約が無い間は書かない(S 2.6) |
| `extract_failed` | タイトルだけが対象。`digest=[]`・`summary=null` | `content=null` | SAPI-K-2・P-24。Indexer は `content`・`summary` を書かない(SAPI-F-1) |
| `indexed`・本文が空文字 | `highlight` が欠落しうる → `digest=[]`(5.4 の規則) | `content=""`・`total_length=0` | 規則による(`highlight` が無ければ `[]`) |
| 本文が切り詰められた(`truncated=true`) | — | `truncated=true`。続きは取得できない | SAPI-F-2 |
| `indexed`・`content` が欠落・`null`・文字列でない | (SEP-01 は本文なしとして扱う。`digest=[]`) | **形の異常: 503 + ERROR ログ**(`document_id`・`source_id`・項目名だけ)。案(導出。SG3-27・S 2.3 から。SAPI-P-45 (e)) | S 4.2 |
| `extract_failed` で索引に `content` がある | — | `content=null`(返さない) | Indexer は書かない(SAPI-F-1)ので `null` に揃える。案 |
| 未知の `index_status` | `index_status` をそのまま返す | `content` が文字列なら切り出す(`total_length` あり)。欠落・`null` なら `content=null`・`total_length=null`。文字列でなければ 503 + ERROR ログ。`index_status` はそのまま返す | 案(導出。S 4.2) |

- **契約で非 null の項目が読めない行の扱い**(確定(ゲート3。0018 SG3-3)。SAA-P-17。S の SAPI-P-45):
  - **一覧(SEP-01 の `items[]`)**: `source_id`・`index_status` が読めない(キーなし・型違い(文字列でない))行は、**その行だけ除外**し、ほかの行は返す。**`index_status` の未知の文字列は除外せずそのまま返す**(案。導出。S 2.3 の互換規則・SAPI-P-43 と SG3-3 から。SG3-3 は「読めない行」の範囲を決めていない)。除外した行ごとに ERROR ログを出す(`document_id`・`source_id`(読めたとき)・読めなかった項目名だけ。クエリ・本文・秘密情報・読めなかった値は出さない。11.2)。**ログに出す項目と層(`services`)は 0018 の回答にない設計案**(案。ユーザーの回答は「ERROR ログで異常を知らせる」まで。SAPI-P-45 (d))。Indexer は常に書くので通常は起きない。
  - **`total` は OpenSearch のヒット数のまま**(除外前)で、`items` が `limit` 未満になりうる。次のページの `offset` は応答の `offset + limit`(返った `items` の件数ではない)で、**続きがあるのは `offset + limit < min(total, 10,000)`**(S 2.6・3.4。SAPI-K-21 の先頭 10,000 件の上限。`total` が 10,000 を超えても `offset + limit` が 10,000 に達したら続きはない)。部分結果を返さない原則(SAPI-P-6)は、OpenSearch への**読み取りの失敗**に適用し、読めた行の値の異常には適用しない。
  - **単独の取得(SEP-02)**: 除外する行がないので、`source_id`・`index_status`・`truncated` が読めない文書は形の異常として 503 `unavailable` を返し、ERROR ログで知らせる(確定(ゲート3。0018 SG3-27(追加確認。推奨どおり))。SAA-P-17 の (b)。ログの内容(`document_id`・`source_id`(読めたとき)・読めなかった項目名だけ)は設計案で、一覧の行と同じ。11.2)。
  - `title` が欠落・`null` のときは `""`(SAPI-P-37。除外しない)。
- 値が未知の `index_status`(`indexed`・`extract_failed` 以外の文字列)は、そのまま返す(S 2.3: 列挙値の追加は互換でクライアントが許容する。案。導出。上の行の除外の範囲もこれに合わせる)。

### 7.2 更新・削除と読み取りの競合(S 6.3 の実装方針)

1 文書は 1 回の全文書き込みで原子的に書かれる(SAPI-F-1)ので、途中の状態は見えない。`search` は最大で約 1 秒古く(`refresh_interval` は既定の 1 秒のはず。推測。C の AAA-U-3 と同じ)、`mget` はリアルタイムで、次のずれが起きうる(導出)。**Search は `refresh` を呼ばない**(許可リスト外)。

| 場面 | 結果 |
| --- | --- |
| 検索結果にあった文書が、取得するときに削除されている | 404 `document_not_found`。クライアントは「消えた」と扱う(S 6.3) |
| 検索の直後に、Indexer が文書を更新した | 取得は新しい内容(`total_length` が変わりうる)。分割取得中の変更は保証しない(SAPI-K-4) |
| 削除・更新の直後(約 1 秒以内) | 検索には古い状態が残り、取得は新しい状態(または 404) |
| 新規登録の直後 | 取得はできるが、検索にはまだ出ない |
| ページをまたぐ検索中に更新・削除が起きる | 取りこぼし・重複が起きうる(保証しない)。`sort` の同点の固定は、更新がないときの安定のため(4.8) |

- **削除中(`deleting`)のデータソースの文書**: 削除が終わるまで検索・取得の対象(SAPI-P-8)。`status` は SEP-03 で分かる。削除が進むと `document_count` が減り、文書が消える。
- **再インデックス中**(エイリアスの切り替え): Schema 6 章は、移行中は書き込み(クロール・要約・削除)を止め、切り替えを `_aliases` の remove と add の 1 リクエストで原子的に行う手順の案。エイリアスが複数の実体を指す期間は通常ない。**指したときの `search`・`mget` の挙動は未確認**(SAA-U-1。S の SAPI-U-5)。

---

## 8. SEP-03 の導出(`last_completed_at` など)

### 8.1 定義(Admin の EP-01 と同一。S 5.2)

| 項目 | 定義 | 読み取り | Admin 側の導出(参考) |
| --- | --- | --- | --- |
| `source_id` | `loreley-sources` の文書の `_id` | SR-3 | `read_source_row` |
| `connector_type` | `_source.connector_type`(文字列) | SR-3 | 同上 |
| `description` | `_source.description`(文字列。未設定・`null` は `null`) | SR-3 | EP-02 の `read_source_settings` だけが読む(**EP-01 は返さない**) |
| `status` | `_source.status` が `active`・`deleting` | SR-3 | `read_choice(…, SourceStatus)` |
| `document_count` | 検索インデックスの `source_id` ごとの**全文書**(`index_status` を問わない。AAPI-P-23) | SR-5(`count_by_source_body`) | 集計を使う(導出なし) |
| `last_crawl` | そのデータソースの最新の `crawl` ジョブ(`queued_at` が最新)。`status` は**保存値**、`started_at`・`finished_at` は UTC ミリ秒 | SR-4(`latest_by_source`) | `read_job_brief`(+ `stalled` の導出。Search は使わない) |
| `last_completed_at` | 成功・一部成功の `crawl` の `finished_at` の最大(AAPI-P-4) | SR-4 の集計(エポックミリ秒) | `last_completed_at_of`(エポックミリ秒 → ISO) |

- **定義の本体は Reader のクエリにあり、すでに共有されている**(SAA-F-6): 「最新の `crawl`」「`last_completed_at` の元の最大値」は `queries.latest_by_source_body`、「文書数」は `queries.count_by_source_body`。Admin の導出は、読み出した値を型で確かめて文字列にする小さな関数だけ(`last_completed_at_of` は 10 行足らず)。Search は同じ Reader を再利用するので、**定義の食い違いが起きる余地はこの小さな導出関数の部分に限られる**(導出)。
- 保存値が読めないときの扱い(Admin は項目ごとに `null`): `last_crawl.status` が読めなければ `null`(S 5.2)。`started_at`・`finished_at` が読めない日時なら `null`。`description` が文字列でなければ `null`。`connector_type`・`status` が読めないとき(S では非 null)は 8.5。

### 8.2 `search` から `admin` を import できない制約のもとでの再利用の選択肢(SAA-P-18)

必要な導出は、Admin にある 4 つの小さな関数(`read_str`・`read_choice`・`read_instant_text` と `last_completed_at_of`)に相当するもの。`search` は `admin` を import できない(A 7 章。2.3)ので、次の 3 つを比べる。

| 案 | 内容 | Admin への変更 | 長所 | 短所 |
| --- | --- | --- | --- | --- |
| **(a) Search 内に複製 + 契約テストで固定(確定)** | 必要な関数(約 30〜40 行)を `search` に置く。契約テストで、同じデータに対する Admin の EP-01 と Search の SEP-03 の値(`document_count`・`last_completed_at`・`last_crawl` の `started_at`/`finished_at`/`status`(`running` でリース切れのときを除く))を比べる | なし | Admin のコードを触らない。機能パッケージどうしが独立のまま。食い違いはテストが検出する | 約 30〜40 行の重複 |
| (b) `common` へ移動 | `admin/derivation/values.py`(汎用の値の読み取り)と `last_completed_at_of` を `common` に移し、Admin・Search が使う | **あり**(`values`・`source_summary` を import する Admin の 12 ファイル(derivation 8・services 4)と 2 つのテストの import 書き換え。SAA-F-6) | 重複なし | Admin の変更範囲が広い(Admin の承認済みの設計・テストに触れる)。`common` は葉でライブラリを持たない規則のまま、純粋な関数だけなら置ける |
| (c) `infrastructure` に置く | エポックミリ秒 → ISO までを Reader に含める(`SourceJobsSummary` が文字列を返す) | あり(Reader の型と Admin のサービス・導出・テストの変更) | 重複なし | Reader が表示の形(UTC ミリ秒の文字列)を持ち、層の責務(Reader = 素の値。D・C)が崩れる |

**(a) に確定**(ゲート3。0018 SG3-8。旧 C-1。SG2-7。S の SAPI-U-9 は解決)。理由: (1) 定義の本体は共有の Reader のクエリにあり、複製は読み出し後の小さな導出に限られる。(2) Admin を触らない(承認済みの設計とテストへの影響なし)。(3) 食い違いは契約テストで機械的に検出できる(13.2)。(b) は Admin の変更が主なコストで、将来 Admin の導出を整理するときに合わせて行う選択肢として残す(申し送りにしない。導出)。

### 8.3 契約テスト(13.2)

`tests/fakes/in_memory_readers.py` の偽物(Admin のテストが使う)に同じデータを入れ、Admin の EP-01(`SourceCatalogService.list_sources`)と Search の SEP-03 の結果を並べて、共通の項目が一致することを確かめる。ジョブが 0 件・成功済み・一部成功・失敗・実行中・実行待ち・`deleting`・日付が読めない、のデータで行う。

### 8.4 cron・TTL を返さないための `_source` の絞り込み(SAA-P-19。確定(ゲート3。0018 SG3-14))

S 5.2 の「返さないもの」(`schedule_cron`・TTL・しきい値・`min_delete_count`・`connector_config` など)の担保を、次の 2 段で比べる。1 は必須、2 は任意の多重防御(1 だけにする。確定(ゲート3。0018 SG3-14)。理由は下)。

1. **出力の形(必須)**: 応答モデル(S 5.2 の項目だけ)から作る。Reader から受けた `_source` の他の項目は、サービスが読まない・コピーしない。
2. **読む時点の絞り込み(任意の多重防御)**: SR-3 の `_source` を `includes: [connector_type, description, status]` に限る。現状の `SourcesReader.list_all` には項目の引数がなく、`connector_config` だけを除く(`schedule_cron`・TTL は読まれる。SAA-F-6)。

| 案 | 内容 | 影響 |
| --- | --- | --- |
| (1) `list_all` に任意の引数 `fields` を足す | 既定 `None`(今までどおり)。`sources_all_body(fields)` に `includes` を足す | Protocol・実装・Admin 用の偽物に引数が足されるが、Admin の呼び出しは変えない(後方互換)。単体テスト 1〜2 件 |
| **(2) 出力の形だけ(確定)** | (1) をしない。応答のキーの集合を単体テストで固定(13.1) | 変更なし。cron・TTL は api のメモリ上には載るが応答には出ない。**載ることの実害は小さい**: 読むのは数十件の設定文書で、秘密情報ではない(認証情報は `connector_config` にあり、Reader が除外済み。SAA-F-6)。ログ・エラーにも出さない(11.2) |
| (3) Search 専用の Reader メソッド | `list_for_search` を別に作る | Admin の Protocol も増える(同じ Reader クラスのため)か、専用クラスを増やす |

**(2) に確定**(ゲート3。0018 SG3-14。旧 C-8)。理由: (1) の効果は「メモリ上に載るかどうか」だけで、応答への混入は応答モデルとテストで防げる。(1) は Admin 用の Protocol・偽物・Admin のテストに触れる(後方互換だが変更範囲が広がる)。**`loreley-sources` に秘密に近い項目が足されたとき**に (1) を足す(将来の変更で足す選択肢。SAA-P-19)。SR-4 の `_source` は既存の `JOB_BRIEF_FIELDS` のまま(`failure_reason` などを読むが応答に出さない。変更すると Admin に影響するので変えない)。

### 8.5 読み取りの失敗と読めない値(SAA-P-18)

- **読み取りが 1 つでも失敗したら全体を 503**(SAPI-P-6。確定(ゲート3。0018 SG3-24・SG3-4))。部分結果・`unavailable` の項目は持たない。
- データソースが 10,000 件を超えたら 503(`ResultLimitExceededError`。S 5.3)。
- **SR-3 の行で `connector_type` または `status` が読めない**(キーなし・型違い(文字列でない))とき、S の契約は非 null(S 5.2)で、Admin は `null` を返す。**Search は、その行だけを `items` から除外し、ERROR ログを出す**(確定(ゲート3。0018 SG3-3)。7.1 と同じ扱い。S の SAPI-P-45)。**未知の文字列は除外せずそのまま返す**(案。導出。`status` の列挙(`active`/`deleting`。B 2.11)は追加されうる(S 2.3)。`connector_type` は Admin でも列挙として定義されていない文字列(`admin/derivation/settings_view.py`)。S 2.6。SAPI-P-45 (c))。ログは `source_id`(`_id`)と読めなかった項目名だけ(11.2。項目と層は設計案)。SEP-03 は `total` を持たず、除外した行はクライアントには分からない。Crawler だけが書く値で、通常は起きない。SR-4 の `last_crawl.status` などの `null` 可の項目は、読めなければ `null`(8.1)。

---

## 9. 設定

### 9.1 方針(SAA-P-20)

- A 4 章に従う(`pydantic-settings`・接頭辞 `LORELEY_API_`)。**Search のために新しい環境変数を足さない**(確定(ゲート3。0018 SG3-18)。旧 C-12)。理由: (1) 契約の数値(S 2.7)は仕様で、環境変数にすると運用で契約が変わる。(2) 重み・ハイライトの設定・同時実行の上限は、評価(別タスク)でコードごと調整する値で、運用者が変える必要がない。(3) Admin も同時実行の上限を設定にしていない(C の 8.1)。環境変数が増えると、compose・README の更新と起動時の検証が要る。
- 起動時の検証: 新しい設定がないので新しい検証もない。既存の検証(URL・範囲・索引名が互いに異なる)のまま。起動時に OpenSearch へ接続しない(クライアントは作るだけ。C 8.4 と同じ)。

### 9.2 Search が使う環境変数(いずれも既存。`LORELEY_API_` を除く)

| 名前 | 既定 | Search での用途 | 区分 |
| --- | --- | --- | --- |
| `OPENSEARCH_URL` | 必須 | OpenSearch の接続先 | A 4(承認済みの案(A のゲート3。2026-11-23)。BAPI-P-6) |
| `OPENSEARCH_USERNAME`・`OPENSEARCH_PASSWORD`・`OPENSEARCH_VERIFY_CERTS`・`OPENSEARCH_CA_CERTS_PATH` | なし(`VERIFY_CERTS` は `true`) | 認証・TLS(任意)。ログ・エラーに出さない | A 4(AAA-P-30) |
| `OPENSEARCH_REQUEST_TIMEOUT_SECONDS` | `10` | 1 リクエストのタイムアウト(接続・読み取りそれぞれ)。**Admin と共有の変数・クライアント**で、Search も同じ値を使う | 承認済みの案(A 5.6。BAPI-P-12) |
| `OPENSEARCH_MAX_RETRIES` | `2` | 再試行の回数(接続エラーと 429・500・502・503・504。**Search も 429 を再試行する**。10.3) | 同上。429 の再試行は確定(ゲート3。0018 SG3-5。SAA-P-24) |
| `SEARCH_INDEX_NAME` | `loreley-documents` | 検索インデックスの**エイリアス**(S 1.1。SAPI-K-15)。opensearch-init の実体名の変数ではない(I-90) | A 4(AAA-P-30) |
| `SOURCES_INDEX_NAME`・`JOBS_INDEX_NAME` | `loreley-sources`・`loreley-jobs` | SEP-03 の読み取り(SR-3・SR-4) | A 4 |
| `OPENAPI_ENABLED` | `false` | OpenAPI JSON の実行時公開。**Admin と共有**(9.4) | 確定(ゲート3。0018 SG3-10) |
| `HOST`・`PORT`・`LOG_LEVEL` | `127.0.0.1`(コンテナは `0.0.0.0`)・`8080`・`INFO` | 待ち受け・ログ | A 4 |

`DELETIONS_INDEX_NAME`・`CRAWLER_URL`・`INDEXER_URL`・`WEB_URL`・`CRON_TIMEZONE` などの Admin 用の設定は Search は使わないが、同じプロセスなので起動に必要(`config.py` の検証のまま)。

### 9.3 環境変数にしないもの(コードの定数。S 2.7 との対応)

S の 2.7 の各行が、本書のどこに実現されるか。**契約の値は S 2.7 が正本で、本書は再掲しない**(「値」の列は S 2.7 を指す。設定の仮値は S 2.7 と同じ値を再掲する)。

| S 2.7 の項目 | 区分(S) | 値 | 本書での置き場 |
| --- | --- | --- | --- |
| `limit` の既定・上限 | 契約 | S 2.7 | 入力の検証(S 3.1)。定数 |
| `offset + limit` の上限 | 契約(確定) | S 2.7 | 入力の検証(4.9)。定数。`max_result_window` と同じ |
| `q` の最大長 | 契約(確定) | S 2.7 | `q` の処理(4.6)。定数。静的テストで `max_clause_count` と照合(4.9・13.2) |
| `source_ids` の最大数・形式 | 契約 | S 2.7 | 入力の検証。定数 |
| `max_length` の既定・上限 | 契約(確定) | S 2.7 | 取得の検証(6.2)。定数 |
| `digest` の `fragment_size`・`number_of_fragments`・`no_match_size` | 設定の仮値 | 150・3・150 | ハイライトの設定の定数(5.2) |
| `digest` の 1 断片の最大長 | 契約(上限) | S 2.7 | `digest` の組み立て(5.4)。契約の定数(SD' 4.7) |
| 重み(title / summary / content) | 設定の仮値 | 3・2・1 | フィールドと重みの定数表(4.3) |
| OpenSearch のタイムアウト・再試行 | 既存の流用 | 10 秒・2 回(429 を含む。A 5.6 と同じ) | 既存の環境変数(9.2)。429 の扱いは 10.3 |
| `search` の同時実行区分 | 設定の仮値 | 上限 16 | `common/concurrency.py` の区分の定数(10.1)。環境変数にしない |
| リクエスト全体の期限 | — | 設けない | 10.4(#72。SAPI-P-39) |

**設定の仮値の根拠と見直しの時期**: 重みは 4.3(評価で調整。別タスク)、`digest` の設定は 5.2(同)、`search` 区分 16 は 10.1(結合テストで 429 との関係を実測してから。SAA-U-5)、共有プール 16 との取り合いは 10.2(同。HO-83)。契約の値の根拠は S 2.7 のとおりで、本書では見直さない(変更は S の改訂)。

**本書が新しく出す数値**: なし(`search` 区分の上限 16 は S の承認済みの仮値。読み取りクライアントのプール 16 は既存で、Admin と共有する。10.1・10.2)。

### 9.4 OpenAPI の有効化変数の再確認(SAA-P-21。SAPI-P-23・SG2-6。確定(ゲート3。0018 SG3-10)。旧 C-5)

S 7 の「Admin と共有の `LORELEY_API_OPENAPI_ENABLED`」を、実装の事実を確かめたうえで再確認した。**結論: 共有のまま(ゲート3で確定)**。

- 事実(SAA-F-12): `openapi_enabled` は、すでに `api` 共通の `Settings`(`config.py:116`)にあり、`build_config`(`config.py:248`)が `AdminSettings` に詰め替え、`main` が `create_admin_app(…, openapi_enabled=config.admin.openapi_enabled)` に渡している。compose は設定していない(既定の無効)。ただし `config.py:112-116` は「Admin API 固有」の区画コメントの下にある。
- 共有する場合の変更: `build_config`・`main` が、既存の `Settings.openapi_enabled` を Search に渡せる形にする(渡し方は SD' の N-1。`ApiConfig` に `openapi_enabled` を 1 つ足す形で確定。SG3-11)。**設定の置き場を移す必要はない**(Admin への波及もない)。`config.py` の変更に、区画コメント(「Admin API 固有」の下にある)の付け替えが入る。名前・既定・compose は変わらない。
- 別変数にする場合(`LORELEY_API_SEARCH_OPENAPI_ENABLED`): Admin と独立に公開できるが、変数が 2 つになり、既存の `OPENAPI_ENABLED` が実際は Admin だけを指す名前になって紛らわしく、compose・README の更新が要る(S 7 のとおり)。公開の判断は「認証なしの `api` に OpenAPI を出すか」の 1 つで、どちらも同じ公開範囲(BAPI-K-4)なので、共有で足りる。
- 型生成は `app.openapi()` で書き出すので実行時の公開に依存しない(S 7)。書き出しと生成物のコミットの要否は SD'(SAPI-U-10)。

---

## 10. エラー処理・並行性

### 10.1 実行モデル(SAA-P-22)

- **ハンドラは `async def`** で、ブロッキングの OpenSearch 呼び出しを**区分ごとの上限つきでスレッドに渡す**(`BlockingRunner`。Admin と同じ。SAA-F-4)。同期のハンドラ(`def`)は使わない(共通のスレッドプールを枯渇させる。A 2.1。`tests/architecture` が検査する)。
- **`search` 区分を新設**し、上限 **16**(確定(ゲート3。0018 SG3-9。値は仮値のまま)。SAPI-P-38。設定にしない定数)。Search の**すべての**読み取り(SR-1〜SR-5)がこの区分を使う。未知の区分は `BlockingRunner` が例外にするので、`DEFAULT_CATEGORY_LIMITS` への追加が要る。

| 区分 | 使う処理 | 上限 |
| --- | --- | --- |
| `opensearch` | Admin の OpenSearch 読み取り | 16 |
| `crawler` | Crawler への操作 | 4 |
| `probe` | EP-13 の死活確認 | 8 |
| `opensearch_request` | EP-15(任意の GET・HEAD の中継) | 4 |
| **`search`(新設)** | **Search の読み取り** | **16** |

- 区分の上限の合計は 32 → 48(導出。I-156)。区分ごとに独自の `CapacityLimiter` を使うので、複数のリクエストが重なったときのスレッド数の上限は保証しない(C の 8.1 と同じ)。待っている要求はイベントループの上で待ち、スレッドを占有しない。
- **`search` 区分の上限 16 の根拠は弱い**: Admin の `opensearch` 区分(16)に合わせた仮値で、同時実行の抑制が 429 を減らすかは**未確認**(10.8。SAA-U-5)。ゲート3(SG3-9)で、16 のまま進める回答になった。小さくする効果(429 の減少)は実測で確かめていないので、実装時に実測して見直す(HO-83)。

### 10.2 読み取りクライアントとプール(SAA-P-23。確定(ゲート3。0018 SG3-9)。旧 C-3)

**Search は Admin と共有の読み取りクライアントを使う**。Search 専用のクライアント・専用のプール(16)・`create_search_connection` は作らない。

- 共有の読み取りクライアントは `retry_on_status=(429, 500, 502, 503, 504)`・プール 16(`READ_POOL_MAXSIZE`)・タイムアウト 10 秒(SAA-F-3)で、**Search はそのまま使う**。429 の再試行も A 5.6 のとおり(10.3。SG3-5)なので、再試行の設定を分ける理由がなくなった。
- `main` は読み取りクライアントを 1 つだけ作り、Search の Reader(SEP-01・SEP-02 の Reader と、SEP-03 の既存 Reader のインスタンス)と Admin の Reader がそれぞれのインスタンスをこのクライアントに結びつける(3.5)。`closers` に足すものは増えない。
- **プールの取り合い(推測)**: `search`(16)と `opensearch`(16)の最大 32 のスレッドが、プール 16 を共有する(I-156)。opensearch-py は urllib3 のプールを `block=False`(既定)で作るので、プールを超えた分は**待たずに接続を新しく作り、使い終わると捨てる**(SAA-F-3)。**デッドロックはなく、接続の作り直しが増えるだけ**(導出)。Search の負荷が Admin の接続の作り直しを増やしうる点は、専用プールを持たない代わりに受け入れた。実装時に実測し、問題があれば見直す(HO-83)。
- 退けた案: (A) 専用クライアント(`retry_on_status` から 429 を除き、プールを分ける)。専用クライアントの主な理由は 429 を再試行しないことだったが、SG3-5 で 429 を再試行する回答になり、その理由がなくなった(0018 SG3-9 の「前提の組み直し」)。ユーザーは共有を選んだ(回答の理由の記述は 0018 になく、これ以上の根拠は本書では推測しない)。(B) 区分を小さく(例 8): 429 を減らす効果が未確認なので採らない(SAA-U-5)。

### 10.3 429 の扱いと A 5.6 の整理(SAA-P-24。確定(ゲート3。0018 SG3-5)。旧 C-4。SAPI-U-1 は解決・I-149 は解消)

- **Search の動作**: OpenSearch の 429 は、A 5.6 のとおり**サーバー側で 2 回再試行**(待ちなしの即時。共有の読み取りクライアントの既存の設定。`OPENSEARCH_MAX_RETRIES`)し、それでも 429 なら 503 `unavailable`・`retryable=true` で返す(S 6.2。SAPI-P-18)。クライアントは数秒後に再試行する。
- **A 5.6 との差はない**: Admin と同じ。A の改訂は要らない(HO-86 は取り下げ。14.8)。
- **未確認のリスク(推測)**: opensearch-py の再試行は待ちなしで即時に繰り返す(導出。SAA-F-3)。429(サーキットブレーカー)は回復に数秒かかる(0004 B-4。実測は「数秒で回復」まで)ので、**即時の再試行は同じ重い要求(本文のハイライト)を 2 回繰り返し、429 が増える・メモリの圧迫を悪くしうる**。連続したハイライトの要求で 429 が集中するか、再試行が 429 を減らす・増やすかは**未実測**(10.8。SAA-U-5)。Admin でも即時の再試行が効果的でない可能性は、HO-88(再試行の設計を別に調べる候補)で扱う。

### 10.4 タイムアウトと所要時間(見積もり。いずれも導出または実測の範囲)

- **OpenSearch のタイムアウト**: 10 秒(接続・読み取りそれぞれ)。読み取りのタイムアウトは再試行しない(遅いのか止まっているのかを区別する)。接続エラー(接続のタイムアウトを含む)と 429・500・502・503・504 は 2 回まで再試行(A 5.6。S 2.7。BAPI-P-12。429 も再試行するのはゲート3(SG3-5)の回答)。
- **検索に OpenSearch の `timeout`(リクエスト本体の引数)は使わない**: 使うと `timed_out=true` の部分結果が返りうるが、Search は部分結果を返さない(SAPI-P-6)ので 503 にするだけで、クライアントの 10 秒のタイムアウトで足りる(`timed_out` の検査は残す)。**クライアントが 10 秒で切った後も OpenSearch 側の処理は続きうる**(推測。取り消さない)。重いハイライトが残ると、後続の要求の 429 の一因になりうる。
- **リクエスト全体の期限は設けない**(SAPI-P-39。#72。HO-77)。1 リクエストの最悪値は計算値で、保証ではない:

| 読み取り | 通常(実測) | 失敗時の最大(計算値。保証ではない) |
| --- | --- | --- |
| SR-1(検索) | ハイライトなしで 5 MiB 級 1 件 40〜60 ms、ありで 60〜200 ms。20 件で約 1.2〜3.7 秒(1 件あたり日本語約 65 ms・ASCII 約 125〜185 ms)。`limit=100` で全件が 5 MiB 級の最悪ケースは外挿で約 12〜19 秒(ASCII)→ 10 秒のタイムアウトで 503 | **1 回の読み取りは最大約 30 秒**(各試行は最大 10 秒。接続エラー・429・500・502・503・504 は 2 回再試行するので 10 秒 × 3 試行。読み取りのタイムアウト自体は再試行しない。接続拒否は即時。導出) |
| SR-2(取得) | 5 MiB 級で 125〜170 ms | 同上(最大約 30 秒) |
| SEP-03(SR-3〜SR-5) | 測っていない。Admin の EP-01 の最大 907 ms(クロール中)と同じ桁の見込み(推測) | 直列(3.4)で、最初の失敗で打ち切る。**1 つの読み取りの上限 = 1 試行 10 秒 × 3 試行 = 約 30 秒**(接続エラー・429・5xx は 2 回再試行する。読み取りのタイムアウトは再試行しない。導出)。**3 つの読み取り(SR-3・SR-4・SR-5)がすべてこの上限に近いと約 90 秒**(理論上で、通常は起きない)。これは Nginx の `proxy_read_timeout` 90 秒と同じで、**Nginx の 504(HTML。A 5.2 の JSON 形式から外れる)が先に出うる**(SAA-F-9)。リクエスト全体の期限は #72 の対象(HO-77。SAPI-P-39) |

### 10.5 入力・応答サイズの制限(SAA-P-25)

| 方向 | 項目 | 値 | 出所 |
| --- | --- | --- | --- |
| 入力 | URL(リクエスト行) | Nginx は約 8 KiB で 414(実測)。api 側(uvicorn・h11)は 16 KiB が目安で、超えたときの応答は未確認(SAA-U-8) | 0004 B-8・A-7、SAPI-P-14 |
| 入力 | `q`・`source_ids`・`limit`・`offset`・`max_length` | S 2.7 の契約値 | S |
| 入力 | リクエスト本文 | GET の本文は読まない(S 2.4)。Nginx は 2 MiB 超を 413(HTML)にする | S 2.4、SAA-F-9 |
| 出力 | SEP-01 | `limit` ≤ 100 件。`digest` は 1 断片 300 コードポイント × 3 断片で、`limit=100` のとき、日本語中心(1 文字 3 バイト)の見積りで約 270 KB、4 バイト文字では約 360 KB(`digest` だけの値。JSON のエスケープでさらに増えうる。S 2.7・6.4 R-1)。`summary` は切らない(上限なし。S 6.4 R-2)。**応答全体のサイズの上限・`limit` の追加の制約は設けない**(`digest` に上限ができ、残る `summary` は Indexer の出力の問題(HO-80)で API 側で切らない(SAPI-K-9)ため。案) | SAPI-P-3 |
| OpenSearch → api | SEP-01 の `highlight` | 断片が本文全体になると、1 ヒットで本文全体の大きさ(既定の上限で約 5 MiB。3 ヒットの応答で約 15.7 MB、5 MiB の漢字 20 件で約 100 MiB。SAPI-F-5)。**api 側で読み込みの上限を設けない**(案。SEP-02 と同じ)。この量は 5.4 の切り出しでは減らない。`limit=100` の全件が 5 MiB 級なら、api は約 500 MiB 級の JSON を一時的に持ちうる(外挿・未測定。GitHub Issue #98) | SAPI-P-3、SAA-P-25 |
| 出力 | SEP-02 | `content` ≤ 100,000 コードポイント(約 300 KB) | S 2.7 |
| 出力 | SEP-03 | 全件(数十件の見込み。10,000 件超は 503) | S 5.3 |
| OpenSearch → api | SEP-02 の `_source` | 既定で約 5 MiB。**api 側で読み込みの上限を設けない**(案)。`MAX_CONTENT_BYTES` を上げる運用は前提外(6.1) | SAA-P-25 |

### 10.6 障害時の動作と応答への写像(SAA-P-26)

部分結果は返さない(SAPI-P-6・P-32)。結果の正本は S 6.2 で、ここは**実装の方針**。

| 障害 | Reader の結果 | 応答 | 補足 |
| --- | --- | --- | --- |
| OpenSearch の停止・名前解決の失敗・接続拒否 | `Failed`(`unavailable`) | 503 `unavailable`・`retryable=true` | 接続エラーは 2 回再試行の後 |
| 接続のタイムアウト | `Failed`(`timeout`)(`is_timeout` が接続のタイムアウトも `timeout` に分類する。`failure.py`) | 同上 | 接続エラー型なので 2 回再試行の後。分類は `timeout` だが応答は `unavailable` と同じ 503 |
| 読み取りのタイムアウト(10 秒) | `Failed`(`timeout`) | 同上 | 再試行しない |
| **429**(サーキットブレーカー) | `Failed`(`unavailable`) | 同上 | 2 回再試行の後(10.3。確定(ゲート3。0018 SG3-5)) |
| 5xx(500・502・503・504) | `Failed` | 同上 | 2 回再試行の後 |
| HTTP 200 の部分的な失敗(`timed_out=true`・`_shards.failed>0`・形の異常)、`mget` の文書ごとの `error` | `Failed` | 503 | 部分結果として返さない(既存の応答検証。AAA-P-39 と同じ) |
| 一覧の行で、契約で非 null の項目が読めない(7.1・8.5) | `derivation` が判定し、`services` が行を除外して ERROR ログを出す(Reader は Search の応答の契約を知らない) | 200(その行だけ `items` から除外) | ERROR ログを出す(確定(ゲート3。0018 SG3-3)。11.2)。`total` は除外前のまま |
| SEP-02 で、契約で非 null の項目が読めない文書(7.1) | 形の異常 | 503 | ERROR ログを出す(`document_id`・`source_id`・項目名だけ)。確定(ゲート3。0018 SG3-27。SAA-P-17 (b)) |
| **OpenSearch が 400 を返す**(`max_clause_count` 超過・`max_result_window` 超過など。SEP-01・02・03 とも) | 既存どおり `Failed`(`failed_from_exception` が分類する) | **503 `unavailable`・`retryable=true`** | 確定(ゲート3。0018 SG3-4)。入力検証で防ぐ(`q` の上限・`offset + limit`)。防げなかったものは想定外で、ERROR ログ(`error_type` と操作名だけ。クエリを出さない)で知らせる。入力起因でも `retryable=true` になる(S 6.4 R-7) |
| インデックス(エイリアス)が無い(404 `index_not_found`) | `Failed`(`unavailable`) | 503 | `opensearch-init` が完了してから `api` を起動する(compose の `depends_on`。A 8)ので、通常は起きない |
| 想定外の例外 | — | 500 `internal_error` | 外側の middleware が吸収し、クラス名と送出元だけをログに出す(A 5.5) |

- **400 の扱いは Admin と同じ**(SAA-F-5。確定(ゲート3。0018 SG3-4))。既存の `failed_from_exception` は 400(`RequestError`)も `Failed`(→ 503)にして `error_type` をログに出す。Search はこれをそのまま使い、400 だけを 500 にする専用の例外(`QueryRejectedError`)・`guarded_search` は作らない(400 を含め 503 に統一するため)。SEP-02 は `reading.fetch_documents` を再利用する(3.5)。SEP-01 は `guarded_read` で包む。ログに残すのは `error_type` と操作名だけ(クエリを出さない)。バグによる想定外の例外だけが 500 `internal_error`。
- 文書の取得で `found=false` は 404 `document_not_found`(失敗ではない)。
- クライアントの再試行は、503 `retryable=true` を数秒後に再試行する(S 6.2。サーバー側の再試行(接続エラー・429・5xx を 2 回)の後)。

### 10.7 Admin API・`/healthz` への影響

12 章。要点: Search の遅延・失敗・大きな応答は、`search` 区分(上限 16)に閉じる。**読み取りクライアント(プール 16)は Admin と共有**するので、プールの接続の作り直しを通じた影響は残る(10.2。HO-83)。`/healthz` は何も呼ばない `async def` で影響を受けない。

### 10.8 大きな文書のハイライトの連続と 429(実測の事実と未確認)

実測(0004 B-4。ヒープ 512m・1g):

- 5 MiB 級の文書を 1 件以上ハイライトする検索を、**待ちなしの連続ループ**で送ると、親ブレーカーの 429(`circuit_breaking_exception`。`durability: TRANSIENT`)が多発した(512m で 733 リクエスト中 685 件)。数秒で回復し、ヒープを増やしても連続ループでは解消しなかった。
- **1 秒に 2 リクエストの間隔なら 0 件**(512m・1g とも)。**有効だったのは連続送信の間隔だけ**。
- **同時 4・8 の試行は、429 の増減に決定的な傾向がなかった**。同時実行の抑制が 429 を減らすかは**未確認**(SAA-U-5)。
- **ハイライトなし**の `mget`(全 `_source`)の連続ループは 429 が出なかった(全 `_source` の取得を 3 回続けた直後に出た例はある)。記録(0004 B-4)にあるのはこの `mget` だけで、**「本文を `_source` から除く検索 + ハイライト」の連続ループの記録はない**。SEP-01 は常に `content` を除外し、かつハイライトを付ける形なので、この形の連続は 429 の対象と見るべき(ハイライトは `_source` の絞り込みと独立に本文から作られるため、除外しても負荷は変わらない見込み。推測)。

**採る対策**: 429 は A 5.6 のとおり 2 回再試行し(即時。効果は未確認)、それでも 429 なら 503 `unavailable`・`retryable=true` で返し、クライアントが数秒後に再試行する(S 6.2。SAPI-P-18。確定(ゲート3。0018 SG3-5))。**採らない対策**とその理由:

| 対策 | 採らない理由 |
| --- | --- |
| API 側の全体のレート制限・人工的な待ち | 通常の検索まで遅くする。5 MiB 級の文書が複数ヒットして連続で検索されるときだけ起きる(推測)ため、費用に見合わない |
| `search` 区分を 1〜2 に絞る | 効果が未確認(同時 4・8 に傾向なし)。通常の検索のスループットを下げる |
| ハイライトの件数・`limit` を減らす | `limit` の上限はユーザー決定(100。0005 D1)。`digest` の断片は API 側で 300 コードポイントに切る(SAPI-P-3)が、これは応答の大きさを抑えるだけで、OpenSearch のハイライトの負荷(429 の原因)は減らない(5.4)。負荷の扱いは GitHub Issue #98 |
| OpenSearch のヒープを増やす | 連続ループでは解消しなかった(実測)。運用の調整として別に扱える |
| サーバー側での待ちを入れた再試行 | A 5.6 の再試行(即時。2 回)に待ちを足す変更は、Admin にも及ぶので別の設計(HO-88)。効果は未確認 |

---

## 11. セキュリティの境界とログ

### 11.1 前提と境界(SAA-P-28。整理だけで、決めない)

- **認証なし・信頼環境の前提を引き継ぐ**(SAA-K-5。SAPI-K-17。A 2.3・BAPI-K-4)。`web` はホストへ `127.0.0.1:8090` だけに publish し(`deploy/compose/compose.yaml`)、`api` は publish しない(SAA-F-10)。Search API は読み取りだけで、データを変える操作がない。
- **Admin の破壊的操作との関係**(BAPI-U-3・U-8。HO-49。HO-76。#12): 同じ入口(`web` の `/api/`)から、Search だけでなく Admin の破壊的操作(クロール起動・削除・ロック解放・EP-15 の任意の GET)にも届く。Search を広い範囲(社内ネットワークなど)へ公開する運用にすると、Admin の操作も同じ範囲に出る。**本書はこれを変えない**(公開範囲を絞る方法は未決。HO-76・#12)。選択肢の整理だけ(決めない): (1) 現状維持(`127.0.0.1` のみ)、(2) Nginx で `/api/admin/` を別扱いにする(Search だけ公開する構成。`/` と Search View の配置・BAPI-U-4 と合わせて決める)、(3) 認証の追加(#12)。
- **Origin 検査・CORS は入れない**(承認済みの案(ゲート1。G1-6(d))。SAPI-P-10)。Search は GET だけで同一オリジンから呼ぶ。DNS rebinding で読み取り結果が読まれるリスクは、Admin と同じ受け入れ済みのリスク(BAPI-U-8。HO-41 の注意書き)。MCP の Origin 検証は MCP の設計(HO-81)。
- **将来の認証の適用箇所**(導出。決めない): 外側のアプリ(`create_app`)に 1 か所の ASGI の仕組みを置けば、Admin・Search のサブアプリに同じく効く(サブアプリは外側の内側にある)。Nginx(リバースプロキシ)で認証する案もある。**ACL(文書ごとのアクセス制御)**は、フィルタ句を作る関数を 1 つ足す位置(4.10)に入る(`acl` は Schema の予約項目で、MVP では書かれない)。MCP が同じサービス層を使う場合は、認証の主体を MCP から渡す必要がある(2.4。MCP の設計)。
- **任意の DSL を受けない**(SAA-K-3)。OpenSearch の本文はサーバー側のコードだけが作る。`q` は構文なしのプレーンテキストとして扱い(SAPI-K-20)、`q` の記号が演算子・フィールド指定・ワイルドカードにならない(`multi_match` の `query` 文字列。`query_string` は使わない)。
- **テキスト項目は非信頼**(SAPI-P-44)。`title`・`digest`・`summary`・`content`・`description` は HTML ではないプレーンテキストで、表示側がエスケープする。AI エージェントに指示として扱わせない(MCP の設計)。API はテキストを加工しない(サニタイズしない)。
- **`list_sources` の除外項目**(S 5.2): 8.4 の 2 段で担保する。単体テストで、応答のキーの集合が S 5.2 の項目だけであること(`schedule_cron`・TTL・`connector_config` などが無いこと)を固定する(13.1)。

### 11.2 ログとエラー(SAA-P-29。SAA-K-6 の具体)

| 出す | 出さない |
| --- | --- |
| アクセスログ: メソッド・**ルートのテンプレート**(`/api/search/v1/documents/{document_id}`)・ステータス・所要時間(外側の middleware。SAA-F-11) | **アクセスログと 4xx の応答・ログ**に、`q`・`source_ids`・`document_id`・`offset`(クエリ文字列と実際のパス) |
| **行の除外・SEP-02 の形の異常の ERROR ログ**(7.1・8.5): `document_id`(索引の `_id`)・`source_id`(読めたとき)・読めなかった項目名だけ(案。項目・層(`services`)は 0018 の回答にない設計案) | 読めなかった値・`q`・`source_ids`・本文・秘密情報・例外の文字列 |
| OpenSearch の失敗: 固定の操作名(例 `documents.search`)・分類(`timeout`/`unavailable`)・例外のクラス名・整数のステータス、400 のときだけ `error.type`(`[a-z_]{1,64}` に限る) | OpenSearch へのリクエスト本文(`q`・**ハイライトの目印**を含む)・応答の本文・ハイライトの断片・例外の文字列(`root_cause` の理由・リソース ID を含みうる) |
| — | **ハイライトの目印とその乱数**(5.2)。ログ・エラー応答・`digest` に出さない(`digest` からは 5.4 で除く。残るとプレーンな文字列でなくなる)。本文は要求より前に索引されていて、目印は要求ごとに変わるので、仮に漏れても本文側で狙って一致させることはできない(導出) |
| 想定外の例外: クラス名と送出元(ファイル:行・関数名) | 例外のメッセージ・入力値 |
| 起動時の失敗: 環境変数名と違反の種別 | 値・パスワード |

- **`q` は OpenSearch のリクエスト本文に入る**。opensearch-py は失敗したリクエストを WARNING・DEBUG でログに出すことがあるため、`opensearch`・`opensearchpy`・`opensearchpy.trace`・`opensearchpy.helpers`・`urllib3` のロガーを ERROR 以上に固定する既存の設定(`configure_logging`。SAA-F-11)が、Search でも `q` の漏れを防ぐ。`LOG_LEVEL=DEBUG` でも同じ。**テストで、DEBUG・実際の接続失敗・400・429 のときに、`q` の標識(センチネル文字列)・パスワードがログ・エラー応答に出ないことを確かめる**(13.5。Admin の `test_secret_output` と同じ流儀)。
- **`web`(Nginx)のアクセスログには `q` が残りうる**: `apps/web/nginx/default.conf` に `access_log` の指定がなく(SAA-F-19)、公式イメージの既定でリクエスト行(クエリ文字列を含む)が標準出力に出ると**推測**する(要確認)。`api` のログの規則(上記)は Nginx に及ばない。Nginx の設定変更は本書のスコープ外のため申し送りにする(HO-93)。
- エラー応答の `message` は固定の英語文で、入力値・例外のメッセージを含めない(A 5.2)。`details` に入力値を載せない(S 2.4)。
- 404 `document_not_found` のログ・応答にも `document_id` を出さない(固定文)。**4xx の応答・ログとアクセスログには出さない**。
- **A 5.2・5.5 との関係(案。解釈)**: A はエラー応答・アクセスログ・想定外の例外のログに入力値(実際のパス・クエリ・本文)を出さないとする。除外・形の異常の ERROR ログは、それらとは別のログで、索引の `_id`(64 桁の 16 進で内容を持たない識別子)だけを出す。SEP-02 の `document_id` はクライアントが渡した値と同一だが、**ERROR ログに限り**出し、4xx や応答には出さない。

---

## 12. ヘルスチェックとの関係

- **`/healthz` は変えない**。`async def` で何も呼ばない(OpenSearch・Crawler・Indexer に到達しない)ので、スレッドを使わず、Search の遅延・失敗に影響されない(SAA-F-18。A 6 章)。Search の追加で `/healthz` の実装・ヘルスチェックの設定は変わらない。
- **Search の死活は `/healthz` に含めない**(導出)。OpenSearch が止まっていても `api` は healthy のまま(Admin と同じ)で、Search は 503 を返す。Search 専用の死活確認は作らない(必要になれば Admin の EP-13 の `opensearch` の確認(`cluster.health`)が代わりになる)。
- **検索負荷が Admin API・`/healthz` に与える影響の抑え方**:

| 影響の経路 | 抑え方 | 区分 |
| --- | --- | --- |
| スレッドの占有 | `search` 区分(上限 16)に閉じる。`opensearch` 区分(Admin)と分かれる(10.1) | 設計 |
| 接続プールの奪い合い | **共有のプール(16)のまま**。区分 16 と合わせて最大 32 のスレッドが取り合い、プールを超えた分は接続を作り直す(10.2。確定(ゲート3。0018 SG3-9)。実装時に実測。HO-83) | 導出・未確認 |
| OpenSearch の 429 | Search の読み取りが 503 になる(Admin の読み取りも同じ OpenSearch・同じクライアントを使うので、OpenSearch 自身の負荷は共有)。Search の 429 の再試行(2 回。即時)は同じ負荷を増やしうる(未確認。10.3。HO-83・HO-88) | 推測・未確認 |
| **GIL・メモリ**(5 MiB 級の JSON の読み込みを複数同時に) | **未測定**。JSON の読み込みは `search` 区分のスレッドで動くが、GIL をイベントループと共有するため、`/healthz` の応答が遅れうる(推測)。メモリは 6.3 の見積もり。SEP-01 の断片が本文全体になる場合も、OpenSearch の応答の読み込みは同じだけ要る(5.4)。`digest` の切り出し(SAPI-P-3)で、応答の JSON 化とクライアントへの送信の負荷は減る(実測。SAPI-F-5) | **推測・未確認**(SAA-U-10) |

- 起動時に OpenSearch へ接続しない(Admin と同じ。C 8.4)。`api` の起動順は変わらない(compose の `depends_on`)。エイリアスは `opensearch-init` が作る。

---

## 13. テスト方針

テストの配置・ファイル名・偽物は SD'。ここでは観点と方法を決める(コードはない。SAA-P-31)。

### 13.1 単体テスト

偽物: 生の OpenSearch クライアントの偽物(台本つき。`tests/fakes/fake_opensearch_client.py`)、Reader の偽物(`in_memory_readers.py` に倣って Search 用を足す)、時計・実行制御の偽物。

| 対象 | 観点 |
| --- | --- |
| クエリの組み立て(純粋関数) | 4.2 の 2 つの形が**辞書として一致**する。`q` ありで `must` がある・なしで `must`/`should` がない。`zero_terms_query` がない。`source_ids` あり/なしの `filter`/`match_all`。`from`・`size`・`track_total_hits`。並び順がキーワードの有無で切り替わり、末尾が `document_id`。ハイライトの設定が定数表どおりで、`pre_tags`・`post_tags` が渡した目印そのもの(キーワードの有無を問わない) |
| ハイライトの目印(5.2) | 作る関数: 開始と終了が U+E000・U+E001 で始まり、同じ 16 桁の小文字 16 進が続く。呼ぶたびに違う値になる(2 回で一致しない)。サービス: 1 回の検索で 1 回だけ作り、同じ目印を本文の組み立てと `digest` の組み立ての両方に渡す(固定の目印を返す偽物で確かめる) |
| `q` の処理 | 前後の全角空白のみ → キーワードなし。NFD(`カ` + 結合の濁点)→ NFC に直る。NFC 後の長さの境界(256 / 257 コードポイント)。**NFC で長さが変わる入力**(結合文字が合成されて短くなる)で、NFC 後に判定されること。記号のみは通す(0 件。API は判定しない)。`ー` |
| `digest` の組み立て | `highlight.content` なし/`null`/配列でない → `[]`。断片の件数・並びが変わらない。5.4 の規則の各分岐: 300 以下はそのまま(目印だけ除く)・目印なしで 300 超は先頭 300・当たりが中央・当たりが先頭付近/末尾付近(端で寄せて 300 を保つ)・当たりが 300 以上(当たりの先頭から 300)・終了の目印がない・2 つ目の当たりが窓の外。**境界値**: 目印を除いた長さ(`len(plain)`)が 300(そのまま)と 301(切り出す)。当たりの長さ `h` が 299・300・301(299 は中央に置く。300・301 は当たりの先頭から)。`start` がちょうど 0 になる位置と、ちょうど `len(plain) − 300` になる位置(寄せの前後で 1 ずれた位置も)。目印だけの断片(開始と終了の目印だけ → `""`)。終了の目印だけがあり、開始の目印がない断片(先頭から 300)。最初の開始の目印と終了の目印の間に別の目印がある断片(`e` が目印をすべて除いた座標になる)。どの分岐でも、結果が 300 以下で、**その要求の目印**(渡した開始・終了の目印の文字列)を含まず、その要求の目印を除いた断片の連続した部分文字列であること。**本文に U+E000・U+E001 の文字そのもの・他の要求の目印(乱数が違う)が含まれる**ときに、窓がずれず、それらが除かれずに結果に残ること(除くのはその要求の目印と完全に一致する文字列だけ)。サロゲートペア(非 BMP 文字)・結合文字を含む断片のコードポイント単位の長さ。空の断片 |
| 応答の契約 | `digest` の各断片が 300 コードポイント以下であること(応答モデルを通した後。S 2.7) |
| 取得の切り出し | コードポイント単位(サロゲートペア・結合文字を含む本文)、`offset` = 全長・全長 + 1・int64 の最大・本文が空・`extract_failed`・`truncated`・`next_offset` |
| `index_status` と `content` の組み合わせ(SEP-02) | `indexed` で `content` が欠落・`null`・型違い → 形の異常(503 + ERROR ログ。値・本文を含まない)。`extract_failed` で索引に `content` があっても `content=null`。未知の `index_status` で `content` が文字列(切り出す)・欠落・`null`(`content=null`・`total_length=null`)・型違い(503)。`indexed` で空文字は 200 |
| 文書の読み方 | `_source` の欠落と `null` が同じ(`url`・`path`・`summary`・`source_updated_at`・`title`)。**一覧の行で非 null の項目(SEP-01 の `source_id`・`index_status`、SEP-03 の `connector_type`・`status`)が欠落・型違い → その行だけ除外**(ほかの行は返る。`total` は除外前のまま。ERROR ログに `document_id`・`source_id`・項目名だけが出て、値・クエリは出ない)。SEP-02 で非 null の項目が欠落 → 形の異常(503。ERROR ログに `document_id`・`source_id`・項目名だけ。確定(SG3-27)) |
| SEP-03 | 応答のキーが S 5.2 の項目だけ。`last_crawl.status` が保存値(`stalled` を返さない)。0 件。読み取りの失敗(SR-3・SR-4・SR-5 のどれか)→ 503・打ち切り |
| 失敗の写像 | 429・5xx・タイムアウト・接続エラー・部分的な失敗・400(→ 503。SEP-01・02・03 とも。確定(ゲート3。0018 SG3-4))・形の異常の各写像(10.6)。**429 のとき OpenSearch への呼び出しが 3 回**(最初 + 再試行 2 回。A 5.6。ローカルの HTTP スタブ `local_http_server` で本物の opensearch-py を通して、リクエスト数を数える。確定(ゲート3。0018 SG3-5)) |
| サービスの境界 | サービスが `fastapi`・`starlette`・`common.http` を import しない(13.9) |

### 13.2 契約テスト

- **S の JSON の例**(3.7・4.6・5.4 の 15 ブロック)を、応答モデルに通して往復(検証 → JSON)し、キー・`null`・型が一致する。S の例を直したときに落ちる。
- **フィールドの型**: 4.2 の本文から `multi_match.fields`・`highlight.fields`・`terms`・`sort` の項目を集め、`infra/opensearch/schema/search-index.json` と突き合わせる(`title`・`summary`・`content` は `text` で `index_options: offsets`、`source_id`・`document_id` は `keyword`、`source_updated_at` は `date`)。マッピングを変えると落ちる。**既存の `EXPECTED_FIELD_TYPES` は `keyword`・`date` の型だけで、`text` 型と `index_options` の検査はない**ので、これは表への項目の追加に加えて**検査の追加**になる(`multi_match.fields` の `^<重み>` の除去、`highlight.fields` の収集、`sort` の `_score` の除外を含む。SD' 6 章 6)。
- **`max_clause_count` の静的な検査**: `len(フィールド表) × 256 + 1 < 1,024`(4.9)。フィールドを足すと落ち、`q` の最大長の再検証を促す。
- **数値の一致**: 契約・設定の仮値の定数が、S 2.7 の表(テストに写した期待値)と一致する(9.3)。
- **SEP-03 と Admin**: 8.3。同じデータで `document_count`・`last_completed_at`・`last_crawl` が一致する。

### 13.3 結合テスト(実 OpenSearch。SAA-P-31。確定(ゲート3。0018 SG3-19)。旧 C-11)

**既存の流儀に載せる**: Admin API の結合テストは、`tests/integration/api/`(pytest。compose のプロジェクト名 `loreley-it`)で、compose で起動した実 OpenSearch・Indexer・Crawler・api・web に対してホストから実行する(`scripts/run-api-integration-test.sh`。SAA-F-13)。Search は同じ `api` プロセスなので、**同じスタックに Search のシナリオを足す**(確定。専用の起動スクリプト・ディレクトリを増やさない)。ポートは `9200`(OpenSearch)・`8000`(Indexer)・`8001`(Crawler)・`8080`(api)・`8090`(web)の固定を共有し、**結合テスト同士は同時に実行できない**(排他ロック)。実行前に 9200 の占有(別プロジェクトの Fess など)を事前確認し、**他のコンテナは止めない**(スクリプトは相手を表示して中止する)。実行の手順・結果の記録は既存の README・テスト結果の文書に従う。

| 観点 | 内容 |
| --- | --- |
| 文書の用意 | **合成した文書を、テストが検索インデックスのエイリアスへ直接書く**(テスト側の書き込み。アプリの書き込み経路ではない。専用の `source_id` を使い、終了時に消す)。理由: 結合テスト用の compose は原本の上限を 64 KiB に絞っている(`MAX_RAW_BYTES`)ため、**5 MiB 級の文書は実パイプラインでは作れない**。`extract_failed`・要約なし・日本語・ASCII の長文・句読点なしの連続を作れる。加えて、実パイプライン(Crawler → Indexer)で 1 件登録して検索できる**スモーク 1 本**を置く |
| クエリの意味 | AND・`cross_fields`・フレーズ加点が、0004 B-6 の観察と同じ向きに動く(日本語の `東京都` と `京都`、`経理 手順`)。キーワードなしの並び(`source_updated_at` 降順・日付なしは末尾・同点は `document_id`)。`source_ids` の絞り込みと存在しない ID。`total` が 10,000 超でも正確。`offset + limit` = 10,000 は 200、10,001 は送信前に 400 |
| ハイライト | `digest` がその要求の目印・強調の印を含まないプレーンな文字列(本文自体にある U+E000・U+E001 は残る)で、本文の連続した部分文字列。各断片が 300 コードポイント以下。`extract_failed` は `[]`。キーワードなしで本文の先頭。通常の日本語・英語の断片は切り出し前と同じ(300 以下)。本文に U+E000・U+E001 を含む文書でも当たりが窓に入る。`_source.includes` と `highlight` の併用(SAA-U-7) |
| 取得 | 全文の取得・範囲・`offset` が範囲外・`extract_failed`・存在しない ID は 404 |
| SEP-03 | OpenSearch を直接読んで独立に計算した `document_count`・`last_completed_at` と一致。Admin の EP-01 と一致 |
| 障害系 | OpenSearch の停止で 503(`retryable=true`)。Admin API が影響を受けない(Admin の EP は OpenSearch が止まれば 503 だが、Crawler・Indexer の停止は Search に影響しない)。障害系は既存の `LORELEY_IT_ALLOW_COMPOSE_CONTROL` の安全策に従う |

### 13.4 Admin との共存の検証(同じ `api` プロセス)

- 外側のアプリを組み立てるテスト(`build_app` に偽物を渡す。外部に接続しない)で、**Admin と Search の両方のサブアプリが同時に応答する**: `/api/admin/v1/…` と `/api/search/v1/…` の代表的なエンドポイントが 200、未定義のパスが各 API の JSON の 404 `not_found`、`/healthz` が 200。`Cache-Control: no-store`・エラー形式・末尾スラッシュの 404 が両方で同じ。
- **OpenAPI の分離**: 既定で両方とも公開されない。有効にすると `/api/admin/v1/openapi.json` と `/api/search/v1/openapi.json` が別の内容(混ざらない)。対話型ドキュメントは常に無効。
- **Admin の既存のテストが変更なしで通る**(Admin のコードに変更を加えない構成の確認。8 章で (b) を採るときは Admin のテストの import だけ変わる)。
- **負荷の分離**: `search` 区分の上限(16)まで実行を塞ぐ偽物で Search を飽和させても、`/healthz` が 200 を返し、Admin の `opensearch` 区分の読み取りが進む。

### 13.5 異常系

| 観点 | 内容 |
| --- | --- |
| OpenSearch の失敗 | 429・500・502・503・504・接続拒否・名前解決の失敗・読み取りのタイムアウト → 503。429 は再試行 2 回の後に 503(呼び出し 3 回)。**400 → 503**(SEP-01・02・03 とも。ERROR ログに `error_type` と操作名だけ。確定(ゲート3。0018 SG3-4)) |
| 入力 | S 3.6・4.5 の対応表の全行(未知のパラメータ・`source_ids[i]` の形式・件数・`limit`・`offset`・`offset + limit`・`max_length`・`document_id`)。違反がすべて返ること・並び(S 2.4) |
| 欠落・`null` | `_source` の欠落と `null`(7.1)。応答の形の異常(`hits` が配列でない・`found` が真偽値でない)→ 503。非 null の項目が読めない行 → 除外(7.1・8.5) |
| 機密 | 11.2 のとおり、アクセスログ・4xx・エラー応答に `q`・`source_ids`・`document_id`・パスワードが出ない(DEBUG・実接続失敗・429・400)。除外・形の異常の ERROR ログは、値・クエリ・本文・秘密情報を含まない(`document_id` と項目名だけ) |

### 13.6 長文

| 観点 | 内容 |
| --- | --- |
| 5 MiB 級の本文(日本語・ASCII。当たりを先頭・中央・末尾) | 検索(ハイライトあり)・取得・切り出しが**機能として**成功する(200 か、429 由来の 503 `retryable`)。所要時間の合否は設けない(参考値として記録。実測値は 6.3・10.4 と比較) |
| 区切りのない長い連続(漢字のみ・ひらがなのみ・カタカナ連続・空白なしの ASCII。当たりを先頭・中央・末尾・キーワードなし) | **`digest` の各断片が 300 コードポイント以下**で、当たりの語が断片に含まれ(キーワードあり)、本文の連続した部分文字列であること。キーワードなしは本文の先頭 300。応答が壊れない。5 MiB 級の本文で、応答の大きさ(`digest` の切り出しで本文の大きさに比例しなくなること)を**記録**する(合否の基準は置かない) |
| 5 MiB 級 + キーワードなし + ハイライト、`limit=100` の最悪ケース | 所要時間・429 の有無を**記録**する(SAA-U-4。実測済み。S の SAPI-U-11・U-14)。合否の基準は置かない |

### 13.7 `q` の扱い

NFC(NFD の入力が当たる)、NFKC にしない(半角カナ・全角英数が変わらない)、全角空白のみ、記号のみ(200・0 件。全件にならない)、`ー`、256 / 257 コードポイント(NFC 前後で境界をまたぐ入力)、空文字・未指定(キーワードなし)、結合文字・絵文字(`max_clause_count` に当たる最大長の入力で OpenSearch の 400 → 503 になるか。SAA-U-6)、SQL・DSL 風の文字列(`"{"`・`*`・`field:value`)がそのまま語として扱われ、演算子にならないこと。

### 13.8 検索品質の評価方法(別タスク。SAA-P-32。SAA-K-7)

- **指標**: Recall@10 と MRR(PD の評価の方針)。**品質目標・合格基準・調整値(重み・`fragment_size` など)は本書で確定しない**(根拠となる評価データがないため。SAA-K-7)。
- **評価データセットの作成は別タスク**。本書が用意するのは、評価ができる**入口**だけ: (1) クエリの組み立て関数が公開の純粋関数で、評価用スクリプトが同じ関数で本文を作れる(4.1)、(2) フィールドと重み・ハイライトが定数表 1 か所で、差し替えて比較できる(4.3)、(3) 検索の実行は読み取りだけで、評価が本番のデータを壊さない。
- 評価の結果で見直す対象: 重み(3/2/1)・フィールド・アナライザ(HO-74)・AND/OR・フレーズ加点・2 キーか 3 キーか(4.8)・`digest` の設定(5.2)。

### 13.9 アーキテクチャテストの追加(SD' で詳細。SAA-P-33)

既存の `tests/architecture/` と `tests/contract/` の固定値が、`search` の追加で更新を要する(SD' の予約範囲 I-160〜169 で扱う)。

- 許可表(`FEATURE_PACKAGES` に `search` を足す。`build_allowed` の `main`・`config` の行、`test_the_allowed_table_is_fixed` の期待値の更新)。**`search` が `admin` を import しない・`admin` が `search` を import しない**ことの検査。
- サービス層が `fastapi`・`starlette`・`common.http` を import しないこと(2.3。確定(ゲート3。0018 SG3-12))。
- 読み取り専用の検査: Search 用 Reader を `READER_FILES` に登録し、Protocol と実装の公開メソッドの一致・書き込みを表す語を含まないことを検査する(3.5)。`ReadOnlyOpenSearch` の公開メソッドの集合が 7 つのまま(SAA-P-4)。
- ルート関数がすべて `async def`・`openapi_url` を明示(`test_http_rules`)。
- `anyio`・`urllib3`・`opensearchpy` の所有者(R5)は変わらない(Search は import しない)。
- ログ呼び出しの AST 検査(`tests/common/test_logging_calls.py`)は `src/loreley_api` 全体を `rglob` で走査するので、`search` にも**自動で効く**(`extra`・`stack_info`・`exc_info`・`.exception(...)` の禁止。追加の登録は不要。実ファイルで確認)。

---

## 14. 確認状況

### 14.1 確認した事実(2026-12-06。読み取りのみ。Docker・実環境への接続・結合テストの実行はしていない)

- **文書**: S(v0.1)の全体、0000〜0011、C(`admin-api-architecture-v0.6.md`。章構成・区分・同時実行・設定・確認状況)、A(v0.8。2.2・4・5.4〜5.6・6・7・9)、B(AAPI-P-1・P-4・P-23 の行)、Schema(v0.10 の 2・5・6 章)。
- **実装**(`apps/api/src/loreley_api/`): `infrastructure/opensearch/` の `readonly_client`・`connection`・`config`・`queries`・`responses`・`reading`・`failure`・`ports`・`sources_reader`・`jobs_reader`・`search_index_reader`・`__init__`、`common/` の `concurrency`・`results`・`timestamps`・`logging_setup`・`http/`(`body`・`errors`・`middleware`・`handlers` の一部)、`server/app.py`、`health/`、`main.py`、`config.py`、`admin/settings.py`・`admin/app.py`(OpenAPI の部分)・`admin/derivation/`(`source_summary`・`settings_view`・`values`・`job_view` の一部)・`admin/services/source_catalog.py`・`admin/base/errors.py`・`admin/routers/request_input.py`。`apps/api/tests/` の `architecture/`(`dependency_rules`・`test_dependency_rules`・`test_read_only_rules` の一部)、`contract/test_schema_contract.py`、`fakes/`(`fake_opensearch_client`・`in_memory_readers` の先頭)、`conftest.py`。`infra/opensearch/schema/search-index.json`、`deploy/compose/compose.yaml`(冒頭の注・`api`・`web`)、`apps/web/nginx/default.conf`、`tests/integration/api/`(`README.md`・`compose.test.yaml`・`pyproject.toml`)。依存ライブラリのソース(`apps/api/.venv`): opensearch-py 3.2.0 の `transport.py`(再試行)・`connection/http_urllib3.py`(プール)、urllib3 の `connectionpool.py`(`block` の既定)。
- **実測**: 0004 B 章(V-1〜V-7。使い捨ての OpenSearch 3.9.0)と 0008(V-8a〜d)の結果を、SAA-F-13〜17 に整理した。本書の作成時に再実行していない。
- **確認していないこと**: SAA-U に列挙(14.5)。Indexer の実装は S が引用した範囲(`title` が NFC かは未確認。SAA-U-3)。追補(2026-12-06): `health/router.py`、`infrastructure/opensearch/reading.py`・`failure.py`(`is_timeout`)、`config.py:105-118,240-252`、`apps/web/nginx/default.conf`・`apps/web/Dockerfile`・`compose.yaml` の `access_log` 関連(なし)、`tests/common/test_logging_calls.py` を読み、行番号を再計測した。`admin-api-module-structure-v0.4.md`・PD・SD は本書では読んでいない(SD' の作成時に確認する)。

### 14.2 実装で確認した事実(SAA-F)

| ID | 内容 | 根拠 |
| --- | --- | --- |
| SAA-F-1 | `ReadOnlyOpenSearch` の公開メソッドは `search(index, body)`・`msearch`・`mget(index, ids, source_includes, include_source)`・`cluster_health`・`cat_indices`・`cat_shards`・`cat_nodes` の 7 つ。`get` と `source_excludes` はない。`mget` は `_source_includes` か `_source=False` を渡す | `apps/api/src/loreley_api/infrastructure/opensearch/readonly_client.py:36-80`(`search` 40 行、`mget` 47 行) |
| SAA-F-2 | `_parse_hit` は `_id` と `_source` だけを保持し、`_score`・`highlight`・`sort` を捨てる。`_parse_search` は `timed_out`・`_shards.failed`・形の異常を検査する。`parse_counted_search` は `relation` が `eq` でなければ失敗 | `infrastructure/opensearch/responses.py:85-120,191-197` |
| SAA-F-3 | 読み取りクライアントは `retry_on_status=(429, 500, 502, 503, 504)`(`READ_RETRY_ON_STATUS`)・`max_retries`(既定 2)・`retry_on_timeout=False`・プール 16(`READ_POOL_MAXSIZE`)。opensearch-py 3.2.0 の再試行は待ちなしで即時で、`ConnectionError` は必ず、`retry_on_status` の応答は再試行する。プールは `maxsize` だけを渡し、urllib3 の `block` は既定の `False`(超過は接続を新しく作る) | `connection.py:21,23,56-62,78-95`、`.venv/…/opensearchpy/transport.py:414-455`、`connection/http_urllib3.py:221-222`、`urllib3/connectionpool.py:187` |
| SAA-F-4 | `BlockingRunner` の区分は `opensearch` 16・`crawler` 4・`probe` 8・`opensearch_request` 4(`DEFAULT_CATEGORY_LIMITS`)。未知の区分は `ValueError`。`anyio` を import してよいのは `common/concurrency.py` だけ。`main` は `BlockingRunner()` を 1 つ作って Admin に渡す | `common/concurrency.py:30-35,46-50,84-88`、`main.py:123` |
| SAA-F-5 | 既存の `failed_from_exception` は、400(`RequestError`)を含むすべての `Exception` を `Failed`(→ Admin では 503)にする(400 は `error_type` を ERROR でログに出す)。**`reading.fetch_documents` も内側の `except Exception` で同じ `failed_from_exception` を通す**(400 が `Failed` になる)。ゲート3(SG3-4)で Search も 400 → 503 に統一したので、Search は既存の挙動をそのまま使える(「400 → 500」はこの挙動と合わないので採らない) | `failure.py:70-115`、`reading.py:16-50` |
| SAA-F-6 | `SourcesReader.list_all` は `connector_config` だけを除く(`schedule_cron`・TTL を含む)。Admin の EP-01 は `description` を返さない(`SourceListItem` に項目がない。`read_source_row` は読まない)。「最新の `crawl`」「`last_completed_at` の最大」は `queries.latest_by_source_body`、「文書数」は `queries.count_by_source_body` にあり、Admin の導出は `last_completed_at_of`(エポックミリ秒 → ISO)ほか小さな関数。`admin/derivation/values.py`・`source_summary.py` を import する Admin のファイルは 12(derivation 8・services 4)+ テスト 2 | `queries.py:77-86,88,217`、`sources_reader.py:19-39`、`admin/derivation/source_summary.py:15`、`admin/schemas/sources.py:20-32`、grep の結果 |
| SAA-F-7 | `tests/architecture` は `FEATURE_PACKAGES = {"health", "admin"}`・許可表の全辺(`test_the_allowed_table_is_fixed`)・Reader の登録(`READER_FILES`)・書き込みを表す語(`WRITE_VERBS`)・ラッパーの公開メソッドの固定を持つ。`tests/contract/test_schema_contract.py` の `EXPECTED_FIELD_TYPES` は `keyword`・`date` だけ(`text` なし)。検査は `src` 配下だけ | `dependency_rules.py:27`、`test_dependency_rules.py:107`、`test_read_only_rules.py:116`、`test_schema_contract.py:26` |
| SAA-F-8 | `main.build_app` は `create_app(routers=[health], mounts=[SubAppMount("/api/admin/v1", …)])`。外側が共通の例外ハンドラ・middleware を各サブアプリに設置し、`redirect_slashes` を False にする。サブアプリ自身の lifespan は動かないので、クライアントを閉じる処理は外側の lifespan の `closers` | `main.py:78-160`、`server/app.py:30-66` |
| SAA-F-9 | Nginx の `location /api/` は `proxy_pass` で中継、`proxy_read_timeout 90s`・`proxy_connect_timeout 5s`・`client_max_body_size 2m`。リクエスト行が約 8 KiB で 414(実測) | `apps/web/nginx/default.conf`、0004 B-8 |
| SAA-F-10 | compose の `api` は `ports` なし(ホストに publish しない)。`web` は `127.0.0.1:${WEB_HOST_PORT:-8090}:80`。`api` は `LORELEY_API_SEARCH_INDEX_NAME` にエイリアスを渡す。`OPENAPI_ENABLED` は設定しない | `deploy/compose/compose.yaml:220-264` |
| SAA-F-11 | アクセスログはメソッド・ルートのテンプレート・ステータス・所要時間だけ(`middleware.py`)。`configure_logging` は `uvicorn.access`・`opensearch`・`opensearchpy`・`opensearchpy.trace`・`opensearchpy.helpers`・`urllib3` を ERROR 以上に固定する。uvicorn は `access_log=False`・`log_config=None` | `common/http/middleware.py`、`common/logging_setup.py:23-30`、`main.py:149-155` |
| SAA-F-12 | `openapi_enabled` は `api` 共通の `Settings`(`config.py:116`。「Admin API 固有」の区画コメントの下)にあり、`build_config`(`config.py:248`)が `AdminSettings` に詰め替え、`main` が `create_admin_app(…, openapi_enabled=config.admin.openapi_enabled)` に渡す。`config.py` は `loreley_api.admin` から `AdminSettings` を import する | `config.py:112-116,248`、`admin/settings.py:25`、`main.py:134` |
| SAA-F-13 | ハイライト(V-2・V-8a。実測): 日本語の断片は 88〜156 文字。`no_match_size` を付けないと `highlight` が欠落(`0` でも欠落)、`extract_failed` も欠落。キーワードなしでも同じ設定で本文の先頭(日本語は文区切りまでの約 150 文字)。空タグ + 既定のエンコーダで原文のまま。`highlight_query`・`boundary_scanner: word` は使えない。**区切りのない連続での断片長**(0004 の時点の約 1,500 文字ではなく、本文全体まで伸びる)と目印方式の実測は S の SAPI-F-5(実装タスクの 0015・0021) | 0004 B-3・B-7、0008 V-8a、S の SAPI-F-5 |
| SAA-F-14 | 5 MiB 級(V-3。実測): オフセットがあれば末尾の当たりも unified で強調され、`type: plain` は 400。ハイライト 1 件 日本語 60〜160 ms・ASCII 120〜200 ms、20 件 1.2〜3.7 秒。`mget` 全体 125〜170 ms・応答 5.25 MB。待ちなしの連続ハイライトで 429(512m で 733 中 685 件)、1 秒 2 リクエストの間隔なら 0 件、同時 4・8 に決定的な傾向なし | 0004 B-4 |
| SAA-F-15 | 検索語(V-6・V-8b。実測): AND + `cross_fields` + フレーズ加点の当たり方(4.5)。`max_clause_count` は 1,024 で、異なる 342 字(フレーズ込みで 341 字)で 400。記号のみの `q` は 200・0 件(`zero_terms_query: all` で全件、`must` を省くと全件) | 0004 B-6、0008 V-8b |
| SAA-F-16 | 並び・件数(V-4・V-5。実測): `source_updated_at` 欠落は降順で末尾(`sort` 値は Long.MIN)。`track_total_hits: true` は 12,000 件で `eq`(9〜15 ms)。`from + size` が 10,000 まで 200、10,001 は 400。`terms` は 1,024 件でも 200。3 キーも動く | 0004 B-5 |
| SAA-F-17 | `_source`・NFC(V-8c・V-8d。実測): `dynamic: strict` でも既知フィールドへの `null` は書け、`_source` は書いたとおり。標準アナライザは Unicode 正規化をせず、NFC の索引に NFD の `q` は当たらない(NFC にすると当たる)。本文・`external_id` は NFC。Indexer は `null` を書かない | 0008 V-8c・V-8d |
| SAA-F-18 | `/healthz` は `async def` で、固定の `{"status": "ok"}` を返すだけ(何も呼ばず、スレッドも使わない)。A 6 章の「契約外のヘルスチェック」に当たる | `health/router.py:6-18` |
| SAA-F-19 | `apps/web/nginx/default.conf` と `apps/web/Dockerfile`・`deploy/compose/compose.yaml` に `access_log`・`log_format`・`nginx.conf` の指定はない(`default.conf` だけを `conf.d` に置く)。したがって Nginx のログは公式イメージの既定のまま(既定でリクエスト行を出す、は**推測**。公式イメージの既定の設定は本書で未確認) | grep の結果(2026-12-06) |

### 14.3 確定(SAA-K)

確定にしたのは、0000 のユーザー記載と 0001 のユーザー回答だけ。S の SAPI-K は ID で参照し、本書では区分を変えない。

| ID | 内容 | 出典 |
| --- | --- | --- |
| SAA-K-1 | OpenSearch へのアクセスは読み取り専用とし、検索インデックスはエイリアス経由で参照する。Crawler・Indexer の処理や書き込み責務に介入しない。`loreley-texts` を参照・復活させず、旧仕様を引き継がない | 0000 具体的にやること 3・制約。SAPI-K-13・K-15 |
| SAA-K-2 | 既存の `api` コンテナ・プロセス上に追加する。検索のためだけに Admin API の HTTP エンドポイントを呼び出す構成にしない | 0000 具体的にやること 3 |
| SAA-K-3 | 検索クエリはサーバー側(Python のコード上の dict)で組み立てる。任意の OpenSearch DSL を外部から実行できる API にしない | 0000 具体的にやること 3、0001 追加方針 1。SAPI-K-11 |
| SAA-K-4 | Search API はアナライザ非依存で設計する。対象フィールドと重みは差し替え可能にする。アナライザの選定・マッピング・再インデックスは別タスク | 0001 Q1。SAPI-K-12 |
| SAA-K-5 | MVP は既存の認証なし・信頼環境の前提を引き継ぐ。Admin API の認証追加(#12)との関係、Nginx 経由の公開範囲、将来の認証・認可の適用箇所は整理する(決めない) | 0000 具体的にやること 3。SAPI-K-17 |
| SAA-K-6 | クエリ・本文・秘密情報がログやエラーに不用意に出ないようにする | 0000 具体的にやること 3 |
| SAA-K-7 | 検索品質の評価方法(Recall@10・MRR)を設計するが、品質目標や調整値は根拠なく確定しない。評価データセットの本格的な作成は範囲外 | 0000 具体的にやること 3・スコープ外 |
| SAA-K-8 | 今後の機能追加ができるよう拡張性を重視するが、将来のためだけの過度な抽象化はしない | 0001 追加方針 4、0000 要件の方針 |
| SAA-K-9 | 検索処理は Search API に集約し、Search View・MCP Server・外部クライアントに独自の検索ロジックを持たせない | 0000 背景・目的 |

### 14.4 案・承認済みの案(SAA-P)

| ID | 内容 | 区分 | 章 |
| --- | --- | --- | --- |
| SAA-P-1 | 拡張性の表し方(S 2.3 の 4 点のうち本書が担う差し込み位置とサービス層の分離)。抽象クラス・プラグインは作らない | SAPI-P-19 の引用の部分は確定(ゲート3。0018 SG3-24)。本書の具体(差し込み位置・サービス層の分離)は SAA-P-13・P-2 の区分のとおり | 1・4.10 |
| SAA-P-2 | サービス層は HTTP から独立し、MCP が同じサービスを使える境界にする。値の規則と `q` の正規化は HTTP 非依存の検証関数に置く。サービスは `fastapi`・`starlette`・`common.http` を import しない | 確定(ゲート3。0018 SG3-12)。サービス層を HTTP から分けること自体は S 2.3 の 4(SAPI-P-19。SG3-24)。旧 C-14 | 2.3・2.4 |
| SAA-P-3 | 依存の方向: ルーター → サービス → Reader の Protocol。`search` は `admin` を import しない(逆も) | 承認済みの案(A のゲート3。2026-11-23。BAPI-P-18。A 7 章)+ 導出。ゲート3の対象外(A の既存の承認) | 2.3 |
| SAA-P-4 | `ReadOnlyOpenSearch` は変更しない(`get`・`source_excludes` を足さない)。SEP-02 は `source_includes` を列挙する | 確定(ゲート3。0018 SG3-15)。旧 C-2 | 3.2 |
| SAA-P-5 | Search 用 Reader と Protocol を新設し(`_score`・`highlight` を保持するパーサを含む。SEP-02 の `get` は `reading.fetch_documents` を再利用する)、`READER_FILES` に登録し、`EXPECTED_FIELD_TYPES` に項目を足して `text` 型・`index_options` の検査を追加する。書き込みを表す語を名前に含めない | 案(SG3-25。実装時に確認) | 3.5 |
| SAA-P-6 | `_source`: SEP-01 は `content` を除外、SEP-02 は必要な項目を列挙 | 案(実測に基づく。`includes` の併用は SAA-U-7) | 3.3 |
| SAA-P-7 | クエリの組み立ては `search` 側の純粋関数。Reader は実行・検証・失敗の分類だけ。評価用に公開の関数にする | 案 | 3.5・4.1 |
| SAA-P-8 | クエリの形: `filter`(`terms`)+ `must`(`cross_fields`・AND)+ `should`(`phrase`)。`q` があるとき `must` を外さない。`zero_terms_query`・`highlight_query` を使わない。キーワードなしは `match_all`/`filter` | 解釈は確定(SAPI-K-20。ゲート2)。dict の形は案(実測。0004 B-3・V-8b) | 4.2・4.4 |
| SAA-P-9 | フィールドと重みはコードの定数表 1 か所(title 3 / summary 2 / content 1)。環境変数にしない | 確定(ゲート3。0018 SG3-24)(値は仮値のまま) | 4.3 |
| SAA-P-10 | `q` の処理は 1 つの純粋関数(空白除去 → NFC → 空判定 → 256 判定)で、HTTP から独立した `criteria` に置き、検索条件を作るときに通す(HTTP も MCP も同じ関数を呼ぶ。サービスは正規化・検証済みの型だけを受ける。案 A) | 確定(ゲート3。0018 SG3-6・SG3-13)(順序 SAPI-P-36 = SG3-6、実装位置 (A) = SG3-13)。NFC にすること自体は SAPI-P-34(SG3-24)。旧 C-7 | 4.6 |
| SAA-P-11 | 並び順は S 3.3 の 2 キーを維持。3 キーは判断材料だけを書く | 確定(ゲート3。0018 SG3-7)(2 キーを維持。SAPI-K-7 のまま)。旧 C-6 | 4.8 |
| SAA-P-12 | `sort` の値を応答に出さない。`total` は `track_total_hits: true`。`offset + limit` ≤ 10,000 は送信前に検査。`len(フィールド表) × 256 + 1 < 1,024` を静的テストで固定 | 案(実測 + SAPI-K-21・K-22) | 4.8・4.9 |
| SAA-P-13 | 拡張点は 4 つ(フィールド表・フィルタ句を作る関数の並び・並び順を決める関数・ハイライト設定)。ベクトル検索の位置は文章で示すだけ | SAPI-P-19(拡張性の規則)は確定(ゲート3。0018 SG3-24)。本書の 4 つの拡張点の具体は案(SG3-25) | 4.10 |
| SAA-P-14 | ハイライト: `unified`・`fragment_size` 150・`number_of_fragments` 3・`no_match_size` 150・`pre_tags`・`post_tags` は要求ごとの目印(SAA-P-34)・`encoder` は既定。数値はコードの定数 | 数値は確定(ゲート3。0018 SG3-24)(仮値のまま。S 2.7)。定数にすることは案(SG3-25)。タグを要求ごとの乱数つきの目印にすることは確定(SG3-29) | 5.2 |
| SAA-P-15 | `digest` は `highlight.content` の各断片を、並び・件数を変えずに 5.4 の規則で 1 断片 300 コードポイント以下にする(目印を除き、最初の当たりを中心に切り出す。目印のない断片は先頭から)。欠落・読めない値は `[]` | 切り出すこと・最初の当たりを中心にすること・目印のない断片は先頭からにすることは確定(SG3-29・30。SAPI-P-3 (a))。プレーンな `string[]` は確定(SAPI-P-2 = SG3-1)。件数を変えないは確定(ゲート3。0018 SG3-24。SAPI-P-3 (b))。省略記号などの印を付けない・切り出したことを応答に出さないは確定(SG3-33。SAPI-P-3 (c))。組み立ての具体は案(SAA-P-35) | 5.4 |
| SAA-P-16 | 取得: `mget`(エイリアス)で必要な項目を全部読み、コードポイント単位で切り出す。範囲外の `offset` は 200 で空 | 確定(ゲート3。0018 SG3-24・SG3-21)(SAPI-P-17・P-40) | 6 |
| SAA-P-17 | 文書の読み方: 欠落と `null` は同じ(`title` は `""`)。(a) 一覧の行で契約が非 null の項目(SEP-01 の `source_id`・`index_status`)が読めないときは、その行だけ除外し、ERROR ログを出す(`document_id`・`source_id`・項目名だけ)。`total` は除外前のまま。(b) SEP-02 で非 null の項目(`source_id`・`index_status`・`truncated`)が読めない(キーなし・型違い)文書は形の異常として 503 `unavailable` を返し、ERROR ログを出す(内容は (a) と同じ)。(c) `index_status` の未知の文字列は除外せず返す。(d) ログの項目(`document_id`・`source_id`・項目名だけ)と層(`services`) | 欠落と `null` は確定(ゲート3。0018 SG3-2。SAPI-P-37)。(a) は確定(ゲート3。0018 SG3-3。SAPI-P-45)。(b) は確定(ゲート3。0018 SG3-27)。(c) は案(導出。SAPI-P-43 の互換規則・SG3-3 から。SG3-3 は「読めない行」の範囲を決めていない)。(d) は案(0018 の回答は「ERROR ログで異常を知らせる」まで) | 7.1 |
| SAA-P-18 | SEP-03 の導出は Admin の EP-01 と同一定義。置き場は (a) Search 内に複製 + 契約テスト。読み取りが 1 つでも失敗したら全体 503。読めない `connector_type`・`status` の行は除外し ERROR ログを出す | (a) は確定(ゲート3。0018 SG3-8。旧 C-1。SG2-7)。全体 503 は確定(ゲート3。SG3-24)。行の除外(キーなし・型違い)は確定(ゲート3。SG3-3。SAPI-P-45)。未知の文字列を返すこと(SAPI-P-45 (c))とログの項目・層(同 (d))は案 | 8.2・8.5 |
| SAA-P-19 | SEP-03 の `_source`: 応答モデルで限定(必須)+ 応答のキーの集合を単体テストで固定。`list_all` への `fields` の追加は、秘密に近い項目が足されたときの将来の選択肢 | 確定(ゲート3。0018 SG3-14)。旧 C-8 | 8.4 |
| SAA-P-20 | 新しい環境変数を足さない。契約・仮値は定数 | 確定(ゲート3。0018 SG3-18)。旧 C-12 | 9.1・9.3 |
| SAA-P-21 | OpenAPI の有効化変数は Admin と共有(`LORELEY_API_OPENAPI_ENABLED`)のまま。既存の `Settings.openapi_enabled` を Search にも渡す(置き場の移動は不要) | 確定(ゲート3。0018 SG3-10)(SAPI-P-23 の共有。再確認の結論は同じ。旧 C-5) | 9.4 |
| SAA-P-22 | `search` 同時実行区分を新設、上限 16(定数)。Search の全読み取りがこの区分を使う | 確定(ゲート3。0018 SG3-9)(上限 16 は仮値のまま。SAPI-P-38)。根拠の弱さは 10.1 | 10.1 |
| SAA-P-23 | **Admin と共有の読み取りクライアント**(プール 16・`retry_on_status` に 429 を含む。タイムアウト・最大再試行も既存の設定)を使う。Search 専用のクライアント・専用プール・`create_search_connection` は作らない | 確定(ゲート3。0018 SG3-9。旧 C-3。SG2-8) | 10.2 |
| SAA-P-24 | 429 は A 5.6 のとおり 2 回再試行(即時)し、それでも 429 なら 503 `unavailable`(`retryable=true`)。A の改訂は要らない(HO-86 は取り下げ)。再試行の効果は未確認(SAA-U-5・HO-88) | 確定(ゲート3。0018 SG3-5。旧 C-4。SAPI-P-18) | 10.3 |
| SAA-P-25 | タイムアウト・再試行は A 5.6 の値を流用。リクエスト全体の期限なし。入力・応答のサイズ制限は S の契約値(`digest` の 1 断片の最大長を含む)で、応答全体のサイズの上限は設けない | 全体の期限なしは確定(ゲート3。0018 SG3-20。SAPI-P-39)。入力の契約値は S の SAPI-P の引用(SG3-24。S 2.7 の各行の区分のとおり)。`digest` の最大長は SAPI-P-3(SG3-29・30。契約の上限として扱うことは確定(SG3-32))。応答全体の上限を設けないことは案(10.5。`digest` に上限ができたことによる導出)。タイムアウト・再試行の値は A 5.6(BAPI-P-12)の引用で、A の承認済みの案(A のゲート3。2026-11-23)。429 の再試行は SG3-5。api 側で読み込みの上限を設けない(10.5)は案(SG3-25)。全体の期限なしは承認済みの案(SAPI-P-39)。応答サイズの扱いは確定(SAPI-P-3 (a))+ 案 | 10.4・10.5 |
| SAA-P-26 | 失敗の写像: 部分的な失敗・形の異常・**400 を含む**読み取りの失敗はすべて 503(`retryable=true`)。400 は既存の `failed_from_exception` のまま(ERROR ログに `error_type` と操作名)。専用の例外・`guarded_search` は作らない。SEP-02 は `reading.fetch_documents` を再利用 | 失敗の写像(400 を含む読み取りの失敗はすべて 503)は確定(ゲート3。0018 SG3-4。旧 C-13)。429 は SAPI-P-18(SG3-5)。SAPI-P-32。実装の方法(`fetch_documents` の再利用・`guarded_read`・ログの項目)は案(SG3-25) | 10.6 |
| SAA-P-27 | テキスト項目は非信頼(サニタイズしない) | 確定(ゲート3。0018 SG3-22)(SAPI-P-44 の引用) | 11.1 |
| SAA-P-28 | セキュリティの境界は整理だけ(Admin の破壊的操作との関係・将来の認証の適用箇所)。変更しない | 案(SG3-25)。Origin・CORS を入れないことだけが確定(SAPI-P-10。ゲート3の SG3-24)。セキュリティの境界の整理(Admin の破壊的操作との関係・将来の認証の適用箇所)は本書の導出 + 案+ 導出 | 11.1 |
| SAA-P-29 | ログ: 出す・出さない項目。`opensearchpy` 等のロガーの既存の制限を Search にも使い、テストで固定 | 案(SAA-K-6 の具体)。除外・形の異常の ERROR ログの項目(`document_id`・`source_id`・項目名だけ)と層(`services`)を含む。0018 の回答は「ERROR ログで異常を知らせる」まで(SAPI-P-45 (d)) | 11.2 |
| SAA-P-30 | `/healthz` は変えない。Search の死活は含めない。負荷は `search` 区分で分離(読み取りクライアントは Admin と共有) | 導出 + 案(SG3-25) | 12 |
| SAA-P-31 | テスト: 単体・契約・結合(既存の `tests/integration/api` に足す。合成文書を直接投入)・Admin との共存・異常系・長文・`q` | 確定(ゲート3。0018 SG3-19)。旧 C-11 | 13 |
| SAA-P-32 | 検索品質の評価: Recall@10・MRR。目標値・調整値は確定しない。評価データセットは別タスク。評価の入口(公開の純粋関数・定数表)だけ用意する | 案(SAA-K-7 の具体) | 13.8 |
| SAA-P-33 | アーキテクチャテストの追加(`search` の追加に伴う許可表・Reader の登録・サービス層の import 禁止) | 案(詳細は SD') | 13.9 |
| SAA-P-34 | ハイライトの目印: 開始 = U+E000 + 乱数、終了 = U+E001 + 乱数。乱数は `secrets.token_hex(8)`(16 桁の小文字 16 進)で、検索 1 回ごとに作る。`services` が作って `query`・`derivation` に引数で渡し、作る関数は `build_search_dependencies` がサービスに渡す(テストで固定できる)。本文に目印と同じ文字列が偶然あるときのずれは受け入れる。目印・乱数はログ・応答に出さない | 要求ごとの乱数つきの目印にすることは確定(SG3-29)。形(目印の文字の選び方)・乱数の長さと作り方・作る場所・本文と一致したときの扱いは案 | 5.2・11.2 |
| SAA-P-35 | 1 断片の切り出しの規則(5.4 の 1〜6): 目印を除いた長さが 300 以下ならそのまま、目印がなければ先頭から 300、あれば最初の当たりを中央に置き、当たりが 300 以上なら当たりの先頭から、本文の端では反対側へ寄せて常に 300 を返す。コードポイント単位・書記素を考慮しない・NFC にしない。空の断片はそのまま。位置の数え方は 5.4 の擬似コードが正(当たりの終わり `e` は、目印をすべて除いた座標) | 中心を最初の当たりにすること・目印のない断片を先頭から 300 にすること・最大長の単位がコードポイントであることは確定(SG3-29・30)。端での寄せ方・当たりが長いときの扱い・2 つ目以降の当たりを窓に入れる工夫をしないこと・書記素を考慮しないこと・NFC にしないこと・空の断片の扱いは案 | 5.4 |

### 14.5 未決・実装時確認(SAA-U)

| ID | 内容 | 決める場所 |
| --- | --- | --- |
| SAA-U-1 | 再インデックス中(エイリアスが複数の実体を指す間)の `search`・`mget` の挙動(S の SAPI-U-5)。Schema 6 章の切り替えは原子的なので、通常は起きない | 実装時 |
| SAA-U-2 | (欠番。作成途中で候補を統合した跡。詳細の記録はない。ID は再利用しない) | — |
| SAA-U-3 | `title` が NFC で索引されるか(S の SAPI-U-13)。NFC でなければ、NFC の `q` がタイトルに当たらない場合がある | 実装時(Indexer の確認) |
| SAA-U-4 | (一部解決)5 MiB 級の本文でのキーワードなし + ハイライトの所要時間と 429 は実測済み(S の SAPI-U-14)。**残り**: `limit=100` の全件が 5 MiB 級の実測・本番想定のヒープ(S の SAPI-U-11) | 別タスク(GitHub Issue #98) |
| SAA-U-5 | **同時実行の抑制・429 の再試行が 429 を減らすか**。`search` 区分の上限 16 の妥当性(0004 B-4。S の SAPI-U-11)。連続したハイライトで 429 が集中するか | 実装時(実測) |
| SAA-U-6 | 全角・結合文字・絵文字で 1 コードポイントが複数の語になる場合の `max_clause_count`(S の SAPI-U-4) | 実装時(結合テスト 13.7) |
| SAA-U-7 | `_source.includes`(必要な 7 項目)と `highlight` を併用したときの動作(0004 は `excludes` だけを確認)。動けば `includes` に切り替えてよい | 実装時(結合テスト) |
| SAA-U-8 | uvicorn(h11)の URL 長の上限と、超えたときの応答(S の SAPI-U-6。Nginx の 414 が先に出る) | 実装時 |
| SAA-U-9 | 不正な UTF-8 のパーセント符号化(`q`・`source_ids`)の扱い(S の SAPI-U-12 (a))。Starlette のクエリの復号が置換するか | 実装時 |
| SAA-U-10 | 5 MiB 級の応答を同時に複数読んだときの CPU(GIL)・メモリが `/healthz`・Admin の応答に与える影響。`MAX_CONTENT_BYTES` を上げたときの影響 | 実装時(実測)。**推測** |
| SAA-U-11 | (解決)当たり位置を保つ `digest` の切り出しの、本文に目印と同じ文字が元からある場合の衝突。固定の目印ではずれる(12 ケース中 4)ため、要求ごとの乱数つきの目印にした(SAA-P-34。S の SAPI-F-5)。単体テストで固定する(13.1) | 解決済み |
| SAA-U-12 | 検索品質(重み・アナライザ・AND/OR・2 キーか 3 キーか・`digest` の設定・最大長 300)の評価データと調整 | 別タスク(評価データセット。HO-74) |
| SAA-U-13 | 目印方式の細部: (1) 非 BMP 文字(サロゲートペア)・結合文字を含む本文で、目印の位置が当たりの語と一致し、切り出しがコードポイントでずれないこと(実装タスクの作業記録 0021 では個別に未検証)。あわせて、目印がサロゲートペアの途中に入らないことと、**入った(ペアが割れた)場合の挙動**(孤立サロゲートが残って応答の UTF-8 への変換で 500 になるか、置換文字になるか。5.2)を確かめる。(2) キーワードありで目印が付かない断片(実装タスクの 0021 の実験で 2,397 中 12。約 0.5%)の原因(先頭から 300 になるだけで無害の見込み)。(3) 窓の中の当たりが多いと窓が 300 より短くなる、という使い捨ての実装の癖が、5.4 の規則(目印を先に全部除く)で起きないこと。(4) 5.2 の目印の形(U+E000・U+E001 + 16 桁の 16 進)で、目印の位置が当たりの語と一致し、目印を除いた断片が空のタグのときと同じであること(実験の目印は別の形だった)。(5) イベントループ上での切り出しの CPU 時間(5 MiB 級の断片 × `limit` 件。10.1 の実行モデルで他の要求を待たせる時間になる)。実装タスクの作業記録 0021 の実験では、3 ヒットで総処理時間が 124 → 64 ms に減っており、軽い見込み(`limit=100` の全件が 5 MiB 級の場合は未測定。負荷の扱いは GitHub Issue #98) | 実装時(単体テスト・結合テスト 13.3・13.6) |

### 14.6 既存設計との不整合(I-n。本書の予約範囲 I-150〜159)

| ID | 内容 | 本書での扱い |
| --- | --- | --- |
| I-150 | Admin は検索インデックスの `content`・`summary` を読まない(HO-15・AAA-P-5・C 3.6。本文・要約を読まない・最大 100 件)。Search は読む。Admin 向けの `queries.py`・`ports.py` の規則とは別の Reader が要る | SAA-P-5。Admin の規則は変えない |
| I-151 | `_parse_hit` は `_id` と `_source` だけ保持し、`_score`・`highlight` を捨てる | SAA-F-2・SAA-P-5(Search 用のパーサ) |
| I-152 | `ReadOnlyOpenSearch` に `get` がない(7 メソッドのみ)。`mget`・`source_excludes` もない。`get` や `source_excludes` を足すと検査の固定値の更新が要る | SAA-P-4(変更しない)。HO-84 の「変更なし(想定)」を確認 |
| I-153 | 検索インデックスのエイリアス名が Schema 4.1・HO-16 で未決のまま(実装は `loreley-documents`) | HO-75(S)のとおり。本書は `SEARCH_INDEX_NAME`(既存)を使う |
| I-154 | 検索インデックスに `extend_mapping` がない。マッピング変更(アナライザの導入)は再インデックスが要る | 別タスク(HO-74)。`cross_fields` の見直しが要る(4.3) |
| I-155 | `OPENAPI_ENABLED` は 1 変数で、現状は Admin だけが使う。`Settings.openapi_enabled` は `api` 共通だが、`config.py:112-116` の区画コメントは「Admin API 固有」 | SAA-P-21(9.4。確定(ゲート3。SG3-10))。置き場の移動は不要で、区画コメントの付け替えが要り、`build_config`・`main` が既存の値を Search に渡せる形にする(渡し方は SD' の N-1) |
| I-156 | 読み取りプール `READ_POOL_MAXSIZE=16` と、`opensearch` 区分(16)・新設 `search` 区分(16)の関係。区分の上限の合計は 32 → 48 | 競合は推測。プールは `block=False` で待たない(SAA-F-3)。専用のクライアントは作らず共有する(SAA-P-23。確定(ゲート3。SG3-9))。実装時に実測(HO-83) |
| I-157 | A の「認証なし」(2.3)・BAPI-U-3・U-4(Search 同居時の Admin 破壊的操作の公開範囲、`/` と Search View の配置)。`web` の `/` は `/admin/` への 302(暫定) | 11.1 で整理だけ。決めない(HO-76・HO-49・#12) |
| I-158 | A 4 章の「`api` が共通で持つ設定」の表の `OPENAPI_ENABLED` の行(「OpenAPI JSON の実行時公開(5.4)」)は、既に Admin 固有の書き方ではなく、4 章は追従が不要。Admin 固有の書き方だった 5.4 は、A v0.9 で Search の箇条を足した。Search の索引名(`SEARCH_INDEX_NAME`)は既存 | 4 章は中立で追従不要。5.4 は A v0.9 で Search の箇条を足済み。HO-87 は取り下げ(14.8) |
| I-159 | (欠番。作成途中の跡。詳細の記録はない。ID は再利用しない) | — |

### 14.7 ゲート3の回答(0018。旧仮番号 `C-n` との対応)

ゲート3(2026-12-06)で、本書の確認候補(旧 `C-n`)に回答があった。**回答の正本は作業記録 0018**。ここは本書に関わる回答と反映先の一覧で、区分は 14.4 の区分欄が正。

| 旧仮番号 | SG3 | 事項 | 回答 | 推奨との関係 | 反映先 |
| --- | --- | --- | --- | --- | --- |
| C-1 | 8 | SEP-03 の導出の置き場(SAPI-U-9) | (a) Search 内に複製 + 契約テスト | 推奨どおり | 8.2。SAA-P-18 |
| C-2 | 15 | `mget` の項目指定(SG2-4・HO-84) | (a) `source_includes` を列挙(`ReadOnlyOpenSearch` は変更しない) | 推奨どおり | 3.2。SAA-P-4 |
| C-3 | 9 | `search` 区分とプール(SG2-8・I-156) | **共有の読み取りクライアント + 区分 16** | **推奨((a) 専用クライアント)と違う** | 10.1・10.2。SAA-P-22・P-23。HO-83 は残す |
| C-4 | 5 | 429 と A 5.6(SAPI-U-1・I-149) | **Search も A 5.6 のとおり 2 回再試行する** | **推奨((i) Search の例外)と違う** | 10.3。SAA-P-24。HO-86 取り下げ・HO-88 見直し |
| C-5 | 10 | OpenAPI の有効化変数の共有(SG2-6) | (a) 共有 | 推奨どおり | 9.4。SAA-P-21 |
| C-6 | 7 | 並び順の 2 キー/3 キー | (a) 2 キーを維持 | 推奨どおり | 4.8。SAA-P-11 |
| C-7 | 13 | `q` の NFC の実装位置 | (A) 検索条件を作るときに通す純粋関数(`criteria`) | 推奨どおり | 4.6。SAA-P-10 |
| C-8 | 14 | SEP-03 の `_source` の絞り込み | (2) 応答モデル + キー集合のテストだけ | 推奨どおり | 8.4。SAA-P-19 |
| C-9 | 3 | 契約で非 null の項目が読めないときの扱い | **その行だけ除外し、ERROR ログで知らせる** | **推奨((a) 全体 503)と違う**。SEP-02 の単独の取得は SG3-27(追加確認)で 503 + ERROR ログに確定。「読めない行」の範囲(未知の文字列は返す)とログの項目・層は案 | 7.1・8.5・10.6。SAA-P-17・P-18。S の SAPI-P-45 |
| C-11 | 19 | 結合テストの置き場 | (a) 既存の `tests/integration/api` に足す | 推奨どおり | 13.3。SAA-P-31 |
| C-12 | 18 | 新しい環境変数を足さない | (a) 足さない | 推奨どおり | 9.1。SAA-P-20 |
| C-13 | 4 | 失敗の写像(400) | **400 も含め一律 503** | **推奨((a) 400 → 500)と違う** | 10.6・13.1・13.5。SAA-P-26。S の SAPI-P-32 |
| C-14 | 12 | サービス層の HTTP 非依存の境界 | (a) HTTP 非依存 | 推奨どおり | 2.3・2.4。SAA-P-2 |
| (追加) | 27 | SEP-02 の単独取得で非 null が読めない文書(旧 C-9 の残り) | 503 `unavailable` + ERROR ログ(内容は SG3-3 と同じ) | 推奨どおり(2026-12-07) | 7.1・10.6・13.1。SAA-P-17 (b) |

(欠番: C-10。作成途中で候補を統合した跡で、詳細の記録はない。SD'・S 8.7 との対応を保つため詰めず、ID は再利用しない。)

**SG3-25(C・N にない構造上の案)**: SAA-P-5・P-6・P-7・P-8(dict の形)・P-12・P-14(定数にすること)・P-29・P-30・P-32・P-33 などは、案のまま記録し、実装時に確認する(0000 の完了条件はこの扱いで満たすとみなす)。

### 14.8 申し送り(正本は A v0.9 の 9 章 9.2.16。HO-73〜93)

内容・種別・緊急度・状態の正本は A v0.9 の 9.2.16。本書は ID と要点だけを持つ。S 8.8 の HO-73〜85 は S のとおり(本書に関わるのは HO-74〈アナライザ〉・HO-75〈エイリアス名〉・HO-76〈公開範囲〉・HO-77〈全体の期限〉・HO-83〈`search` 区分と共有プールの取り合い・再試行の効果〉・HO-84〈`ReadOnlyOpenSearch` の変更。本書の結論は変更なし〉)。HO-89〜92 は SD' 10.6。**本書が足す HO**(HO-86・87 は取り下げで、行は残す。有効な HO はゲート3(SG3-26)で A v0.9 の差分として承認済み。種別・緊急度の仮置きはゲート3の後に見直す):

| HO | 要点 | 依存する回答 |
| --- | --- | --- |
| HO-86 | **取り下げ**(SG3-5 で Search も A 5.6 のとおり 429 を再試行することになり、A 5.6 への注記が不要。SAPI-U-1・I-149 は解消。ID は再利用しない) | — |
| HO-87 | **取り下げ**(A 4 章は既に中立で追従不要。5.4 は A v0.9 で Search の箇条を足済み。I-158)。SG3-11 で設定の置き場は (c') に確定し、新しい HO は要らない。ID は再利用しない | — |
| HO-88 | OpenSearch 読み取りの 429 の即時再試行(Admin の AAA-P-8 と Search の SAA-P-24)が実際に役立つかの調査。ゲート3で Search も再試行する回答になったので、**Search も対象に含める**。連続したハイライトの 429 の集中も実測する(SAA-U-5)。本書では扱わない。低(仮置き。ゲート3の後に見直す) | SG3-5 |
| HO-93 | `web`(Nginx)のアクセスログに `q` が残りうる(SAA-F-19。推測)。Nginx の設定変更は本タスクのスコープ外で、HO-76・HO-49 と合わせて運用設計で扱う。中 | — |

---

(本書は以上。S との対応: SEP-01 = 4・5 章、SEP-02 = 6 章、SEP-03 = 8 章、設定の数値 = 9.3、失敗の振る舞い = 10.6、リスク R-1〜R-7 = 5.4・10.4・10.8・4.9。)
