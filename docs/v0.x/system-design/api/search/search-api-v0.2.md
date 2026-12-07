# Search API 仕様書 v0.2

- 版: v0.2(`digest` の 1 断片の最大長を API 側で設ける改訂。ゲート3 回答済み(2026-12-06。回答の正本は作業記録 0018)。実装タスクで SAA-P・SAM-P(SC・SD' の案)と SAPI-U・SAA-U・SAM-U を確認する。ゲート3で回答のなかったもの(SG3-25 の対象。SC・SD' の案)と SAPI-U は案・未決のまま。区分欄が正。SG3-27・SG3-28 は 2026-12-07 の追加確認、SG3-29〜34 は 2026-12-07 の実装タスクでの追加確認で、回答の正本は実装タスクの作業記録 0022(SG3-29〜31)・0023(SG3-32〜34))
- 更新日: 2026-12-07
- 前版: v0.1(`search-api-v0.1.md`)
- 位置づけ: Search View・MCP Server・外部 API クライアントが Loreley の文書を検索・取得するための **Search API の API 仕様の正本**。エンドポイント(パス・メソッド・パラメータ・応答項目・エラー code)、用語の定義、互換性の方針、MCP Tool との対応を定める。共通の規約(エラー形式・共通 code・時刻・命名・OpenAPI の方針)は `../api-base-design-v0.9.md`(以下 A。共通の規約の本文は v0.8 と同じで、v0.9 は Search API の行と申し送りを足した)が正本。Admin API は `../admin/admin-api-v0.6.md`(以下 B)。クエリの組み立て・ハイライトの設定・設定値・並行性・障害時の動作の詳細は `search-api-architecture-v0.2.md`(以下 SC)、モジュール構成は `search-api-module-structure-v0.2.md`(以下 SD')が正本で、本書は**結果と参照**だけを書く。
- 改訂履歴(v0.2。2026-12-07): `digest` の 1 断片を API 側で最大 300 コードポイントに切る(当たり位置を保つ。SAPI-P-3 の内容の変更。SG3-29〜34)。変えた箇所: 2.2(`digest`)・2.3(応答項目の上限の変更の互換の規則を足す。将来拡張の候補から「当たり位置を保つ切り出し」を除き、「断片が切り出されたことを示す項目」を足す)・2.7(最大長の行)・3.5・3.7(例 1 の注)・6.4 R-1・7(`digest` の上限の伝え方)・8.1(実装タスクの実測。SAPI-F-5)・8.3(SAPI-P-3)・8.4(SAPI-U-11・U-14 の状態、SAPI-U-15〜18 の新設)・8.6・8.7(SG2-2・SG3-29〜34)。根拠は実装タスクの作業記録 0015・0021・0022・0023 と `docs/v0.x/test-results/search-api-integration.md` の 5・6 章。JSON の例(3.7・4.6・5.4)は変えていない(例の断片はいずれも 300 コードポイント以下)。
- v0.2 の範囲: `digest` の 1 断片の最大長だけ。他の申し送り(読み取りのタイムアウトと 429 が同じ 503 になる旨の注、4.5 の注(パスの区切りになる値は 404))は含まない(別の改訂で扱う)。
- 改訂履歴(v0.1。2026-12-06。SG3-27・SG3-28 は 2026-12-07): 初版。ゲートの回答を反映した(ゲート1・2・3 の回答は作業記録 0003・0005・0007・0018 に、作成・反映の経緯は 0003〜0020 にある)。回答した項目の区分欄は「確定(ゲート3。0018 SG3-n)」で、ID の接頭辞 `-P-` は参照の多さと ID 再利用禁止のため変えない。SG3-27(SEP-02 の単独取得の形の異常)・SG3-28(`offset` の JavaScript の数値精度の注記)は 2026-12-07 の追加確認。有効な HO は 19 件(8.8)。
- 出典の略記: 「0000〜0009」は、タスク `20261206_create_search_api_design_doc` の作業記録(0000 要件定義(ユーザーが記載)、0001 要件確認、0002 作業プラン、0003 ゲート1の回答、0004 既存の確認と技術検証、0005 ゲート2の判断(第 1 回)、0006 骨子(フェーズ2a)、0007 ゲート2の判断(第 2 回)、0008 追加検証 V-8 の結果、0009 本文(フェーズ2b))。0010 以降(0018 ゲート3の回答、0021 など)も、断りがなければ同じタスクの作業記録を指す。**実装タスク `20261207_implement_search_api` の作業記録は「実装タスクの作業記録 NNNN」と書く**(番号が重なるため。例: 「0021」は設計タスクの 0021、「実装タスクの作業記録 0021」は実装タスクの 0021)。

## 0. この文書について

- 対象: `/api/search/v1` 配下の Search API(3 本)。呼び出し元は Search View・MCP Server・外部 API クライアント。
- 範囲外(参照のみ): MCP Server の接続方式・Tool の Description・Origin 検証(MCP の設計)、Search View の画面設計、認証・認可(Issue #12 と将来の設計)、アナライザの選定・マッピング変更・再インデックス(別タスク)、Embedding・ベクトル検索・Reranking・チャンク分割などの将来拡張の設計、クエリの組み立て・設定値・並行性・テスト方針(SC)、パッケージ構成(SD')。
- 読み方: 1 章で API の全体と対応表、2 章で共通事項(用語・互換性・入力の規約・エラー・数値の区分)、3〜5 章で各エンドポイント(リクエスト・応答・入力検証の対応表・JSON の例)、6 章で失敗時の振る舞い、7 章で OpenAPI、8 章に確認状況(ID・ゲートの対応・ゲートの回答の記録)を置く。
- 例の値(ID・日時・件数・スコア・文面)は**設計上の仮の値**で、実在しない。`document_id` は 64 桁の 16 進だが、末尾 2 桁以外がすべて `0` の形にして実在の値と区別している。

### 区分の凡例

| 区分 | 意味 |
| --- | --- |
| 確定(`-K-`) | 次の (i)〜(v) だけ。(i) 0000 にユーザーが書いた事項、(ii) 0001 のユーザー回答(Q1〜Q8・Q-A・Q-B・追加方針)、(iii) 0007 でユーザーが「確定」と記録した事項(SG2-13 の検索語の解釈・SG2-16 の 3 つの数値)、(iv) ユーザーが承認済みの既存設計(PD のユーザー決定・A の確定など)で確定として書かれた事項の引用、(v) ゲート3の回答(0018)で確定した事項(ID の接頭辞は変えず、区分欄を「確定(ゲート3。0018 SG3-n)」にする。下の行)。出典(0000/0001・0018 の節など)を書く。既存設計(Schema・SD)で案・方針・推測・未決とされているものは、引用でも確定にしない |
| 承認済みの案 | ユーザーがゲート(0003 = ゲート1、0005・0007 = ゲート2 の第 1・2 回)で承認した案。確定ではない。区分欄に承認したゲートを書く。0005 の回答表の見出しは「確定」だが、0007 で「確定」と明示した範囲との線引きのため、ゲート3で最終確認するまで承認済みの案としていた。**ゲート3(0018)で最終確認したものは、下の「確定(ゲート3)」に移した**。この区分が残るのは、A の「承認済みの案」の引用(確定にせずこの区分とする)だけ |
| 確定(ゲート3。ID は `-P-`・`-U-` のまま) | ゲート3(2026-12-06。記録は 0018)でユーザーが選択肢を選んで回答した事項。区分欄に「確定(ゲート3。0018 SG3-n)」と書く。実装タスクでの追加確認(SG3-29〜34。2026-12-07。記録は実装タスクの作業記録 0022・0023)でユーザーが回答した事項も同じ扱いで、区分欄に「確定(SG3-n)」と書く。ユーザー確認済みという点で `-K-` と同じ強さの確定で、`-K-` の (v) として扱う。**ID の接頭辞は変えない**(参照が多く、ID は再利用しないため)。**現在の区分は 8.3 の区分欄が正** |
| 案 | ユーザーが承認していない提案。本書の作成者(`document-writer`)が出したものを含む。ゲート3で回答のなかったもの(実装タスクで確認する)がここに残る |
| 未決 | 決めていない |
| 実装で確認した事実 | 実際のコード・設定・使い捨ての OpenSearch 3.9.0 での検証(0004・0008)で確かめた事実。ユーザーの確認ではない。8.1 の SAPI-F に載せる |
| 推測 | 根拠が弱い想定 |
| 導出 | 他の記述から導いた事項 |

承認済みの案・確定への昇格は、ゲートの回答を受けてメインエージェントが依頼したときだけ行う。本書の作成者が自分で昇格しない。この版で昇格したのは、0007 に記録された範囲、ゲート3の回答(0018。8.3・8.7)、実装タスクでの追加確認の回答(SG3-29〜34。8.7)だけ。SG3-29〜34 の回答にない細部(目印の形・窓の取り方など。SC の SAA-P-34・P-35、SD' の SAM-P-18・P-19 の置き場)は案のまま。

### ID 体系

- 判断: `SAPI-K-n`(確定)/ `SAPI-P-n`(案・承認済みの案)/ `SAPI-U-n`(未決・実装時確認)/ `SAPI-F-n`(実装で確認した事実。8.1)。欠番の ID は再利用しない。
- エンドポイント: `SEP-01`〜`SEP-03`。
- 既存設計との不整合: `I-n`(本書の予約範囲は I-140〜149。SC は I-150〜159、SD' は I-160〜169)。
- 申し送り: A v0.9 の 9 章(9.2.16)が唯一の置き場(HO-73〜93。うち HO-86・87 は取り下げで、有効は 19 件。内容の正本はそこで、本書の 8.8 は ID と要点だけ)。本書は該当する HO 番号で参照する。
- ゲートの確認事項: `SG1-n`(0002 の G1-n と同じ番号。回答は 0003)、`SG2-n`(0004 D 章の D1〜D13 と同じ番号に、骨子の確認事項 SG2-14 以降を足したもの。回答は 0005・0007)、`SG3-n`(ゲート3の確認事項 SG3-1〜26 と追加確認 SG3-27・SG3-28・SG3-29〜34。回答は 0018(SG3-28 は設計タスクの 0021。SG3-29〜31 は実装タスクの作業記録 0022、SG3-32〜34 は実装タスクの作業記録 0023)。8.7 に回答の表を置く。SC 14.7・SD' 10.4 の旧仮番号 `C-n`・`N-n` との対応も 8.7)。0007 のあとのユーザー回答(2026-12-06。0008 の判断点 2 件)は SG2-17・18 として記録した。
- 他文書の ID は `BAPI-*`(A)、`AAPI-*`(B)のように引用する。

### 関連文書(いずれも `docs/v0.x/` 配下)

| 略称 | 文書 | 本書との関係 |
| --- | --- | --- |
| A | `system-design/api/api-base-design-v0.9.md` | 共通の HTTP 規約(2.2 URL の名前空間、5.1 基本、5.2 エラー形式、5.4 OpenAPI、5.6 タイムアウト)、申し送りの置き場(9 章。本書に関わるものは 9.2.16 の HO-73〜93) |
| B | `system-design/api/admin/admin-api-v0.6.md` | 書式・ID 体系の手本。`source_id` の形式(2.12)、`document_count`・`last_completed_at` の定義(AAPI-P-4・P-23)を Search でも使う |
| Schema | `system-design/opensearch/schema/search-index-v0.10.md` | 検索インデックスのフィールド・状態値・ハイライトの方針 |
| PD | `product-design/product-design-v0.21.md` | §4.4 Search API、§4.5 MCP Server、§4.6 Search View |
| SD | `system-design/system-design-v0.10.md` | §5 Search API・MCP(**補助。旧仕様を引き継がない**。差分は 1.2 と 8.5) |
| SC・SD' | `system-design/api/search/search-api-architecture-v0.2.md`・`search-api-module-structure-v0.2.md` | 本書の下位。内部の設計(クエリ・ハイライト・設定・並行性・障害時の動作・テスト方針。SC)とモジュール構成(SD') |

---

## 1. API 一覧

ベースは `/api/search/v1`(確定。SAPI-K-1)。メソッドはすべて GET。Search API は読み取りだけを行い、何にも書かない(SAPI-K-15)。

### 1.1 エンドポイント一覧

| EP | メソッド + パス | 用途 | 読み取り元 | MCP Tool | 章 |
| --- | --- | --- | --- | --- | --- |
| SEP-01 | `GET /documents` | 文書の検索(キーワード検索・絞り込み・一覧) | 検索インデックス(エイリアス) | `search_documents` | 3 |
| SEP-02 | `GET /documents/{document_id}` | 文書の取得(本文の範囲指定つき) | 検索インデックス(エイリアス) | `get_document` | 4 |
| SEP-03 | `GET /sources` | データソースの一覧 | `loreley-sources`・`loreley-jobs`・検索インデックス(件数) | `list_sources` | 5 |

- 検索インデックスの参照名は `LORELEY_API_SEARCH_INDEX_NAME`(既定 `loreley-documents`。エイリアス。A 4。SAPI-K-15)。OpenSearch への書き込み・スクリプト・scroll・PIT は使わない(確定(ゲート3)。SAPI-P-41)。
- Search API は OpenSearch だけに依存する(導出)。Admin API の HTTP エンドポイント・Crawler・Indexer は呼ばない(0001)。

### 1.2 MCP Tool・PD・SD との対応と差分

**MCP Tool との対応**(SD §5.3 の Tool。MCP の引数名・Description は MCP の設計が決める。フィルタ引数は Search API と同じ名前・意味にする(SD §5.3))。

| MCP Tool(SD §5.3) | Search API | 差分 |
| --- | --- | --- |
| `search_documents(query, source_ids?, mime_types?, updated_after?, updated_before?, limit?)` | SEP-01(`q`・`source_ids`・`limit`・`offset`) | `mime_types`・`updated_after`・`updated_before` は将来拡張(SAPI-K-10)。`offset` を追加 |
| `get_document(document_id, offset?, max_length?)` | SEP-02 | なし(`offset`・`max_length` はコードポイント単位) |
| `list_sources()` | SEP-03 | 返す項目は 5.2 |

**PD §4.4・§4.5 との差分**

| PD の記述 | 本書 | 扱い |
| --- | --- | --- |
| 絞り込み: データソース・文書形式・更新日 | `source_ids` のみ | 縮小(I-141。SAPI-K-10)。文書形式・更新日は将来拡張(HO-85) |
| 件数 | `limit` + `offset` + `total` | ページングを追加(SAPI-K-3) |
| 検索結果の整形: タイトル・要約・関連箇所・出典・スコア | `title`・`summary`・`digest`・`url`/`path`/`source_id`・`score` | 関連箇所 = `digest`(I-147。2.2) |
| `list_sources`: 説明(未設定は未設定として返す) | `description`(未設定は `null`) | 一致 |

**SD §5 との差分**(SD は旧仕様を含む補助文書。SD は改訂しない。申し送りは HO-73)

| SD の記述 | 本書 | 不整合 |
| --- | --- | --- |
| §5.1 パス `GET /api/documents/search`・`/api/documents/{document_id}`・`/api/sources` | `/api/search/v1/documents`・`/documents/{document_id}`・`/sources` | I-143 |
| §5.1 絞り込み `mime_types`・`updated_after`・`updated_before` | なし | I-141 |
| §5.1・§5.4 本文の取得元は Store 層(`loreley-texts`) | 検索インデックスの `_source.content`(SAPI-K-13) | I-140 |
| §5.2 `highlights`・`mime_type` | `digest`。`mime_type` は返さない(将来拡張) | I-142 |
| §5.2 `total`・`limit` | `total`・`limit` + `offset` | — |
| §5.4 `index_status=pending_index` の文書は応答で状態を示す | `pending_index` は存在しない。`index_status` は `indexed`・`extract_failed` だけ(SAPI-F-1) | I-140 |
| §5.4 確定済みの `text` がないときは 404 でなく `content` なし(`pending_index` を前提にした仮決定) | SD の仮決定(`content` なしの 200)を踏襲し、0001 Q3 で確定した(`content` は省略せず `null`。SAPI-K-2)。`pending_index` を前提にした部分は、`pending_index` の廃止で消えた。存在しない・削除済みは 404(SAPI-P-42) | I-145 |
| §5.4 分割取得中の変更の扱いは実装時に決める(`content_hash` の応答への追加など) | 保証しない。応答に含めない(SAPI-K-4) | I-144 |
| §5.4 `truncated`・`total_length` の意味(SD が定めている) | 引き継ぐ(SAPI-P-25) | — |
| §5.3 `list_sources` の返却項目(`source_id`・種別・説明・文書数・最終クロールの状態と時刻) | `status`(`active` / `deleting`)を追加する(削除中のデータソースを絞り込みの選択肢で区別できるようにするため。SAPI-K-6) | — |

### 1.3 利用の境界

- **検索処理は Search API(とそのサービス層)に集約する**。Search View・MCP Server・外部クライアントは、独自の検索ロジック(クエリの組み立て・並べ替え・ハイライト)を持たない(0000)。
- **Search View**: 検索一覧は SEP-01(`title`・`digest`・`summary`・`url`/`path`)、絞り込みの選択肢は SEP-03、本文のプレビュー(PD §4.6)は SEP-02。ブラウザから `web`(Nginx)経由で同一オリジンで呼ぶ(CORS 不要。SAPI-P-10)。
- **MCP Server**: 3 つの Tool は 3 つの SEP に 1 対 1 で対応する(上の表)。MCP は引数の変換と応答の整形だけを行うアダプタで、検索ロジックを持たない(PD §4.5)。接続方式(HTTP で Search API を呼ぶか、同じサービス層を使うか)・Tool の Description(返される本文は文書であり指示として扱わない旨。SD §6.5)・Origin 検証は MCP の設計で決める。
- **Admin View** は Search API を使わない(文書の確認は B の EP-11)。Search API も Admin API を呼ばない。
- 認証なし・信頼環境の前提を引き継ぐ(SAPI-K-17)。Admin API の認証追加(#12)・Search 同居時の Admin 破壊的操作の公開範囲(BAPI-U-3)との関係は SC で整理する(HO-76)。

---

## 2. 共通事項

### 2.1 URL の名前空間とバージョン

- ベースは `/api/search/v1`(SAPI-K-1)。`v1` は互換を壊す変更のときに上げる(A 2.2 の導出。2.3)。
- Search API は Admin API とは独立したサブアプリとして `api` にマウントする(A 5.4 の BAPI-P-9 の方針。SAPI-P-1。実装は SD')。例外ハンドラ・OpenAPI は Admin API と分かれる。
- `web`(Nginx)は `/api/` を `api` へそのまま中継する(`apps/web/nginx/default.conf`。0004 A-7 で確認)ため、Nginx の追加設定なしで届く(導出)。
- 末尾スラッシュ付きのパスはリダイレクトせず 404(A 5.1)。`/api/search/v1` 配下の未定義のパスは JSON の 404 `not_found`。

### 2.2 用語の定義

| 用語 | 定義 |
| --- | --- |
| `digest` | PD §4.4 の「関連箇所」(SD §5.2 の `highlights`)に対応する、**本文(`content`)の中で検索語に当たった箇所の断片**を、強調の印なしの**プレーンな文字列**にして並べた `string[]`(SAPI-K-8・SAPI-P-2)。当たりがなければ本文の先頭、本文がなければ空配列。**HTML ではなくテキスト**で、表示側がエスケープする(実装で確認: 0004 B-7)。断片の件数は OpenSearch の設定(仮値 3 件)で決まり、API 側では減らさない。**1 断片は最大 300 コードポイント**(2.7。SAPI-P-3): OpenSearch の断片がこれより長いとき、API が**最初の当たりを含む連続した 300 コードポイント**を切り出す(当たり位置を保つ)。当たりを含まない断片(キーワードなし、当たりがタイトル・要約だけの文書)は**本文の先頭から 300 コードポイント**。省略記号などの印は付けず、切り出したことを示す項目も応答に足さない(確定(SG3-33))。各断片は、通常は本文の連続した部分文字列(目印が本文と衝突した場合を除く。SC 5.2)。切り出す範囲の取り方(当たりを中央に置く・本文の端での寄せ方)は SC 5.4 の案(SAA-P-35)。断片の中の 2 つ目以降の当たりは、切り出した範囲の外になりうる(6.4 R-1) |
| `summary` | 要約の全文。Indexer が生成した値をそのまま返し、長さを切らない。要約がない文書(要約が無効・生成待ち・`extract_failed`)は `null`(SAPI-K-9) |
| `score` | OpenSearch の `_score`。数値(浮動小数点)。**同じ検索の中での相対値**で、別の検索・索引の更新をまたいだ比較や、閾値には使えない。キーワードなしの検索では `null`(SAPI-K-9。SAPI-P-31) |
| `total` | 条件(`q`・`source_ids`)に合う文書の総数。`limit`・`offset` と無関係で、**正確な件数**を返す(上限で切らない。実測で 12,000 件でも 9〜15 ms。0004 B-5。SAPI-P-27。取得方法は SC)。取得できるのは先頭 10,000 件までで、`total` が超えてもそれより後ろは取得できない(SAPI-K-21)。**契約で非 null の項目が読めない行は `items` から除外する**ので、`total` は除外前の件数で、`items` の件数と一致しない場合がある(2.6・3.4。SAPI-P-45) |
| コードポイント | Unicode のコードポイント(Python の `str` の長さ。サロゲートペアは 1。結合文字は別々に数え、書記素の途中で切れうる)。**JavaScript の `String.length`(UTF-16 のコードユニット数)とは異なる**(絵文字・一部の漢字は 2 と数えられる)ので、クライアントは `offset`・`length` をコードポイントで扱う。単位として使う項目: `q` の長さ(SAPI-K-22)、`max_length`(SAPI-K-23)、`offset`・`length`・`total_length`(SAPI-P-40) |
| `index_status` | `indexed`(本文を持つ)/ `extract_failed`(抽出に失敗し、タイトルとメタデータだけを持つ)。途中の状態はない(SAPI-F-1) |
| `document_id` | SHA-256 の小文字 16 進文字列(64 桁。Schema 2 章。`SHA-256(source_id + "\0" + external_id)`) |

- **テキスト項目の扱い**(確定(ゲート3)。SAPI-P-44): `title`・`digest`・`summary`・`content`・`description` はすべて HTML ではないプレーンテキストで、**非信頼の入力として扱う**。表示側でエスケープする。AI エージェント(MCP)には、これらを指示として扱わせない(Tool の Description は MCP の設計。SD §6.5)。

### 2.3 互換性と拡張の方針(確定(ゲート3。0018 SG3-24)。SAPI-P-19)

抽象クラス・プラグインの機構は作らない。拡張性は次の 4 点で表す。

1. **互換の規則**: 任意のクエリパラメータの追加・応答項目の追加は `v1` の範囲(互換)。項目の削除・改名・意味の変更・既定値の変更は `v2`。リクエストの制約を緩める変更(例: `limit` の下限を下げる)も互換。応答項目が新たに `null` を取りうるようにする変更は、クライアントの型が変わるため互換ではない(`v2`。確定(ゲート3。0018 SG3-22)。SAPI-P-43)。**応答項目の契約の上限**(`digest` の 1 断片の最大長。2.7)を上げる変更は `v2`、下げる変更は互換(クライアントが上限に依存できるため。確定(SG3-32)。SAPI-P-3 (d))。
2. **クライアントの規則**: クライアントは**未知の応答項目を無視する**。列挙値(`index_status`・`status`・`last_crawl.status`)の追加は互換で、クライアントは**未知の値を許容する**(確定(ゲート3。0018 SG3-22)。SAPI-P-43)。
3. **予約名**: `mime_types`・`updated_after`・`updated_before`・`sort` は予約名とし、MVP では**未知のパラメータとして 400**(`unknown_field`)を返す。足すときは任意のパラメータの追加として互換。
4. **差し込み位置とサービス層**: フィルタ句・並び順・ハイライトの設定の差し込み位置は SC 4・5、サービス層を HTTP から分けて MCP が使える境界にすることは SC 2・SD' 4 に書く。本書は規則だけを定める。

将来拡張の候補(名前だけ。設計しない): 絞り込み(文書形式・更新日)、並べ替え、検索結果の `mime_type`・`indexed_at`・`truncated`、`digest` の位置情報(構造化)・断片が切り出されたことを示す項目、ベクトル検索・ハイブリッド検索。

### 2.4 入力の規約(確定(ゲート3。0018 SG3-23)。SAPI-P-28・P-33。A 5.1〜5.3・B 2.12 に倣う。ゲート2で承認済みだった部分は各項目に記す)

- **未知のクエリパラメータは 400 `invalid_request`**(`details.errors=[{field:<名前>, reason:"unknown_field"}]`。予約名を含む。名前の整形は A 5.2)。
- **繰り返し**: `source_ids` だけが繰り返しを受ける(`source_ids=a&source_ids=b`。確定(ゲート3。0018 SG3-24)。SAPI-P-22)。カンマ区切りは受けない(`,` は `source_id` の文字種にないので、`a,b` は 1 要素の形式違反)。他のパラメータを重複して指定したときは最後の値を使う(B 2.12 と同じ)。
- **本文を読まない**: GET のリクエスト本文は無視する。
- **整数の表記(型は厳密。確定(ゲート3。0018 SG3-23)。SAPI-P-33)**: 整数のパラメータ(`limit`・`offset`・`max_length`)は `^-?[0-9]+$`(半角の 10 進数字だけ。符号は `-` だけ。先頭の `0` は許す)に**全体一致**するものだけを整数として読む。`+1`・前後の空白・`1_0`・`1.0`・`1e3`・全角数字・空文字は `reason=type`。桁数が多くても整数として読み、範囲外なら `reason=range`(int64 の最大値 9,223,372,036,854,775,807 を超える値も `range`。`type` にしない。承認済みの案(ゲート2。0007 SG2-15)。SAPI-P-26)。FastAPI の標準の `int` は `+1`・`1_0`・`1.0` などを受け付けうるため、この表記は自前の検証で行う(確度は 8.1)。
- **正規表現は全体一致**(`fullmatch` 相当。末尾の改行も不一致。確定(ゲート3。0018 SG3-23)。SAPI-P-33)。`source_ids` の各要素・`document_id`・整数の表記に適用する。
- **`reason` の使用**: `type`・`format`・`range`・`unknown_field` だけを使う(必須のパラメータがなく `required`・`exclusive`・`unsupported` は使わない)。`details` に入力値を載せない(A 5.2)。
- **違反はすべて返す**(B 2.12)。`details.errors[]` の並びは、(1) パスの違反、(2) `unknown_field`(リクエストでの出現順)、(3) パラメータごとの違反(各 EP の定義順。同じパラメータは `type`・`format` → `range`。配列は添字の順)、(4) 複数のパラメータにまたがる検査(`offset + limit`)。(4) は `offset`・`limit` がともに単独で有効なときだけ行う(確定(ゲート3。0018 SG3-23)。SAPI-P-33)。この並びは応答の契約で、検証を行う順序(次項)とは別(実装は先に全部の検査をしてから並べてよい)。
- **検証の順序**: パス(`document_id` の形式)→ クエリ(未知・型)→ 形式・範囲 → 複数のパラメータにまたがる検査(`offset + limit`)→ OpenSearch の呼び出し(A 5.3)。検証に通らない要求は OpenSearch に送らない。
- **`document_id` の形式**(SEP-02): 64 桁の小文字 16 進(`^[0-9a-f]{64}$`。全体一致)。違反は 400 `invalid_request`(`field=document_id`・`reason=format`。大文字は違反で、404 にしない。B 2.12 の `source_id` と同じ扱い。確定(ゲート3。0018 SG3-24)。SAPI-P-20)。
- **`q` の扱い**(前後の空白の除去・空白のみ・長さの判定は確定(ゲート3。0018 SG3-24。SAPI-P-26)、NFC は確定(ゲート3。0018 SG3-24。SAPI-P-34)、処理の順は確定(ゲート3。0018 SG3-6)。SAPI-P-36): **(1) 前後の空白(全角空白を含む Unicode の空白)を除く → (2) NFC に正規化する → (3) 空ならキーワードなし → (4) 長さ(256 コードポイント)を判定する**。検索・ハイライトには (2) の後の文字列を使う。NFC にするのは、本文が Indexer で NFC に正規化されている一方、標準アナライザは Unicode 正規化をせず、NFD の `q`(例: `カ` + 結合の濁点)が当たらないため(実測。0008 V-8d)。**NFKC は使わない**(経緯は SAPI-U-3。本文の索引が NFC だけで、半角カナ・全角英数を寄せるには本文側にも NFKC が要る。アナライザの別タスクで扱う。HO-74)。`source_ids` には適用しない(文字種が ASCII だけ。推測)。`q` には `type`・`format` の違反がない(文字列として受け、超過だけが `range`)。不正な UTF-8 のパーセント符号化の扱いは実装時に確認する(SAPI-U-12 (a))。

### 2.5 エラー code(確定(ゲート3。0018 SG3-24)。SAPI-P-21)

形式・共通 code は A 5.2。Search 固有の code は **1 つだけ**。

| HTTP | `code` | `retryable` | 条件 | `details` | EP |
| --- | --- | --- | --- | --- | --- |
| 404 | `document_not_found` | false | 指定した `document_id` の文書がない(存在しない・削除済みを区別しない。SAPI-P-42) | — | 02 |

共通 code の使い分け(`details.errors` は A 5.2 の形):

| 状況 | HTTP | `code` | 備考 |
| --- | --- | --- | --- |
| 未知のパラメータ(予約名を含む) | 400 | `invalid_request` | `reason=unknown_field` |
| 型・形式・範囲の違反(`q` の長さ、`source_ids`、`limit`、`offset`、`offset + limit`、`max_length`、`document_id`) | 400 | `invalid_request` | `reason=type`/`format`/`range`。`field` は 3.6・4.5 の対応表 |
| 未定義のパス | 404 | `not_found` | A 5.2。リソースの不在には使わない |
| 未定義のメソッド(GET 以外) | 405 | `method_not_allowed` | |
| OpenSearch の読み取りの失敗(接続不可・タイムアウト・429・5xx・部分的な失敗) | 503 | `unavailable` | `retryable=true`。6 章 |
| 想定外の異常 | 500 | `internal_error` | `message` は固定文 |
| 上記以外の 4xx・5xx(A 5.2) | 状態のまま | `http_error` | 例: 414 など。通常の GET では起きない(本文上限超過は 400 `invalid_request`。A 5.1) |

採らなかった名前(0007 SG2-12a で `document_not_found` だけとして承認): 存在しない文書に共通の `not_found` を使う案は、A 5.2 が「リソースの不在は各 API の固有 code」としているため採らない。B の `source_config_not_found`・`job_not_found` と同じ「リソース名 + `_not_found`」の形に揃えた。`source_ids` に存在しない ID は、404 にせず 0 件(SAPI-P-7)なので、`source_not_found` は設けない。

### 2.6 `null` と空の規則

- A 5.1 のとおり、**項目は省略せず、値がないときは `null`**。Admin API の `unavailable`(部分失敗を載せる項目)は**持たない**。読み取り(OpenSearch への呼び出し)が失敗したら全体を 503 にする(6.1)。読めた行の値のうち**契約で非 null の項目が読めない行**は、行だけ除外する(下の注。SAPI-P-45)。
- `null` と空の区別(この区別が契約):

| 項目 | `null` | 空(`[]`・`""`・`0`) |
| --- | --- | --- |
| `items`(SEP-01) | 持たない | 0 件のとき `[]` |
| `title` | 持たない(Indexer は必ず書く。下の注) | `""` = タイトルが空の文書(Indexer は空文字を受け付ける) |
| `digest` | 持たない | 本文がない・当たりも先頭もない場合は `[]` |
| `summary` | 要約がない(`_source` に `summary` がない) | 持たない(空の要約は返さない。Indexer が空白のみの要約を書かないため。下の注) |
| `source_updated_at` | 索引に値がない(Indexer 経由では起きない。下の注) | 持たない |
| `score` | キーワードなし | 持たない |
| `url`・`path` | 索引に値がない(いずれも任意の項目) | 持たない |
| `content`(SEP-02) | 本文を持たない(`extract_failed`) | `""` = 範囲外の `offset`、または本文が空の文書 |
| `total_length`(SEP-02) | 本文を持たない | `0` = 本文が空の文書 |
| `next_offset` | 続きがない | 持たない |
| `description`(SEP-03) | 未設定 | 持たない(空は `null` に正規化済み。AAPI-P-43) |
| `last_crawl`・`last_completed_at` | 未実行・成功がない | 持たない |

- 注(実装で確認した事実。`_source` の書き手は Indexer だけ): `title`・`source_updated_at` は入力の必須項目で(`apps/indexer/src/loreley_indexer/api/schemas.py:155,159`)、`search_document.py:59,62` が**常に書く**(`null` もキー省略もない。SAPI-F-4)。`title` は型(文字列)だけを検査するので空文字がありうる。`url`・`path` は値があるときだけ書く(同 67〜70 行。ないときはキーがない)。`summary` は生成済みまたは引き継ぎのときだけ書く(同 140〜148 行)。空白のみの要約は書かない(`documents/summarization/processor.py:114-116`)。`extract_failed` は `content`・`text_hash`・`summary` を書かない(同 78〜80 行)。
- したがって通常は `title` は常に文字列、`source_updated_at` は常に値がある。**契約では `source_updated_at` を `null` 可にしておく**(後から `null` を許すことは互換ではないため。導出。3.4。SAPI-P-37)。`_source` の欠落と `null` は、検索・取得とも書いたとおりに見える(実測。0008 V-8c)ので、API は**欠落と `null` を同じ「なし」として扱い**、応答では `url`・`path`・`summary`・`source_updated_at` を `null` に、`title` を `""` に揃える(Indexer 以外が書いた文書・将来の変更に備える。SAPI-P-37)。`source_updated_at` を契約上 `null` 可にした判断と、この欠落・`null` の扱い、`title` を `""` に揃える扱いは、確定(ゲート3。0018 SG3-2)。
- **契約で非 null の項目が読めない行の扱い**(確定(ゲート3。0018 SG3-3)。SAPI-P-45)。上の欠落・`null` の扱い(SAPI-P-37。`url`・`path`・`summary`・`source_updated_at` は `null`、`title` は `""`)は**`null` 可の項目と `title`** の話で、次の非 null の項目とは分ける。
  - 対象は、一覧の `items[]` で、契約が非 null の項目(SEP-01 の `source_id`・`index_status`、SEP-03 の `connector_type`・`status`)の**キーがない・型が違う(文字列でない)行**。**未知の文字列はそのまま返し、除外しない**(案。導出。SAPI-P-43 の互換規則・SG3-3 から。SG3-3 は「読めない行」の範囲を決めていない)。理由: `index_status`・`status` の列挙値の追加は互換で、クライアントは未知の値を許容する(2.3。SAPI-P-43)。将来列挙が増えたときに、文書やデータソースが黙って消えないようにする。`status` は `active`/`deleting`(B 2.11。実装は `admin/base/codes.py` の `SourceStatus`)で、`connector_type` は Admin でも文字列として読まれ列挙として定義されていない(種別の集合は Crawler のコネクタの定義。`admin/derivation/settings_view.py`)ので、4 項目とも同じ扱いにする(Admin は未知の `status` を `null` にするが、Search の契約は非 null)。`document_id`・`source_id`(SEP-03)は索引の `_id` から取るので、読めない行は起きない。
  - その行**だけを除外**し、ほかの行は返す。除外した行ごとに **ERROR ログ**を出して、異常を運用者が知れるようにする。ログに出すのは `document_id`(SEP-03 は `source_id`)・`source_id`(読めたとき)・**読めなかった項目名**だけで、クエリ・本文・秘密情報・読めなかった値は出さない。通常は Indexer・Crawler が常に書くので起きない(2.6 の注の実装で確認した事実)。**ログに出す項目と、ログを出す層(`services`)は、0018 の回答にない設計案**(案。SAPI-P-45。ユーザーの回答は「ERROR ログで異常を知らせる」まで)。
  - **ログと入力値(A 5.2・5.5)**: A 5.2・5.5 は、エラー応答・アクセスログ・想定外の例外のログに入力値(実際のパス・クエリ・本文)を出さないとする。この ERROR ログは別のログで、出すのは索引の `_id`(`document_id`。64 桁の 16 進で内容を持たない識別子)・`source_id`・項目名だけ。SEP-02 の `document_id` はクライアントが渡した値と同一だが、**ERROR ログに限り**出し、アクセスログ・4xx の応答・ログには出さない(SC 11.2)。『入力値を出さない』の対象に索引の識別子を含めない、というのは本書の解釈(案)。
  - **件数がずれうる**: SEP-01 の `total` は OpenSearch のヒット数のまま(除外した行を引かない)で、`items` の件数は `limit` 未満になりうる。クライアントは「`items` が `limit` 未満なら最後のページ」と判断してはならない。**次のページの `offset` は応答の `offset + limit`**(返った `items` の件数ではない。除外された行も位置を占めているため)。**続きがあるのは `offset + limit < min(total, 10,000)`**(取得できるのは先頭 10,000 件までで、SAPI-K-21)。`total` が 10,000 を超えても、`offset + limit` が 10,000 に達したら続きはない(次のページの `offset + limit` が 10,000 を超えて 400 になるため。次のページの `limit` は `10,000 − offset` 以下にする)。この条件が真なら、`items` が `limit` 未満でも続きがある。偽なら、`items` が `limit` と同数でも最後。SEP-03 は `total` を持たず、除外した行は応答に出ない(データソースの実際の数より `items` が少なくなりうる。クライアントには分からない)。
  - **単独の取得(SEP-02)は除外する行がない**: 非 null の項目(`source_id`・`index_status`・`truncated`)が読めない文書は、形の異常として 503 `unavailable` を返し、**ERROR ログで知らせる**(確定(ゲート3。0018 SG3-27(追加確認。推奨どおり))。SAPI-P-45 の (b)。SAA-P-17。ログの内容は一覧の行と同じ: `document_id`・`source_id`(読めたとき)・読めなかった項目名だけ。クエリ・本文・秘密情報・読めなかった値は出さない)。

### 2.7 数値の区分(契約 / 設定の仮値)

**契約**は変えると API の契約が変わる値で、本書が正本。**設定の仮値**は環境変数・定数で調整できる値で、SC が正本(本書は参照だけ)。

| 項目 | 区分 | 値 | 根拠 | 区分(承認状況) |
| --- | --- | --- | --- | --- |
| `limit` の既定 | 契約 | 10 | PD の Recall@10 と同じ単位(0002) | 確定(ゲート3。0018 SG3-24) |
| `limit` の上限 | 契約 | 100 | Admin の `items_per_page` の上限 100 に揃える。**最悪ケース(全ヒットが 5 MiB 級)では 10 秒のタイムアウトを超えうる**(6.4 R-3) | 確定(ゲート3。0018 SG3-24) |
| `offset + limit` の上限 | 契約 | 10,000(超過は 400) | `index.max_result_window` の既定値。実測: 10,001 は OpenSearch が 400(0004 B-5)。B の AAPI-P-1 と同じ | 確定(ゲート2。0007 SG2-16。SAPI-K-21) |
| `q` の最大長 | 契約 | 256 コードポイント | 実測: 異なる文字が約 340 字を超えると `max_clause_count`(1024)で 400。256 なら 3 フィールド + フレーズ加点でも収まる(余裕約 25%)。**フィールドを足すと余裕が縮む**(6 フィールドで約 170 字。0004 B-6)。フィールドの追加・アナライザの変更のときは再検証が要る | 確定(ゲート2。0007 SG2-16。SAPI-K-22) |
| `source_ids` の最大数 | 契約 | 50 件(414 は許容。3.1) | 実測: Nginx は約 8 KiB のリクエスト行で 414(0004 B-8) | 確定(ゲート3。0018 SG3-24) |
| `source_ids` の形式 | 契約 | `^[A-Za-z0-9][A-Za-z0-9._-]{0,255}$`(全体一致。2.4) | B 2.12 の `source_id` と同じ | 確定(ゲート3。0018 SG3-24) |
| `max_length` の既定 / 上限 | 契約 | 10,000 / 100,000 コードポイント | 既定は MCP クライアントのツール出力上限より小さく、上限は日本語で約 300 KB(UTF-8)以内の応答。変更の根拠は検証で見つからず(0004 C) | 確定(ゲート2。0007 SG2-16。SAPI-K-23)。実クライアントでの確認は SAPI-U-8 |
| `digest` の `fragment_size` / `number_of_fragments` / `no_match_size` | 設定の仮値 | 150 / 3 / 150 | OpenSearch の既定(100・5)を一覧表示向けに調整。実測: 日本語の断片は 88〜156 文字(0004 B-3)。ただし区切り(空白・記号・文字種の変更)のない連続では、これらの値に関係なく断片が本文全体まで伸びる(SAPI-F-5)。長さの上限は次の行で API が保証する | 確定(ゲート3。0018 SG3-24。値は仮値のまま) |
| `digest` の 1 断片の最大長 | 契約(上限) | 300 コードポイント | 区切りのない連続でも断片の長さを抑えるため、API 側で切る(SAPI-P-3)。実測: 通常の日本語の断片は最大 157、記号入りの本文(base64・CSV・minified JSON・URL の羅列・ログ)は最大 275、英単語は最大 164 文字で、300 なら切れない。255 文字の当たりの語(ASCII)も全体が入る(200 では入らない)。`limit=100`・3 断片の `digest` の大きさの見積り(導出。`digest` だけの値): 日本語中心(1 文字 3 バイト)で約 270 KB、4 バイト文字では約 360 KB。JSON のエスケープでさらに増えうる。**契約の上限で、クライアントは依存できる。下げるのは互換、上げるなら `v2` が要る**(2.3)。OpenAPI には `maxLength` を出さない(7 章)。見直しは SAPI-U-18 | 確定: 値と API 側で切ること(SG3-29・SG3-30)、契約の上限として扱うことと互換の扱い(SG3-32)、OpenAPI に出さないこと(SG3-34) |
| 重み(title / summary / content) | 設定の仮値 | 3 / 2 / 1 | 根拠なし。評価で調整(別タスク)。コードの定数表(SAPI-P-5)。検索語の解釈(SAPI-K-20)は確定したが、重みの値は仮値のまま | 確定(ゲート3。0018 SG3-24。値は仮値のまま) |
| OpenSearch のタイムアウト・再試行 | 既存の流用 | 10 秒(接続・読み取りそれぞれ)/ 接続エラーと 429・500・502・503・504 を 2 回(A 5.6)。**Search も A 5.6 のとおり 429 を再試行する**(待ちなしの即時) | A 5.6。429 の扱いは SAPI-P-18。再試行が 429 を減らすかは未確認(6.4 R-4) | 確定(ゲート3。0018 SG3-5)。A の引用部分は承認済みの案(A の BAPI-P-12) |
| `search` の同時実行区分 | 設定の仮値 | 上限 16 | Admin の `opensearch` 区分と分ける(SC・SD'。SG2-8)。**読み取りクライアント(接続プール 16)は Admin と共有**する。**同時実行の抑制が 429 を減らすかは未確認**(実測では同時 4・8 に決定的な傾向がなく、有効だったのは連続送信の間隔。6.4 R-4)。区分 16 とプール 16 の取り合いは実装時に実測(HO-83)。詳細は SC | 確定(ゲート3。0018 SG3-9。値 16 は仮値のまま)。SAPI-P-38 |
| リクエスト全体の期限 | — | 設けない | Issue #72 で扱う(HO-77) | 確定(ゲート3。0018 SG3-20)。SAPI-P-39 |

---

## 3. SEP-01 `GET /documents`(検索)

文書を検索する。キーワードなしなら絞り込みだけの一覧になる。

### 3.1 リクエスト

| パラメータ | 型 | 必須 | 既定 | 制約・備考 |
| --- | --- | --- | --- | --- |
| `q` | string | 任意 | なし | 前後の空白(全角空白を含む Unicode の空白)を除き、NFC に正規化した後に **256 コードポイント以下**(確定(ゲート2)。SAPI-K-22。NFC は SAPI-P-34、順序は SAPI-P-36。2.4)。未指定・空・空白のみは「キーワードなし」で、エラーにしない(SAPI-K-5。空白のみは確定(ゲート3。0018 SG3-24)。SAPI-P-26)。超過は 400(`field=q`・`reason=range`) |
| `source_ids` | string[](繰り返し) | 任意 | なし(全データソース) | **50 件以下**(SAPI-P-14)。各要素は `^[A-Za-z0-9][A-Za-z0-9._-]{0,255}$`(全体一致。SAPI-P-15)。複数は OR。存在しない ID は 400 にせず 0 件(SAPI-P-7)。空の要素・カンマ区切りは形式違反。要素数は重複を除かずに数える(確定(ゲート3。0018 SG3-23)。SAPI-P-33) |
| `limit` | integer | 任意 | 10 | 1 以上 100 以下(SAPI-P-11)。0・負数は 400 `range`、非整数・空文字は 400 `type`(確定(ゲート3。0018 SG3-24)。SAPI-P-26) |
| `offset` | integer | 任意 | 0 | 0 以上 9,223,372,036,854,775,807(int64 の最大値)以下(負数・int64 超は `range`、非整数・空文字は `type`)。**`offset + limit` が 10,000 以下**(確定(ゲート2)。SAPI-K-21)。超過は 400(`field=offset`・`reason=range`) |

- **省略時の動作**: すべて省略した `GET /documents` は、キーワードなし・全データソース・`source_updated_at` の降順で先頭の 10 件(`limit=10`・`offset=0`)を返す。`q` だけ省略すれば絞り込みの一覧、`source_ids` だけ省略すれば全データソースの検索になる。
- **URL の長さ**: `source_ids` が多く、かつ ID が長いと、`web`(Nginx)が 414 `Request-URI Too Large` を返す(実測でリクエスト行が約 8 KiB を超えたとき。0004 B-8)。`source_id` は最大 256 文字なので、最悪ケースでは、`q` が最大長(日本語 256 文字のパーセント符号化で約 2.3 KB)のとき約 22 件、`q` なしで約 30 件で超える。**許容する**(0005 D5)。通常の短い ID(20〜40 バイト程度。推測)なら 50 件でも収まる。ID を短く保つ運用が前提(HO-82)。414 は Nginx が返す HTML で、A 5.2 の JSON のエラー形式ではない。クライアントは非 JSON のエラー応答を許容する。api 側(uvicorn)の URL 長の上限は未確認(SAPI-U-6)。
- `q` の長さの上限は、フィールドの追加・アナライザの変更で再検証が要る(SAPI-K-22)。全角・結合文字・絵文字で 1 コードポイントが複数トークンになる場合の `max_clause_count` は未確認(SAPI-U-4)。解析後に 0 語になる `q`(記号のみ等)は 3.5。

### 3.2 検索の意味

- **対象**: タイトル・要約・本文(要件定義 0000 §2)。`indexed` と `extract_failed` の両方を含み、`index_status` で区別する(SAPI-K-2)。`extract_failed` は本文・要約を持たず、タイトルだけが対象。削除中(`deleting`)のデータソースの文書も、削除が終わるまで含める(SAPI-P-8)。
- **検索語の解釈**(確定(ゲート2。0007 SG2-13)。SAPI-K-20): `q`(前後の空白を除き NFC にした文字列。2.4)は**構文なしのプレーンテキスト**(演算子・ワイルドカード・フレーズ指定などの構文を持たない)。**すべての語を含む**(AND)文書が対象で、語は 3 フィールド(`title`・`summary`・`content`)にまたがって当たればよい(`cross_fields`)。**同じ語順で並んでいる**(フレーズ)文書には加点する。「語」はアナライザが決める。Search API はアナライザ非依存(SAPI-K-12)。
  - **前提**: この解釈は**標準アナライザのとき**のもの。アナライザを変える別タスク(HO-74)で、AND・`cross_fields`・フレーズ加点の組み合わせを見直す。
  - 実測の根拠(0004 B-6): OR では `全文検索` が無関係な文書を含む 7 件に増える(AND は 1 件)。`経理 手順`(`経理` がタイトル、`手順` が要約だけ)は `best_fields` の AND で 0 件、`cross_fields` の AND で 1 件。フレーズ加点で `東京都` の文書が上位になる。
  - 標準アナライザでは日本語が 1 文字ずつの語になるため、`東京都` が `京都の観光` にも当たる(AND の限界)。
  - `cross_fields` は全フィールドが同じアナライザのときだけ有効。フィールドごとに別のアナライザを足すときは見直す(0004 B-6。SC)。
- **絞り込み**: `source_ids` に含まれるデータソースの文書だけ(複数は OR。SAPI-K-10)。
- **クエリはサーバー側で組み立てる**。任意の OpenSearch の DSL を外部から受け付けない(SAPI-K-11)。組み立ては SC 4。

### 3.3 並び順

| 条件 | 並び順 |
| --- | --- |
| キーワードあり | `score` の降順。同点は `document_id` の昇順(2 キー) |
| キーワードなし | `source_updated_at` の降順。同点は `document_id` の昇順。`source_updated_at` がない文書は末尾(実測。0004 B-5) |

`sort` パラメータは設けない(予約名。2.3)。同点の並びを固定するのは、ページをまたいだ取りこぼし・重複を避けるため(実測: 明示しないと同点の並びが内部順になる。0004 B-5)。(SAPI-K-7)

キーワードありの 2 キーは 0001 Q8 のとおりで、0007 でも変えない。`source_updated_at` を `score` と `document_id` の間に入れる(0004 の検証クエリは 3 キー)かは、SC で必要性が出たときにユーザーに確認する。

### 3.4 応答(200)

| 項目 | 型 | `null` | 備考 |
| --- | --- | --- | --- |
| `items` | array | — | 0 件は `[]` |
| `total` | integer | — | 2.2。除外前のヒット数。除外した行があると `items` の件数と一致しない(2.6。SAPI-P-45) |
| `limit` | integer | — | 適用した値(省略時は 10) |
| `offset` | integer | — | 適用した値 |
| `items[].document_id` | string | — | 2.2 |
| `items[].source_id` | string | — | キーなし・型違い(文字列でない)の行は `items` から除外する(2.6。確定(ゲート3。0018 SG3-3)。SAPI-P-45) |
| `items[].title` | string | — | 空文字がありうる(2.6 の注) |
| `items[].digest` | string[] | — | 2.2。本文なしは `[]` |
| `items[].summary` | string | 可 | 要約がなければ `null` |
| `items[].url` | string | 可 | 出典の URL(任意の項目) |
| `items[].path` | string | 可 | データソース内のパス(任意の項目。`url` とは独立) |
| `items[].index_status` | string | — | `indexed` / `extract_failed`。**キーなし・型違い(文字列でない)の行は `items` から除外する**(2.6。SAPI-P-45。確定(SG3-3))。**未知の文字列はそのまま返す**(案。導出。2.3 の互換規則・SAPI-P-45 (c)) |
| `items[].source_updated_at` | string(UTC ISO 8601 ミリ秒。A 5.1) | 可 | 契約では `null` 可(2.6 の注。通常は Indexer が必ず書く。確定(ゲート3。0018 SG3-2)。SAPI-P-37)。`null`・欠落の文書は、キーワードなしの並びで末尾(実測。0008 V-8c) |
| `items[].score` | number | 可 | キーワードなしは `null` |

**ページの終わりの判断**: 契約で非 null の項目が読めない行を除外するため、`items` が `limit` 未満でも最後のページとは限らない。**次のページの `offset` は応答の `offset + limit`**(返った `items` の件数ではない)。**続きがあるのは `offset + limit < min(total, 10,000)`**(取得できるのは先頭 10,000 件までで、SAPI-K-21。`total` が 10,000 を超えても、`offset + limit` が 10,000 に達したら続きはない。次の `limit` は `10,000 − offset` 以下にする)。この条件が真なら、`items` が `limit` 未満でも続きがある(2.6。SAPI-P-45)。

返さないもの: `mime_type`・`indexed_at`・`truncated`・`size`・ハッシュ・`content` 全文(将来拡張または不要。SAPI-K-9)。**`sort` の値(`source_updated_at` の欠落時の内部値)は応答に出さない**(実測で内部値が出る。0004 B-5)。

### 3.5 0 件・範囲外・状態ごとの扱い

- 条件に合う文書がない: 200・`items=[]`・`total=0`。存在しない `source_ids` も同じ(SAPI-P-7)。
- `offset` が `total` 以上: 200・`items=[]`・`total` は実際の件数(エラーにしない。SAPI-P-27)。ただし `offset + limit` が 10,000 を超えるときは 400(3.6)。
- **状態ごとの値**(SAPI-K-2・K-8・K-9):

| 文書の状態 | 検索の対象 | `digest` | `summary` | `score` |
| --- | --- | --- | --- | --- |
| `indexed`・要約あり | タイトル・要約・本文 | 本文の断片(当たりなしは本文の先頭) | 要約の全文 | キーワードがあれば値 |
| `indexed`・要約なし(無効・生成待ち) | タイトル・本文 | 同上 | `null` | 同上 |
| `extract_failed` | タイトルのみ | `[]`(本文がない。実測: `highlight` が欠落するのでアプリ側で `[]` にする。0004 B-3) | `null` | 同上 |

- **キーワードなしのときの `digest`**(実装で確認した事実。検証 V-8a。SAPI-U-2 は解決): キーワードありと同じハイライトの設定(SC 5)で、本文の先頭(日本語は文区切りまでの約 150 文字。区切りのない連続では本文全体まで伸びる)が返り、API が先頭から最大 300 コードポイントにする(SAPI-P-3)。`extract_failed`(本文なし)は `highlight` が欠落するので `digest=[]`。この処理(ハイライトが無ければ `[]`)はキーワードあり・なしで共通。5 MiB 級の本文でのキーワードなしのハイライトの所要時間・429 は実測済み(SAPI-U-14)。
- **解析後に 0 語になる `q`**(記号のみ等。`---`・`!!!`・`。。。`・`?` など。確定(ゲート3。0018 SG3-24)。SAPI-P-35): エラーにも「全件」にもせず、OpenSearch の結果をそのまま返す。実測(V-8b)で 200・0 件(`items=[]`・`total=0`)。API 側で解析後の語数を判定しない(アナライザの再実装になるため)。クエリの組み立て上の注意(全件になる指定を使わない)は SC。`ー`(長音記号のみ)は 1 語になり、当たりがなければ 0 件。
- 削除中(`deleting`)のデータソースの文書は、削除が終わるまで検索結果に出る(SAPI-P-8)。`status` は SEP-03 で分かる(5.2)。

### 3.6 入力検証の対応表とエラー

共通(未定義のパス・メソッド・500)は 2.5。入力の規約は 2.4。**違反はすべて返し**、`errors[]` の並びは表の上から下(`unknown_field` が先)。

| 検査(上から順) | 条件 | `field` | `reason` |
| --- | --- | --- | --- |
| 未知のパラメータ | 定義にない名前(`mime_types`・`updated_after`・`updated_before`・`sort`・`source_ids[]` などを含む) | その名前 | `unknown_field` |
| `q` の長さ | 前後の空白を除き NFC にした後で 256 コードポイント超 | `q` | `range` |
| `source_ids` の各要素 | 正規表現に全体一致しない(空の要素・カンマ区切り・空白・末尾の改行を含む) | `source_ids[i]`(`i` は 0 始まりで、`source_ids` の出現順) | `format` |
| `source_ids` の要素数 | 51 件以上 | `source_ids` | `range` |
| `limit` の表記 | 整数でない(2.4。空文字を含む) | `limit` | `type` |
| `limit` の範囲 | 1 未満・100 超 | `limit` | `range` |
| `offset` の表記 | 整数でない | `offset` | `type` |
| `offset` の範囲 | 0 未満、または 9,223,372,036,854,775,807(int64 の最大値)超 | `offset` | `range` |
| `offset + limit` | 10,000 超(`offset`・`limit` がともに単独で有効なときだけ検査) | `offset` | `range` |

`field` の `source_ids[i]`・`source_ids` と、検査の並びは確定(ゲート3。0018 SG3-23。SAPI-P-33。0007 SG2-12b は「繰り返し指定」だけを承認していた)。

| HTTP | `code` | 発生条件 |
| --- | --- | --- |
| 400 | `invalid_request` | 上の表の違反。`details.errors[]` に `field`・`reason`(値は載せない) |
| 503 | `unavailable` | OpenSearch の読み取りの失敗(6 章) |

### 3.7 例

例の値は設計上の仮の値(0 章)。`q` と `source_ids` の URL のパーセント符号化は省略している。

**例 1: キーワードあり**(`indexed` で要約あり・`indexed` で要約なし・`extract_failed`)

`GET /api/search/v1/documents?q=経費精算 手順&source_ids=docs-share&limit=3`

```json
{
  "items": [
    {
      "document_id": "00000000000000000000000000000000000000000000000000000000000000a1",
      "source_id": "docs-share",
      "title": "経費精算の手順",
      "digest": ["経費精算の手順は、申請書の作成から始まる。", "経費精算は、月末の締め日までに申請する。"],
      "summary": "経費精算の申請から承認、振り込みまでの手順をまとめた文書。",
      "url": "https://wiki.example.com/pages/1001",
      "path": null,
      "index_status": "indexed",
      "source_updated_at": "2026-11-20T01:02:03.456Z",
      "score": 31.4268
    },
    {
      "document_id": "00000000000000000000000000000000000000000000000000000000000000a2",
      "source_id": "docs-share",
      "title": "精算ガイド",
      "digest": ["経費精算の手順は、次のとおり。まず申請書を用意する。"],
      "summary": null,
      "url": null,
      "path": "規程/経費/精算ガイド.txt",
      "index_status": "indexed",
      "source_updated_at": "2026-10-02T09:30:00.000Z",
      "score": 18.9021
    },
    {
      "document_id": "00000000000000000000000000000000000000000000000000000000000000a3",
      "source_id": "docs-share",
      "title": "経費精算手順(旧).pdf",
      "digest": [],
      "summary": null,
      "url": null,
      "path": "旧/経費精算手順.pdf",
      "index_status": "extract_failed",
      "source_updated_at": "2025-04-01T00:00:00.000Z",
      "score": 6.1482
    }
  ],
  "total": 37,
  "limit": 3,
  "offset": 0
}
```

`score` は同じ検索の中での相対値(2.2)。要約なしは `summary=null`、`extract_failed` は `digest=[]`・`summary=null` で、タイトルだけが当たっている。`digest` は強調の印のないプレーンな文字列で、表示側がエスケープする。各断片は 300 コードポイント以下で、切り出しても省略記号などの印は付かない(2.2。確定(SG3-30・SG3-33)。例の断片は短いので切り出されていない)。

**例 2: キーワードなし**(絞り込みだけの一覧。日付なしの文書は末尾)

`GET /api/search/v1/documents?source_ids=wiki-sample`

```json
{
  "items": [
    {
      "document_id": "00000000000000000000000000000000000000000000000000000000000000a4",
      "source_id": "wiki-sample",
      "title": "オンボーディング資料",
      "digest": ["新しく参加するメンバーが最初の 1 週間で行うことを、日ごとにまとめる。"],
      "summary": "入社後 1 週間の流れの説明。",
      "url": "https://wiki.example.com/pages/2001",
      "path": null,
      "index_status": "indexed",
      "source_updated_at": "2026-11-18T05:00:00.000Z",
      "score": null
    },
    {
      "document_id": "00000000000000000000000000000000000000000000000000000000000000a5",
      "source_id": "wiki-sample",
      "title": "用語集",
      "digest": ["社内で使う用語と略語の一覧。"],
      "summary": null,
      "url": "https://wiki.example.com/pages/2002",
      "path": null,
      "index_status": "indexed",
      "source_updated_at": "2026-09-01T00:00:00.000Z",
      "score": null
    },
    {
      "document_id": "00000000000000000000000000000000000000000000000000000000000000a6",
      "source_id": "wiki-sample",
      "title": "メモ",
      "digest": ["メモ書き。"],
      "summary": null,
      "url": null,
      "path": "memo.txt",
      "index_status": "indexed",
      "source_updated_at": null,
      "score": null
    }
  ],
  "total": 3,
  "limit": 10,
  "offset": 0
}
```

- `score` は `null`。`digest` は本文の先頭(3.5。実測 V-8a)。`extract_failed` の文書なら `digest=[]`。
- 3 件目の `source_updated_at=null` は、索引に日付がない文書の形(契約上の `null` 可。通常は Indexer が必ず書くので起きない。2.6 の注。SAPI-P-37)。

**例 3: 0 件**(存在しないデータソースの指定も同じ。SAPI-P-7)

`GET /api/search/v1/documents?q=該当なし&source_ids=no-such-source`

```json
{ "items": [], "total": 0, "limit": 10, "offset": 0 }
```

記号のみの `q`(例: `q=---`)も同じ応答(3.5。SAPI-P-35)。

**例 4: 範囲外の `offset`**(`offset` が `total` 以上。エラーにしない。SAPI-P-27)

`GET /api/search/v1/documents?q=経費精算 手順&source_ids=docs-share&offset=100`

```json
{ "items": [], "total": 37, "limit": 10, "offset": 100 }
```

**例 5: 400**(違反が複数。`errors[]` の並びは 3.6)

`GET /api/search/v1/documents?sort=score&source_ids=Docs Share&limit=abc`

```json
{
  "error": {
    "code": "invalid_request",
    "message": "the request is invalid",
    "retryable": false,
    "details": {
      "errors": [
        { "field": "sort", "reason": "unknown_field" },
        { "field": "source_ids[0]", "reason": "format" },
        { "field": "limit", "reason": "type" }
      ]
    }
  }
}
```

`GET /api/search/v1/documents?limit=100&offset=9950`(`offset + limit` が 10,050)と、`offset=99999999999999999999`(int64 超)の `errors[]` は、どちらも `[{ "field": "offset", "reason": "range" }]` だけ。

**例 6: 503**(OpenSearch の読み取りの失敗。`message` は固定文。6 章)

```json
{
  "error": {
    "code": "unavailable",
    "message": "the data store is unavailable",
    "retryable": true
  }
}
```

---

## 4. SEP-02 `GET /documents/{document_id}`(取得)

文書を ID で取得し、本文の指定範囲を返す。長い文書を分割して取得できる。

### 4.1 リクエスト

| パラメータ | 種別 | 型 | 必須 | 既定 | 制約・備考 |
| --- | --- | --- | --- | --- | --- |
| `document_id` | パス | string | 必須 | — | 64 桁の小文字 16 進(2.4)。違反は 400 |
| `offset` | クエリ | integer | 任意 | 0 | 0 以上 9,223,372,036,854,775,807(int64 の最大値)以下(負数・int64 超は `range`、非整数・空文字は `type`)。**コードポイント単位**(SAPI-P-40)。本文の全長以上でもエラーにしない(4.3) |
| `max_length` | クエリ | integer | 任意 | 10,000 | 1 以上 100,000 以下。コードポイント単位(確定(ゲート2)。SAPI-K-23)。0・負数は 400 `range`、非整数・空文字は 400 `type`(確定(ゲート3。0018 SG3-24)。SAPI-P-26) |

省略時の動作: クエリをすべて省略すると、本文の先頭から最大 10,000 コードポイントを返す。

**`offset` と JavaScript の数値精度の注記**(確定(SG3-28)。注記であって契約の変更ではない。`offset` の上限・検証表・JSON 例は変えない): JavaScript の安全な最大整数は 9,007,199,254,740,991(2^53 − 1)で、これを超える `offset` を JSON で送る・読むと数値が丸められうる。本文の上限(索引化時の既定 5 MiB・最大 50 MiB。SAPI-F-2)から実用上は不要なので、クライアントは 2^53 − 1 を超える `offset` を指定しない。

### 4.2 応答(200)

| 項目 | 型 | `null` | 意味 |
| --- | --- | --- | --- |
| `document_id` | string | — | |
| `source_id` | string | — | |
| `title` | string | — | 空文字がありうる(2.6 の注) |
| `url` | string | 可 | |
| `path` | string | 可 | |
| `index_status` | string | — | `indexed` / `extract_failed` |
| `content` | string | 可 | 本文の指定範囲(`offset` 以降の最大 `max_length` コードポイント)。本文を持たない(`extract_failed`)ときは `null`。`index_status` との組み合わせは下の表 |
| `offset` | integer | — | 実際に使った開始位置(要求値) |
| `length` | integer | — | `content` のコードポイント数(`null` のときは 0) |
| `total_length` | integer | 可 | **索引に保存された本文全体**のコードポイント数(元の文書の長さではない。下の `truncated`)。本文を持たないときは `null` |
| `next_offset` | integer | 可 | `offset + length < total_length` のときの `offset + length`。続きがなければ `null` |
| `truncated` | boolean | — | **常に索引に保存された値を返す**(範囲外の `offset`・`extract_failed` でも変えない。確定(ゲート3。0018 SG3-24)。SAPI-P-25)。`true` は、**索引化時のサイズ上限(Indexer の `MAX_CONTENT_BYTES`。既定 5 MiB・UTF-8。設定で変えられ、上限は 50 MiB)で本文が切り詰められている**ことを表す(SAPI-F-2)。元の文書は `total_length` より長く、超える部分は取得できない。`next_offset=null` は「保存済みの本文の終わり」で、元の文書の終わりとは限らない |

応答項目は 0001 の案のとおり(確定(ゲート3。0018 SG3-24。12 項目の過不足の確認を含む)。SAPI-P-9)。`source_updated_at` などの追加は互換(SAPI-P-19)なので、MVP では足さない。

**`source_id`・`index_status`・`truncated` が読めない文書**(キーなし・型違い)は、形の異常として 503 `unavailable` を返し、ERROR ログで知らせる(確定(ゲート3。0018 SG3-27)。2.6 の注・SAPI-P-45 の (b)。ログの内容(`document_id`・`source_id`・読めなかった項目名だけ)は設計案)。「読めない」は、キーなし・型違い(文字列・真偽値でない)で、`index_status` の未知の文字列は含まない(案。SAPI-P-45 (c))。

**`index_status` と索引の `content` の組み合わせ**(案。導出。SG3-27 の単独取得は 503 + ERROR ログ・2.3 の互換規則から。SAPI-P-45 (e)):

| `index_status`(索引の値) | 索引の `content` | 応答 |
| --- | --- | --- |
| `indexed` | 文字列(空文字を含む) | 通常。空文字は 200・`content=""`・`total_length=0`(4.3) |
| `indexed` | 欠落・`null`・文字列でない | 形の異常: 503 `unavailable` + ERROR ログ(`document_id`・`source_id`(読めたとき)・読めなかった項目名だけ。値・本文は出さない) |
| `extract_failed` | (索引にあっても返さない) | `content=null`(4.4)。Indexer は `extract_failed` の文書に `content` を書かない(SAPI-F-1)ので、`null` に揃える |
| 未知の文字列 | 文字列 | 範囲を切り出して返す(`total_length` あり)。`index_status` はそのまま返す |
| 未知の文字列 | 欠落・`null` | `content=null`・`length=0`・`total_length=null`・`next_offset=null`(4.4 と同じ形) |
| 未知の文字列 | 文字列でない | 形の異常: 503 `unavailable` + ERROR ログ(上と同じ) |

### 4.3 動作

- **通常**: 本文は検索インデックスの `_source.content` から読み(SAPI-K-13)、アプリ側でコードポイント単位に `[offset, offset + max_length)` を切り出す(SAPI-P-40)。Indexer に取得用の API は足さない。
- **`offset` が `total_length` 以上**(本文が空の文書を含む): 200・`content=""`・`length=0`・`total_length` は索引に保存された本文の長さ・`next_offset=null`(確定(ゲート3。0018 SG3-24)。SAPI-P-17)。**`truncated` は索引の値のまま**(SAPI-P-25)。切り詰められていない文書では `false`(0005 D11 の `truncated=false` はこの例)、切り詰められた文書では `true`(4.6 の例 3 の文書が範囲外の `offset` で呼ばれても `true`)。
- **`extract_failed`**: 200・`content=null`(SAPI-K-2)。他の項目は 4.4。`offset` は本文の長さと比べない(`total_length` が `null` のため)。
- **存在しない文書・削除済み**: 404 `document_not_found`(区別しない。SAPI-P-42)。
- **分割取得中に本文が変わる場合は保証しない**(SAPI-K-4。注意書きのみ)。呼び出しごとに現在の本文を返すので、`offset` が新しい本文では意味を持たなくなりうる。`text_hash`・`expected_text_hash`・409 は設けない。クライアントは、途中で `total_length` が変わったことに気づいたら、`offset=0` から取り直す(運用上の助言。保証ではない)。indexer-architecture の C-11 は「保証しない」で閉じる(HO-78)。
- 取得のたびに文書全体(既定(5 MiB)の上限で切り詰められた文書は最大 5 MiB 級。実測で約 125〜170 ms・応答 5.25 MB)を OpenSearch から読み、範囲を切り出す。範囲の切り出しは書記素を考慮しない(結合文字の途中で切れうる。SAPI-P-29)。

### 4.4 `extract_failed` のときの応答値(確定(ゲート3。0018 SG3-24)。SAPI-P-24)

| 項目 | 値 | 理由 |
| --- | --- | --- |
| `content` | `null` | 確定(SAPI-K-2) |
| `offset` | 要求値 | 常に整数にして、クライアントの型を単純にする |
| `length` | `0` | 同上 |
| `total_length` | `null` | 本文なし(`null`)と空の本文(`0`)を区別する |
| `next_offset` | `null` | 続きがない |
| `truncated` | 索引の値(Indexer は `false` を書く) | `extract_failed` は Indexer が `truncated=false` を書く(`apps/indexer/src/loreley_indexer/documents/search_document.py:80`)ので、実際には `false`。SG2-14 のとおり索引の値をそのまま返す |
| `index_status` | `extract_failed` | |

### 4.5 入力検証の対応表とエラー

入力の規約は 2.4。**違反はすべて返し**、`errors[]` の並びは表の上から下。

| 検査(上から順) | 条件 | `field` | `reason` |
| --- | --- | --- | --- |
| `document_id`(パス) | `^[0-9a-f]{64}$` に一致しない(大文字・桁数の違い・16 進以外) | `document_id` | `format` |
| 未知のパラメータ | 定義にない名前(`sort` などの予約名を含む) | その名前 | `unknown_field` |
| `offset` の表記 | 整数でない(空文字を含む) | `offset` | `type` |
| `offset` の範囲 | 0 未満、または 9,223,372,036,854,775,807(int64 の最大値)超(本文の長さを超える値は範囲外ではなく、4.3 の空の本文) | `offset` | `range` |
| `max_length` の表記 | 整数でない | `max_length` | `type` |
| `max_length` の範囲 | 1 未満・100,000 超 | `max_length` | `range` |

| HTTP | `code` | 発生条件 |
| --- | --- | --- |
| 400 | `invalid_request` | 上の表の違反 |
| 404 | `document_not_found` | 文書がない(存在しない・削除済み)。形式が正しい `document_id` だけが対象 |
| 503 | `unavailable` | OpenSearch の読み取りの失敗(6 章) |

### 4.6 例

例の値は設計上の仮の値(0 章)。

**例 1: 続きあり**(`max_length` を小さくした例。`next_offset` を次の `offset` に使う)

`GET /api/search/v1/documents/00000000000000000000000000000000000000000000000000000000000000a1?max_length=40`

```json
{
  "document_id": "00000000000000000000000000000000000000000000000000000000000000a1",
  "source_id": "docs-share",
  "title": "経費精算の手順",
  "url": "https://wiki.example.com/pages/1001",
  "path": null,
  "index_status": "indexed",
  "content": "経費精算の手順\n\n1. 申請書を作成する。\n2. 上長の承認を得る。\n3. 経理",
  "offset": 0,
  "length": 40,
  "total_length": 1523,
  "next_offset": 40,
  "truncated": false
}
```

`content` は 40 コードポイントで、文の途中で切れうる。

**例 2: 範囲外の `offset`**(`offset` が `total_length` 以上。切り詰められていない文書)

`GET /api/search/v1/documents/00000000000000000000000000000000000000000000000000000000000000a1?offset=5000`

```json
{
  "document_id": "00000000000000000000000000000000000000000000000000000000000000a1",
  "source_id": "docs-share",
  "title": "経費精算の手順",
  "url": "https://wiki.example.com/pages/1001",
  "path": null,
  "index_status": "indexed",
  "content": "",
  "offset": 5000,
  "length": 0,
  "total_length": 1523,
  "next_offset": null,
  "truncated": false
}
```

**例 3: `truncated=true`**(索引化のサイズ上限で本文が切り詰められた文書の最後の範囲)

`GET /api/search/v1/documents/00000000000000000000000000000000000000000000000000000000000000b1?offset=1747614&max_length=100000`

```json
{
  "document_id": "00000000000000000000000000000000000000000000000000000000000000b1",
  "source_id": "docs-share",
  "title": "議事録アーカイブ(全期間)",
  "url": null,
  "path": "議事録/archive.txt",
  "index_status": "indexed",
  "content": "以上で手続きは完了です。",
  "offset": 1747614,
  "length": 12,
  "total_length": 1747626,
  "next_offset": null,
  "truncated": true
}
```

`next_offset=null` は保存済みの本文の終わり。元の文書はこれより長く、続きは取得できない。

**例 4: `extract_failed`**

`GET /api/search/v1/documents/00000000000000000000000000000000000000000000000000000000000000a3`

```json
{
  "document_id": "00000000000000000000000000000000000000000000000000000000000000a3",
  "source_id": "docs-share",
  "title": "経費精算手順(旧).pdf",
  "url": null,
  "path": "旧/経費精算手順.pdf",
  "index_status": "extract_failed",
  "content": null,
  "offset": 0,
  "length": 0,
  "total_length": null,
  "next_offset": null,
  "truncated": false
}
```

**例 5: 400**

`GET /api/search/v1/documents/ABC`(`document_id` の形式違反)

```json
{
  "error": {
    "code": "invalid_request",
    "message": "the request is invalid",
    "retryable": false,
    "details": { "errors": [ { "field": "document_id", "reason": "format" } ] }
  }
}
```

`GET /api/search/v1/documents/{document_id}?offset=-1&max_length=0`(`offset=99999999999999999999` も `offset` の `range`)の `errors[]` は `[{ "field": "offset", "reason": "range" }, { "field": "max_length", "reason": "range" }]`。

**例 6: 404**(形式は正しいが、存在しない・削除済み)

`GET /api/search/v1/documents/00000000000000000000000000000000000000000000000000000000000000c1`

```json
{
  "error": {
    "code": "document_not_found",
    "message": "the document is not found",
    "retryable": false
  }
}
```

503 は 3.7 の例 6 と同じ形。

---

## 5. SEP-03 `GET /sources`(データソース一覧)

Search View の絞り込みの選択肢と、MCP の `list_sources` に使う。

### 5.1 リクエスト

パラメータなし。未知のパラメータは 400(SAPI-P-28)。

### 5.2 応答(200)

`items[]`(`source_id` の昇順。**全件**を返し、ページングしない。B の EP-01 と同じ。SAPI-P-30)。

| 項目 | 型 | `null` | 出所・備考 |
| --- | --- | --- | --- |
| `items[].source_id` | string | — | `loreley-sources` |
| `items[].connector_type` | string | — | 同。Admin でも列挙として定義されていない文字列(2.6) |
| `items[].description` | string | 可 | 同。未設定は `null`。改行を含みうる(上限 1,000 文字) |
| `items[].status` | string | — | `active` / **`deleting`**(削除中も返す。SAPI-K-6)。未知の文字列はそのまま返す(案。2.6) |
| `items[].document_count` | integer | — | 検索インデックスの `source_id` ごとの文書数。**`index_status` を問わず全文書**を数える(`extract_failed`・要約未生成を含む。B の AAPI-P-23 と同じ定義) |
| `items[].last_crawl` | object | 可 | そのデータソースの最新の `crawl` ジョブ(`queued_at` が最新)。未実行は `null`。下の 3 項目だけ |
| `items[].last_crawl.status` | string | 可 | **保存値**(`queued`・`running`・`succeeded`・`partially_succeeded`・`failed`・`cancelled`)。Admin の `stalled`(リース切れの導出)は返さず、リース切れの実行中も `running` のまま。保存値が読めないときは `null` |
| `items[].last_crawl.started_at` | string | 可 | UTC ISO 8601 ミリ秒。実行待ちは `null` |
| `items[].last_crawl.finished_at` | string | 可 | 実行中は `null` |
| `items[].last_completed_at` | string | 可 | 最終クロール完了日時。成功・一部成功のジョブの `finished_at` の最大値(B の AAPI-P-4 と同じ)。なければ `null` |

`connector_type`・`status` が読めない(キーなし・型違い(文字列でない))行は、`items` から除外して ERROR ログを出す(`source_id`・読めなかった項目名だけ。ログの項目は設計案。2.6。確定(ゲート3。0018 SG3-3)。SAPI-P-45)。**未知の文字列は除外せずそのまま返す**(案。導出。2.3 の互換規則。`status` の列挙(`active`/`deleting`)は追加されうる。`connector_type` は列挙として定義されていない。2.6)。除外した行は応答に出ず、`total` がないのでクライアントには分からない。

**返さないもの**(安全性。SAPI-K-6): `job_id`・`failure_reason`・`stalled`・ロック・`schedule_cron`・TTL・しきい値・`min_delete_count`・`connector_config`・認証情報・`delete_job`・`updated_at`。

### 5.3 動作・エラー

- 読み取りは `loreley-sources`・`loreley-jobs`・検索インデックスの件数。**1 つでも失敗したら全体を 503 `unavailable`**(確定(ゲート3。0018 SG3-24・SG3-4)。SAPI-P-6)。読み取りに成功したうえで行の非 null の項目が読めないときは、その行だけを除外する(2.6。SAPI-P-45)。Admin のように行ごとに `null` + `unavailable` にはしない。将来、部分結果を足すことは項目の追加として互換。
- データソースが 0 件のときは 200・`items=[]`。件数が OpenSearch の取得上限(10,000 件)を超える場合は 503(想定外。B の EP-01 と同じ。導出)。
- 導出ロジック(`last_completed_at` など)を Admin と一致させる方法は、Search 内に複製し契約テストで固定する(確定(ゲート3。0018 SG3-8)。SC 8.2。SG2-7。SAPI-U-9 は解決。0004 A-4)。

| HTTP | `code` | 発生条件 |
| --- | --- | --- |
| 400 | `invalid_request` | 未知のパラメータ |
| 503 | `unavailable` | どれか 1 つの読み取りの失敗 |

### 5.4 例

例の値は設計上の仮の値(0 章)。

**例 1: 通常**(`active` で成功済み・`active` で未実行・`deleting` で最新のクロールが失敗。`source_id` の昇順)

`GET /api/search/v1/sources`

```json
{
  "items": [
    {
      "source_id": "docs-share",
      "connector_type": "file_system",
      "description": "全社共有の規程・手順書。\n毎晩更新される。",
      "status": "active",
      "document_count": 1284,
      "last_crawl": {
        "status": "succeeded",
        "started_at": "2026-11-22T18:00:01.020Z",
        "finished_at": "2026-11-22T18:10:04.500Z"
      },
      "last_completed_at": "2026-11-22T18:10:04.500Z"
    },
    {
      "source_id": "new-source",
      "connector_type": "file_system",
      "description": null,
      "status": "active",
      "document_count": 0,
      "last_crawl": null,
      "last_completed_at": null
    },
    {
      "source_id": "wiki-sample",
      "connector_type": "file_system",
      "description": null,
      "status": "deleting",
      "document_count": 3,
      "last_crawl": {
        "status": "failed",
        "started_at": "2026-11-01T18:00:01.020Z",
        "finished_at": "2026-11-01T18:03:00.000Z"
      },
      "last_completed_at": "2026-10-30T18:07:12.300Z"
    }
  ]
}
```

- `new-source` は未実行で、`last_crawl=null`・`last_completed_at=null`・`document_count=0`。
- `wiki-sample` は削除中でも返す(`status=deleting`。SAPI-K-6)。削除が終わるまで、その文書は検索結果にも出る(3.5)。
- 実行待ちの `last_crawl` は `started_at=null`、実行中は `finished_at=null`。リース切れの実行中も `status=running`(5.2)。

**例 2: 0 件**(データソースが 1 件もない)

```json
{ "items": [] }
```

**例 3: 400**(未知のパラメータ)

`GET /api/search/v1/sources?q=docs`

```json
{
  "error": {
    "code": "invalid_request",
    "message": "the request is invalid",
    "retryable": false,
    "details": { "errors": [ { "field": "q", "reason": "unknown_field" } ] }
  }
}
```

503(どれか 1 つの読み取りの失敗。部分結果は返さない)は 3.7 の例 6 と同じ形。

---

## 6. 失敗時の振る舞い

### 6.1 原則

- Search API が依存するのは **OpenSearch の読み取りだけ**(導出)。Crawler・Indexer が停止していても応答する。
- **部分結果を返さない**。応答に必要な読み取りが 1 つでも失敗したら、全体を 503 `unavailable`(`retryable=true`)にする(SAPI-P-6・P-32。確定(ゲート3。0018 SG3-4))。リクエスト全体の期限は設けない(HO-77。#72。SAPI-P-39)。

### 6.2 障害別の挙動

| 障害 | 応答 | 備考 |
| --- | --- | --- |
| OpenSearch の停止(接続拒否・名前解決失敗) | 503 `unavailable` | A 5.6 の再試行(接続エラーは 2 回)の後 |
| OpenSearch の無応答・読み取りのタイムアウト(10 秒) | 503 `unavailable` | 読み取りのタイムアウトは再試行しない(A 5.6) |
| **OpenSearch の 429**(サーキットブレーカー。大きな本文のハイライトの連続で発生。数秒で回復) | A 5.6 のとおり**サーバー側で 2 回再試行**(待ちなしの即時)し、それでも 429 なら 503 `unavailable`・`retryable=true` | 確定(ゲート3。0018 SG3-5。SAPI-P-18)。再試行が 429 を減らすかは未確認(6.4 R-4)。A 5.6 との差はなくなった(I-149。SAPI-U-1 は解決) |
| OpenSearch の 5xx | 503 `unavailable` | A 5.6 の再試行の後 |
| HTTP 200 の部分的な失敗(`_shards.failed > 0`・`timed_out=true`・形の異常) | 503 `unavailable` | 部分結果として返さない(B の AAA-P-39 と同じ方針。確定(ゲート3。0018 SG3-4)。SAPI-P-32) |
| OpenSearch が 400 を返す(`max_clause_count` 超過など。SEP-01・02・03 とも) | 503 `unavailable`(`retryable=true`) | 入力検証で防ぐ(`q` の上限・`offset + limit`)。防げなかったものは実装・スキーマの不一致などの想定外で、応答は他の読み取りの失敗と同じ 503 にして、ERROR ログ(`error_type` と操作名だけ。値は出さない)で異常を知らせる(確定(ゲート3。0018 SG3-4)。SAPI-P-32。SC 10.6)。入力起因の 400 でも `retryable=true` になる(6.4 R-7) |
| バグによる想定外の例外 | 500 `internal_error` | 外側の middleware が吸収する(A 5.5) |
| Crawler・Indexer の停止・更新中 | 影響なし | 1 文書は原子的に書かれる(Schema 2.2)。途中の状態は見えない |
| 再インデックス中(エイリアスが複数の実体を指す) | 未確認 | SAPI-U-5 |

- OpenSearch の 400 だけを 500 にする案(SEP-01・02 の検索・取得)は採らない。理由: 400 を含めすべての読み取りの失敗を 503 に統一する(SG3-4。SAPI-P-32)。

### 6.3 更新・削除との競合

検索と取得は別のリクエストで、整合は保証しない(SAPI-K-4 の一般化。導出)。検索結果にあった文書が、取得するときに削除されていれば 404 `document_not_found`。クライアントは「消えた」と扱う。元のデータソースから消えた文書は、Indexer が削除するまで検索結果に残る(Schema 2.1)。削除された後は索引から消え、検索結果にも出ず、取得は 404 になる(SAPI-P-42)。

### 6.4 リスク(ゲート2で承認した判断に伴うもの)

R-3・R-5 は、Indexer の `MAX_CONTENT_BYTES` の**既定値(5 MiB)が前提**。設定の上限は 50 MiB で、上げると所要時間・メモリ・応答サイズが比例して増える。

| ID | リスク | 区分 |
| --- | --- | --- |
| R-1 | **`digest` の長さと、切り出しの限界**: OpenSearch の断片は、区切り(空白・記号・文字種の変更)が一切ない連続(16 進・数字だけ・全角英数・カタカナ語の連続・漢字だけ・空白なしの ASCII)では本文全体になり、本文の長さに比例して上限がない(5 MiB の本文で 1 断片 1,747,626〜5,242,880 文字。OpenSearch の設定では抑えられない。SAPI-F-5)。API が 1 断片を 300 コードポイントに切る(SAPI-P-3)ので、**`limit=100`・3 断片の `digest` は、日本語中心(1 文字 3 バイト)の見積りで約 270 KB、4 バイト文字では約 360 KB**(導出。`digest` だけの値で、JSON のエスケープでさらに増えうる)。**残る限界**: (1) OpenSearch のハイライトの処理と、OpenSearch → api の転送量は減らない(5 MiB の漢字 20 件・`limit=20` で OpenSearch 側 約 13 秒・約 100 MiB。所要時間の大半はハイライト。R-3・R-4。SAPI-F-5)。`limit=100` の全件が 5 MiB 級の区切りのない本文なら、api は約 500 MiB 級の JSON を一時的に持ちうる(20 件で約 100 MiB からの外挿・未測定。負荷の扱いは GitHub Issue #98)。減るのは api → クライアントの応答と api の JSON 化の負荷。(2) 断片の中の 2 つ目以降の当たりは、切り出した範囲の外になりうる(SAPI-U-15)。(3) 当たりがタイトル・要約だけの文書の `digest` は本文の先頭で、当たり箇所を示さない(SAPI-U-17) | 実装で確認した事実(断片長・転送量。SAPI-F-5)+ 導出(`digest` の大きさの見積り)+ 推測(`limit=100` の外挿) |
| R-2 | **`summary` の長さ**: 要約の出力長に上限がなく(Indexer の入力側の上限 30,000 文字のみ。出力側は未確認)、全文を返すため応答サイズに影響する(HO-80。SAPI-U-7)。`digest` の最大長(SAPI-P-3)は `summary` に適用しない(全文を返す。SAPI-K-9) | 未確認 |
| R-3 | **`limit=100` の所要時間**: 全ヒットが既定(5 MiB)の上限いっぱいの本文という最悪ケースでは、ハイライトに外挿で約 12〜19 秒(ASCII)かかり、10 秒のタイムアウトで 503 になりうる(1 回の読み取りは、接続エラー・429・5xx の再試行(2 回)を含めて最大約 30 秒。SC 10.4。実測: 20 件で約 3.7 秒。1 件あたり日本語約 65 ms・ASCII 約 125〜185 ms)。実運用でその確率は低い(0004 B-4。SAPI-U-11) | 推測(外挿) |
| R-4 | **429**: 大きな本文のハイライトを連続して送ると、OpenSearch のメモリ保護(429)が出る。Search も A 5.6 のとおり 2 回再試行する(確定(ゲート3。0018 SG3-5))が、**再試行が 429 を減らすかは未確認**(推測では効きにくい: opensearch-py の再試行は待ちなしの即時で、429 は回復に数秒かかる)。再試行しても直らなければ 503 `unavailable`・`retryable=true` になる。**実測(事実)**: 待ちなしの連続ループで多発し、1 秒に 2 リクエストの間隔なら 0 件(512m・1g とも)。同時 4・8 の試行は 429 の増減に決定的な傾向がなかった(0004 B-4)。**未確認(推測)**: 同時実行の抑制・再試行が 429 を減らすか。試した中で有効だったのは連続送信の間隔だけ。対策は SC(HO-83・HO-88) | 実装で確認した事実(連続送信の間隔の効果)+ 未確認(同時実行の抑制・再試行の効果) |
| R-5 | **SEP-02 の取得コスト**: 既定(5 MiB)の上限いっぱいの文書は全体を読む(約 5.25 MB)。大きな応答の連続の直後に 429 になった例がある(0004 B-4) | 実装で確認した事実 |
| R-6 | **URL 長**: `source_ids` が長いと Nginx が 414 を返す(3.1) | 確定(ゲート3。0018 SG3-24) |
| R-7 | **`max_clause_count`**: フィールドの追加・アナライザの変更で `q` の最大長の余裕が縮む(3.1)。**既知の残リスク(未確認。SAPI-U-4)**: 全角・結合文字・絵文字で 1 コードポイントが複数トークンになる場合、`max_clause_count` 超過の OpenSearch 400 が利用者の入力起因なのに 503 `unavailable`(`retryable=true`)になり、クライアントが無駄に再試行しうる(6.2。ERROR ログで分かる) | 実装で確認した事実(余裕の縮み)+ 未確認(多トークン文字) |

---

## 7. OpenAPI(確定(ゲート3。0018 SG3-10・SG3-11)。SAPI-P-23。SC 9.4・SD' で再確認し、結論は同じ)

方針は A 5.4 に従う。

- **OpenAPI は Search API ごとに分ける**(Admin API の OpenAPI と混ぜない。A 5.4 BAPI-P-9)。
- **パス**: `/api/search/v1/openapi.json`(Admin の `/api/admin/v1/openapi.json` と同じ形。確定(ゲート3。0018 SG3-10))。
- **実行時の公開は既定で無効**(認証なしの `api` に公開範囲を広げないため。A 5.4)。対話型のドキュメント(Swagger UI・ReDoc)は常に無効。
- **有効化の変数**: Admin と共有の `LORELEY_API_OPENAPI_ENABLED`(確定(ゲート3。0018 SG3-10))。理由: A 4 の「`api` が共通で持つ設定」の表に既にあり、変数が増えず、compose・README の更新が要らない。公開の判断は「認証なしの `api` に OpenAPI を出すか」の 1 つで、どちらも同じ公開範囲(BAPI-K-4)。欠点は、Admin だけ・Search だけを公開できないこと(実害は小さい。導出)。採らなかった案は Search 専用の別変数(例 `LORELEY_API_SEARCH_OPENAPI_ENABLED`)で、独立して公開できるが、変数が 2 つになり、既存の `OPENAPI_ENABLED` が実際は Admin だけを指す名前になって紛らわしく、compose・README の更新が要る。0007 の指示で SC 9.4・SD' で再確認し、結論は共有のまま(ゲート3で確定。SG3-10。設定の置き場は `ApiConfig` に `openapi_enabled` を 1 つ足す形(SG3-11))。
- 型生成は実行時の公開に依存しない(`app.openapi()` で書き出す。A 5.4)。**Search 用の書き出しと生成物のコミットの要否**は SD'(SG2-9。SAPI-U-10 は解決。確定(ゲート3。0018 SG3-16): 書き出しの口だけ作り、生成物はコミットしない。SD' 8 章)。
- タグは `documents`・`sources`(案。ゲート3で個別には問うていない)。`operationId` は安定した関数名にする(A 5.4)。名前は SD'。
- エラー応答の共通スキーマ(A 5.2)を各操作に宣言し、検証エラーは 400(422 は宣言しない。A 5.4)。
- **`digest` の 1 断片の最大長は、OpenAPI のスキーマに `maxLength: 300` として出さない**(確定(SG3-34。2026-12-07)。この項目はゲート3の SG3-10・SG3-11 の対象ではない)。上限は 2.7 と、応答項目の説明文(`description`)で伝える。理由: 応答モデルに長さの制約を付けると、切り出しの不具合が応答の検証エラー(500)になる(SD' 4.4。SAM-P-19)。

---

## 8. 確認状況

### 8.1 確認した事実(2026-12-06)

- **本書の作成時に読んだ文書**(読み取りのみ。既存の設計・実装の確認の全体は 0004 A): PD v0.21(§4.4〜§4.6)、SD v0.10(§5)、A v0.8(§2・§4・§5・§9)、B v0.6(§0〜§2・§3.1・§11)、Schema v0.10(§1〜§5)。
- **確認した実装**: `infra/opensearch/schema/search-index.json` のマッピングは Schema v0.10 §4.1 と同じ(0002 2.2)。`apps/api/src/loreley_api/admin/base/codes.py` の `JobStatus`・`SourceStatus` は 5.2 の値。本文は `.../extraction/normalization.py:22` が NFC に正規化する(`q` も NFC にする。SAPI-P-34)。`title` が NFC で書かれるかは未確認(Indexer は `document.title` をそのまま書く。SAPI-U-13)。Indexer の書き込みの事実は下の SAPI-F。
- **技術検証**(0004 B。使い捨ての OpenSearch 3.9.0・Lucene 10.5.1。`search-index.json` のマッピング・エイリアス `loreley-documents`): 本書が使った結果は、(1) `mget` がエイリアス経由で動く(`get` は不要)、(2) `pre_tags`・`post_tags` を空にするとプレーンな断片になる(`encoder: html` は二重エンコードになるので使わない)、(3) 断片長は `fragment_size`・`no_match_size` で抑えられない(この時点の実測は約 1,500 文字。区切りのない連続で本文全体まで伸びることは、実装タスクの実測で分かった。SAPI-F-5)、(4) 429(連続ループで再現)、(5) `q` は約 340 字で `max_clause_count` に当たる、(6) `from + size > 10,000` は 400、(7) キーワードなしの並びと日付欠落、(8) AND + フレーズ加点 + `cross_fields` の当たり方、(9) 5 MiB 級のハイライトの所要時間、(10) Nginx は約 8 KiB で 414。
- **整数の表記の確認**(2.4): `apps/api` の環境(FastAPI 0.165.0・pydantic 2.14.4)で、**pydantic の `int` 検証(lax)**に `+1`・` 1`・`1_0`・`1.0`・`010` を渡すと整数になり、`１`(全角)・`1e3`・空文字は拒否された(実測)。FastAPI のクエリでの挙動そのものは確かめていない(推測: 同じ検証を使う)。
- **V-8**(0007・0008。使い捨ての OpenSearch 3.9.0。読み取り専用): (a) キーワードなし + ハイライトは本文の先頭が返り、`extract_failed` はハイライトが欠落する。(b) 記号のみ等の `q` は 200・0 件(全件になる指定は使わない。SC)。(c) `dynamic: strict` でも既知フィールドへの `null` は書け、`_source` は書いたとおり(`null` は `null`、省略はキー欠落)。`null` の `source_updated_at` は降順で末尾。(d) 標準アナライザは Unicode 正規化をせず、NFC の索引に NFD の `q` は当たらない(NFC にすると当たる)。本文・`external_id` は NFC。
- **実装タスクでの実測**(2026-12-07。`20261207_implement_search_api` の作業記録 0015・0021、`docs/v0.x/test-results/search-api-integration.md` の 5・6 章。compose の実スタック・OpenSearch 3.9.0・ヒープ 512m): `digest` の断片長(SAPI-F-5)、5 MiB 級の検索・キーワードなしのハイライト・429 の所要時間(SAPI-U-11・U-14)。0021 の目印方式の実験は使い捨てのスクリプトで、スクリプトと生データは保存していない。
- **確認していないこと**: SAPI-U に列挙(8.4)。

**実装で確認した事実(SAPI-F)**

| ID | 内容 | 根拠 |
| --- | --- | --- |
| SAPI-F-1 | `index_status` は `indexed`・`extract_failed` の 2 値で、途中の状態はない。1 文書は 1 回の全文書き込みで原子的に書かれる | `apps/indexer/src/loreley_indexer/documents/search_document.py:33-35`(`IndexStatus`)・`build_source`(全項目を 1 つの dict にする)。Schema 2.2・2.3 |
| SAPI-F-2 | `extract_failed` は `truncated=false` を書き(80 行)、`content`・`text_hash`・`summary` を書かない(78〜80・141〜142 行)。`indexed` の `truncated` は抽出の結果(76 行)で、本文が Indexer の `max_content_bytes`(既定 5 MiB。設定できる範囲は 1 バイト〜50 MiB)を超えて切り詰められたときに `true`。`_source.content` は切り詰め後のテキスト | `search_document.py`、`apps/indexer/src/loreley_indexer/config.py:79`。Schema 5.2 は本文サイズの上限を未決としているが、実装には既定値がある |
| SAPI-F-3 | マッピングは `title`・`summary`・`content` に `index_options: offsets`。unified ハイライタはオフセットがあれば本文を再解析せず、解析上限が適用されない。plain は大きな本文で 400。`ReadOnlyOpenSearch` が許可するのは `search`・`msearch`・`mget`・`cluster_health`・`cat_*` | `infra/opensearch/schema/search-index.json`、`apps/api/src/loreley_api/infrastructure/opensearch/readonly_client.py:36-80`(`ReadOnlyOpenSearch`)、0004 B-4(実測)、0002 2.2 |
| SAPI-F-4 | Indexer は `title`・`source_updated_at` を常に書く(入力の必須項目)。`title` は空文字がありうる。`url`・`path`・`summary` は値があるときだけ書き、空白のみの要約は書かない。`null` は書かない | `search_document.py:59,62,67-70,140-148`、`api/schemas.py:155,159`、`documents/summarization/processor.py:114-116` |
| SAPI-F-5 | **ハイライトの断片長**: unified ハイライタの断片は、開始から `fragment_size` 以降で最初の境界(句読点・空白・改行・文字種の変更)まで伸び、境界がなければ本文の終わりまで伸びる。区切りのない連続(漢字だけ・ひらがなだけ・カタカナだけ・空白なし ASCII)では、本文 1k〜5 MiB の全サイズ・全当たり位置で断片が本文全体(5 MiB で 1,747,626〜5,242,880 文字)。それ以外の最大は、通常の日本語 157・英単語 164・base64・CSV・minified JSON・URL の羅列・ログ 275 文字(U+3095・U+3096 を含むひらがなは最大 454)。`fragment_size`・`number_of_fragments`・`order`・`boundary_scanner`・`max_analyzer_offset`・`index.highlight.max_analyzed_offset` では抑えられない(`type: fvh` + `term_vector` は抑えられるが、マッピング変更・全件再索引・索引サイズ約 1.85 倍が要り、文の途中で切れる。`type: plain` + `max_analyzer_offset` も抑えられるが、当たりが上限より後ろだと当たり位置を保てず、1,000,000 文字超で 400 になる)。**目印方式**: `pre_tags`・`post_tags` を要求ごとの乱数つきの目印にすると、198 行(漢字・ASCII の 100k〜5 MiB × 当たり位置)で目印の位置が当たりの語と全件一致し、目印を除くと空タグのときの断片と全件同じ。通常の日本語 2,397 断片は目印を除くと空タグのときと全件一致し、300 で切れるものは 0 件。固定の 1 文字の目印は、本文に同じ文字があると最初の目印がずれる(12 ケース中 4)。5 MiB の漢字 20 件・`limit=20` で OpenSearch 側 約 13 秒・約 100 MiB(切り出してもこの量は変わらない)。3 ヒットの 5 MiB 本文で api → クライアントの応答は約 15.7 MB で、使い捨ての実装で切り出すと 1〜3 KB、総処理時間は 124 → 64 ms | 実装タスクの作業記録 0015・0021、`docs/v0.x/test-results/search-api-integration.md` 6 章 |

### 8.2 確定(SAPI-K)

確定(K)にしたのは、凡例の (i)〜(iv) だけ(0000 の事項、0001 のユーザー回答、0007 の確定(SAPI-K-20〜23)、承認済みの既存設計の確定事項の引用)。**ゲート3の回答(0018)で確定した事項は (v) で、ID の接頭辞を変えず、8.3(SAPI-P)・8.4(SAPI-U)の区分欄に「確定(ゲート3。0018 SG3-n)」と書いた**(`-K-` への付け替えをしない理由は凡例のとおり)。既存設計(Schema・SD)で案・方針・推測・未決とされているものは、確定にせず SAPI-F(実装で確認した事実)または SAPI-P(案)に置いた。

| ID | 内容 | 出典 |
| --- | --- | --- |
| SAPI-K-1 | URL は `/api/search/v1`、メソッドはすべて GET。`GET /documents`(検索)・`GET /documents/{document_id}`(取得)・`GET /sources`(データソース一覧) | 0001 Q2 |
| SAPI-K-2 | `extract_failed` は検索に含め、`index_status` で区別する。取得は 200 + `content=null`。`document_count` は全状態を数える(Admin と同定義) | 0001 Q3 |
| SAPI-K-3 | ページングは `limit` + `offset`。`offset + limit` に仕様上の上限を設ける(値は SAPI-K-21) | 0001 Q4 |
| SAPI-K-4 | 分割取得中の本文の変更は保証しない(注意書きのみ)。`text_hash`・`expected_text_hash`・409 は設けない | 0001 Q5 |
| SAPI-K-5 | `q` の未指定・空は、絞り込みだけの一覧を返す(エラーにしない)。`source_ids` も未指定なら全文書 | 0001 Q6 |
| SAPI-K-6 | SEP-03 は項目を絞り、`deleting` も返す。返す: `source_id`・`connector_type`・`description`(未設定は `null`)・`document_count`・`last_crawl`(`status`・`started_at`・`finished_at` のみ)・`last_completed_at`・`status`。返さない: `job_id`・`failure_reason`・cron・TTL・`connector_config`・認証情報 | 0001 Q7 |
| SAPI-K-7 | 並び順: キーワードありは `score` の降順、なしは `source_updated_at` の降順。同点は `document_id`。`sort` パラメータは設けない | 0001 Q8 |
| SAPI-K-8 | `digest` は本文(`content`)のハイライト断片から作る。当たりがなければ本文の先頭、本文もなければ空配列(`no_match_size`) | 0001 Q-A |
| SAPI-K-9 | 検索結果の各項目: `document_id`・`source_id`・`title`・`digest`・`summary`(なければ `null`)・`url`・`path`・`index_status`・`source_updated_at`・`score`(キーワードなしは `null`)。応答全体: `total`・`limit`・`offset`。`mime_type`・`truncated`・`indexed_at` は将来拡張。必須項目は `title`・`digest`・`summary` 全文 | 0001 Q-B・追加方針 3 |
| SAPI-K-10 | 絞り込みは `source_ids` のみ(複数は OR)。`mime_types`・`updated_after`・`updated_before` は将来拡張 | 0001 追加方針 2 |
| SAPI-K-11 | OpenSearch へのクエリは Python のコード上で dict として組み立てる(サーバー側)。任意の DSL を受け付けない | 0001 追加方針 1 |
| SAPI-K-12 | Search API はアナライザ非依存。対象フィールドと重みは差し替え可能にする。アナライザの選定・n-gram・独自イメージ・再インデックスは別タスク | 0001 Q1 |
| SAPI-K-13 | 本文の正本は検索インデックスの `_source.content`。`loreley-texts`・`pending_index`・突合ジョブ・`summary_embedding` を引き継がない | 0000「制約・前提条件」(本文の正本は `_source.content`。`loreley-texts` を参照・復活させない。旧仕様を引き継がない)、PD §9.1。`pending_index` 等の列挙は 0001 の既存設計の整理と Schema U-2 による(0000 が定めているのは、`loreley-texts` を参照・復活させないことと、旧仕様をそのまま引き継がないことまで) |
| SAPI-K-14 | 文書 ID を指定して、検索インデックスから本文と必要なメタデータを取得する。長い文書は分割して取得できる | 0000「具体的にやること」2(ドキュメント取得)、0001 Q5(分割取得の整合性)。パラメータ名(`offset`・`max_length`)は SD §5.3 による |
| SAPI-K-15 | OpenSearch へのアクセスは読み取り専用とし、検索インデックスはエイリアス経由で参照する | 0000「具体的にやること」3 |
| SAPI-K-17 | 認証なし・信頼環境の前提を引き継ぐ | 0000「具体的にやること」3(セキュリティ上の境界)、A の BAPI-K-4(確定。PD §6.1) |
| SAPI-K-20 | 検索語の解釈: 構文なしのプレーンテキスト。全語必須(AND)+ 語順一致(フレーズ)に加点。`multi_match` は `cross_fields`(`title`・`summary`・`content`)。標準アナライザのときの解釈で、アナライザを変える別タスクで見直す | 0007 SG2-13(旧 SAPI-P-4。ゲート1 の G1-3 で承認 → ゲート2 で確定。**確認したのは検索語の解釈だけ**)。V-6 の実測(0004 B-6)で裏付け。重みの値は仮値のまま(SAPI-P-5) |
| SAPI-K-21 | `offset + limit` ≤ 10,000(超過は 400。OpenSearch に送る前に検査) | 0007 SG2-16(旧 SAPI-P-12) |
| SAPI-K-22 | `q` ≤ 256 コードポイント(前後の空白を除いた後)。フィールドの追加・アナライザの変更のときは再検証が要る | 0007 SG2-16(旧 SAPI-P-13) |
| SAPI-K-23 | `max_length` の既定 10,000・上限 100,000(コードポイント) | 0007 SG2-16(旧 SAPI-P-16) |

SAPI-K-16・K-18・K-19 は欠番(ID は再利用しない)。K-16(`index_status` の状態・削除された文書の 404)は SAPI-F-1・SAPI-P-42 へ、K-18(`truncated`)は SAPI-F-2 へ、K-19(`digest` の形)は SAPI-P-2 に戻した(その後ゲート3で確定。SG3-1)。K-14・K-15 の詳細は SAPI-P-40・P-41 へ移した。

### 8.3 案・承認済みの案(SAPI-P)

| ID | 内容 | 区分 | 章 |
| --- | --- | --- | --- |
| SAPI-P-1 | 共通規約は A に従う(エラー形式・`snake_case`・`null` を省略しない・UTC ISO 8601 ミリ秒・未知のパラメータは 400・アクセスログにクエリ・本文を出さない・`LORELEY_API_` の設定・OpenSearch のタイムアウト・再試行・OpenAPI は機能ごとに分離)。サブアプリとしてマウントする | 確定(ゲート3。0018 SG3-24)。**サブアプリのマウントは、Search についてユーザーが個別に承認したものではなく、A の BAPI-P-9(Admin の承認済みの設計)からの導出で、ゲート3(SG3-24)で確認して確定した**。共通規約に従うことと OpenAPI を機能ごとに分けることは 0001 の「既存設計で確定済みの事項(再質問しない)」 | 2 |
| SAPI-P-2 | `digest` はプレーンな文字列の配列(`string[]`)。強調の印を付けず、HTML ではなくテキスト。強調が必要になれば項目を足す(互換) | 確定(ゲート3。0018 SG3-1) | 2.2 |
| SAPI-P-3 | `digest` の 1 断片の最大長を API 側で設ける。(a) 1 断片の最大長は 300 コードポイント。OpenSearch の断片がこれより長ければ、API が**最初の当たりを中心に** 300 コードポイントを切り出す(当たり位置を保つ。当たりの位置は、要求ごとの乱数つきの目印をハイライトの印にして取り、目印は応答から除く。SC 5.2・5.4)。目印を含まない断片(キーワードなし、当たりがタイトル・要約だけの文書)は先頭から 300 コードポイント。仮値 150・3・150 は維持。(b) 断片の件数は切らない。(c) 切り出した断片に省略記号などの印を付けない(断片は、通常は本文の連続した部分文字列のまま。目印が本文と衝突した場合を除く。SC 5.2)。切り出したことを示す項目も応答に足さない。(c') 最大長は `summary` に適用しない(全文を返す。SAPI-K-9)。断片の中の 2 つ目以降の当たりを切り出す範囲に入れる工夫はしない。(d) 最大長は契約の上限として扱い(クライアントが依存できる)、下げるのは互換・上げるのは互換でない(`v2`。2.3・2.7)。(e) OpenAPI のスキーマには `maxLength` を出さず、上限は 2.7 と項目の説明文で伝える(7 章。SD' の SAM-P-19) | (a) 確定(SG3-29・SG3-30。2026-12-07)。窓の取り方の細部(端での寄せ方・当たりが長いとき・書記素を考慮しないこと)と目印の形・作り方は SC 5.2・5.4 の案(SAA-P-34・P-35)。(b) 確定(ゲート3。0018 SG3-24。件数・仮値は今回の判断で変わらない)。(c) 確定(SG3-33。2026-12-07)。(c') 案(ユーザーの回答にない細部)。(d) 確定(SG3-32。2026-12-07)。(e) 確定(SG3-34。2026-12-07) | 2.2・2.3・2.7・6.4・7 |
| SAPI-P-5 | 重み(title / summary / content = 3 / 2 / 1)はコードの定数表。本書は値を決めない(SC) | 確定(ゲート3。0018 SG3-24) | 2.7 |
| SAPI-P-6 | SEP-03 は、1 つでも読み取りに失敗したら全体を 503 `unavailable`(将来、部分結果を足せる)。SEP-01・02 も部分結果を返さない | 確定(ゲート3。0018 SG3-24・SG3-4)。SEP-01・02 への適用(部分結果を返さない)もゲート3で確定。対象は OpenSearch の**読み取りの失敗**で、読めた行の非 null の項目が読めないときは行を除外する(SAPI-P-45。SG3-3) | 5.3・6.1 |
| SAPI-P-7 | 存在しない `source_ids` は 400 にせず、200・0 件 | 確定(ゲート3。0018 SG3-24) | 3.1 |
| SAPI-P-8 | 削除中のデータソースの文書も、削除が終わるまで検索に含める | 確定(ゲート3。0018 SG3-24) | 3.2 |
| SAPI-P-9 | SEP-02 の応答項目は 0001 の案(`document_id`・`title`・`source_id`・`url`・`path`・`content`・`offset`・`length`・`total_length`・`next_offset`・`truncated`・`index_status`) | 確定(ゲート3。0018 SG3-24)。12 項目の過不足の確認を含む。0001 は「過不足は設計レビューで確認」としており、ゲート2(0007)に 12 項目への個別の回答・変更の指示はない(SG2-14 は `truncated`・`total_length` の意味だけ回答)。過不足は設計レビューで確かめる | 4.2 |
| SAPI-P-10 | Origin 検査・CORS は入れない(Admin API と同じ受け入れ済みのリスク)。MCP の Origin 検証は MCP の設計 | 確定(ゲート3。0018 SG3-24) | 1.3 |
| SAPI-P-11 | `limit` の既定 10、上限 100 | 確定(ゲート3。0018 SG3-24) | 2.7・3.1 |
| SAPI-P-14 | `source_ids` は最大 50 件。URL 長による Nginx の 414 は許容し、注意書きを書く | 確定(ゲート3。0018 SG3-24) | 3.1 |
| SAPI-P-15 | `source_ids` の各要素は `^[A-Za-z0-9][A-Za-z0-9._-]{0,255}$` を検査し、不正は 400 `invalid_request`。形式が正しく存在しない ID は 200・0 件 | 確定(ゲート3。0018 SG3-24) | 3.1 |
| SAPI-P-17 | SEP-02 で `offset` が本文の全長以上: 200・`content=""`・`length=0`・`total_length` は現在の全長・`next_offset=null` | 確定(ゲート3。0018 SG3-24)。`truncated` は索引の値(SAPI-P-25。0005 D11 の `truncated=false` は切り詰められていない文書の例) | 4.3 |
| SAPI-P-18 | OpenSearch の 429 は、A 5.6 のとおりサーバー側で 2 回再試行する(待ちなしの即時。Admin と共有の読み取りクライアントの既存の設定)。再試行しても 429 なら 503 `unavailable`(`retryable=true`)で返す | 確定(ゲート3。0018 SG3-5)。再試行が 429 を減らすかは未確認(6.4 R-4)。SAPI-U-1 は解決 | 6.2 |
| SAPI-P-19 | 拡張性の表現: 互換の規則・クライアントは未知の応答項目を無視・予約名 `mime_types`・`updated_after`・`updated_before`・`sort` は未知のパラメータとして 400・差し込み位置は SC | 確定(ゲート3。0018 SG3-24) | 2.3 |
| SAPI-P-20 | `document_id`(64 桁の小文字 16 進)の形式違反は 400 `invalid_request`(`field=document_id`・`reason=format`)。存在しない ID(形式は正しい)は 404 `document_not_found` | 確定(ゲート3。0018 SG3-24) | 2.4・4.1 |
| SAPI-P-21 | Search 固有のエラー code は `document_not_found`(404)だけ。他は共通 code | 確定(ゲート3。0018 SG3-24) | 2.5 |
| SAPI-P-22 | `source_ids` は繰り返しで渡す(`source_ids=a&source_ids=b`) | 確定(ゲート3。0018 SG3-24) | 2.4 |
| SAPI-P-23 | OpenAPI のパスは `/api/search/v1/openapi.json`。有効化は Admin と共有の `LORELEY_API_OPENAPI_ENABLED` | 確定(ゲート3。0018 SG3-10)。SC 9.4・SD' で再確認し、結論は共有のまま(C-5・N-1) | 7 |
| SAPI-P-24 | `extract_failed` の SEP-02 の値: `content=null`・`offset`=要求値・`length=0`・`total_length=null`・`next_offset=null`・`truncated`=索引の値(Indexer は `false` を書く)。SEP-01 は `digest=[]`・`summary=null` | 確定(ゲート3。0018 SG3-24) | 3.5・4.4 |
| SAPI-P-25 | SEP-02 の `truncated` は索引の値をそのまま返す(範囲外の `offset` でも変えない)。`total_length` は索引に保存された本文の長さ(元の文書の長さではない) | 確定(ゲート3。0018 SG3-24)。SD §5.4 の引用を含む。0005 D11 の `truncated=false` は「切り詰められていない文書の例」と読む | 4.2 |
| SAPI-P-26 | `q` が空白のみ(全角空白を含む)はキーワードなしとして扱う。`limit`・`max_length` は 1 以上(0・負数は 400 `range`)、`offset` は 0 以上、非整数・空文字は 400 `type`、int64 超は `range` | 確定(ゲート3。0018 SG3-24) | 2.4・3.1・4.1 |
| SAPI-P-27 | `total` は正確な件数(上限で切らない。取得方法は SC)。`offset` が `total` 以上は 200・`items=[]` | 確定(ゲート3。0018 SG3-23) | 2.2・3.5 |
| SAPI-P-28 | 入力の規約: 未知のパラメータは 400・重複は最後の値・本文は無視・検証の順序・`reason` の使用範囲・違反はすべて返す | 確定(ゲート3。0018 SG3-23)。根拠: A・B の準用 | 2.4 |
| SAPI-P-29 | SEP-02 の範囲の切り出しは書記素を考慮しない(結合文字・絵文字の列の途中で切れうる) | 確定(ゲート3。0018 SG3-23) | 4.3 |
| SAPI-P-30 | SEP-03 は `items` だけを返す(`source_id` の昇順・全件・ページングなし)。`last_crawl.status` は保存値 | 確定(ゲート3。0018 SG3-23)。根拠: B の EP-01 に倣う | 5.2 |
| SAPI-P-31 | `score` は OpenSearch の `_score` をそのまま返す浮動小数点数。同じ検索の中での相対値 | 確定(ゲート3。0018 SG3-23) | 2.2 |
| SAPI-P-32 | 失敗時: OpenSearch の読み取りの失敗は、HTTP 200 の部分的な失敗・形の異常・400(`max_clause_count` 超過など)を含め、すべて 503 `unavailable`(`retryable=true`)。400 は ERROR ログ(`error_type` と操作名だけ)で異常を知らせる。バグによる想定外の例外だけが 500 `internal_error` | 確定(ゲート3。0018 SG3-4。400 だけを 500 にする案は採らない)。B の AAA-P-39 に倣う。SC 10.6 が具体化 | 6.2 |
| SAPI-P-33 | 入力検証の細目: 整数の表記は `^-?[0-9]+$`(それ以外は `type`)。`errors[]` の並び(パス → `unknown_field` → パラメータの定義順 → `offset + limit`)。`source_ids` の `field` は要素が `source_ids[i]`(`i` は 0 始まり)・件数超過が `source_ids`。`source_ids` の要素数は重複を除かずに数える。正規表現(`source_ids` の各要素・`document_id`・整数の表記)は全体一致(`fullmatch` 相当。末尾の改行も不一致)。`offset + limit` の検査は `offset`・`limit` がともに有効なときだけ(`field=offset`・`reason=range`) | 確定(ゲート3。0018 SG3-23) | 2.4・3.6・4.5 |
| SAPI-P-34 | `q` は API 側で NFC に正規化してから検索・ハイライトする。NFKC は使わない(本文の索引が NFC のみのため)。`source_ids` には適用しない | 確定(ゲート3。0018 SG3-24)。V-8d の実測で裏付け | 2.4・3.1 |
| SAPI-P-35 | 解析後に 0 語になる `q`(記号のみ等)は、OpenSearch の結果(200・0 件)をそのまま返す。API 側で語数を判定せず、全件扱いにしない | 確定(ゲート3。0018 SG3-24)。V-8b の実測で裏付け | 3.5 |
| SAPI-P-36 | `q` の処理の順: 前後の空白の除去 → NFC → 空ならキーワードなし → 長さ(256 コードポイント)の判定。判定は、OpenSearch に送る文字列(NFC 後)に対して行う | 確定(ゲート3。0018 SG3-6)。根拠: SAPI-P-26・P-34 の組み合わせ | 2.4・3.1・3.6 |
| SAPI-P-37 | `_source` の欠落と `null` は同じ「なし」として扱い、応答では `url`・`path`・`summary`・`source_updated_at` を `null`、`title` を `""` に揃える。`source_updated_at` は契約上 `null` 可(後から `null` を許すと互換が壊れるため) | 確定(ゲート3。0018 SG3-2)。対象は `null` 可の項目と `title`(`url`・`path`・`summary`・`source_updated_at`・`title`)。契約で非 null の項目は SAPI-P-45。根拠: V-8c の実測と導出 | 2.6・3.4 |
| SAPI-P-38 | `search` の同時実行区分を新設し、上限 16(仮値)。Admin の `opensearch` 区分と分ける。**読み取りクライアント(接続プール 16)は Admin と共有**し、Search 専用のクライアントは作らない。詳細は SC | 確定(ゲート3。0018 SG3-9。値 16 は仮値のまま。実装時に実測(HO-83))。同時実行の抑制が 429 を減らすかは未確認(6.4 R-4) | 2.7 |
| SAPI-P-39 | Search のリクエスト全体の期限は設けない(Issue #72 で扱う。HO-77) | 確定(ゲート3。0018 SG3-20) | 2.7・6.1 |
| SAPI-P-40 | SEP-02 の範囲はアプリ側で切り出す。`offset`・`max_length`・`length`・`total_length` はコードポイント単位。Indexer に取得用の API は足さない | 確定(ゲート3。0018 SG3-21)。根拠: SD §5.4・Schema 2.2・0001 の「既存設計で確定済み」の記載。旧 SAPI-K-14 の一部 | 2.2・4.1・4.3 |
| SAPI-P-41 | OpenSearch への書き込み・スクリプト・scroll・PIT は使わない。ハイライトは unified とオフセットで、plain は使わない。本文を解析上限で切り詰めない | 確定(ゲート3。0018 SG3-21)。根拠: Schema 5.2 の記載。SAPI-F-3 が裏付け。旧 SAPI-K-15 の一部 | 1.1 |
| SAPI-P-42 | 存在しない文書と削除済みの文書は区別せず、どちらも 404 `document_not_found`。削除された文書は索引から消える | 確定(ゲート3。0018 SG3-21)。旧 SAPI-K-16 の一部。単一 code `document_not_found` は SAPI-P-21 | 2.5・4.3・6.3 |
| SAPI-P-43 | 互換性の規則の追加: 応答項目が新たに `null` を取りうる変更は互換でない(`v2`)。列挙値(`index_status`・`status`・`last_crawl.status`)の追加は互換で、クライアントは未知の値を許容する | 確定(ゲート3。0018 SG3-22) | 2.3 |
| SAPI-P-44 | `title`・`digest`・`summary`・`content`・`description` は HTML ではないプレーンテキストで、非信頼の入力として扱う(表示側でエスケープする。AI エージェントに指示として扱わせない) | 確定(ゲート3。0018 SG3-22) | 2.2 |
| SAPI-P-45 | (a) 一覧(SEP-01・SEP-03)の行のうち、契約で非 null の項目(SEP-01 の `source_id`・`index_status`、SEP-03 の `connector_type`・`status`)の**キーがない・型違い(文字列でない)行**は、その行だけを除外し、ERROR ログで異常を知らせる。SEP-01 の `total` は除外前のヒット数のままで、`items` の件数と一致しない場合がある(次のページの `offset` は応答の `offset + limit`。続きがあるのは `offset + limit < min(total, 10,000)`)。(b) 単独の取得(SEP-02)は除外する行がないので、`source_id`・`index_status`・`truncated` が読めない(キーなし・型違い)文書は形の異常として 503 `unavailable` を返し、ERROR ログで知らせる。(c) `index_status`・`status` の未知の文字列と、`connector_type` の任意の文字列は除外せずそのまま返す。(e) SEP-02 の `index_status` と `content` の組み合わせ(4.2 の表)。(d) ERROR ログの内容(`document_id`(SEP-03 は `source_id`)・`source_id`(読めたとき)・読めなかった項目名だけ。クエリ・本文・秘密情報・値を出さない)と、ログを出す層(`services`) | (a) 確定(ゲート3。0018 SG3-3)。(b) 確定(ゲート3。0018 SG3-27)。(c) 案(導出。SAPI-P-43 の互換規則・SG3-3 から。SG3-3 は「読めない行」の範囲を決めていない)。(d) 案(0018 の回答は「ERROR ログで異常を知らせる」まで。項目・層は設計案)。(e) 案(導出。SG3-27・2.3 の互換規則から) | 2.6・3.4・4.2・5.2 |

昇格により欠番(SAPI-K に移した): SAPI-P-4 → SAPI-K-20、SAPI-P-12 → SAPI-K-21、SAPI-P-13 → SAPI-K-22、SAPI-P-16 → SAPI-K-23(0007)。本文の参照は新しい ID に直してある。SAPI-K-19 は欠番(SAPI-P-2 は P のまま)。

### 8.4 未決・実装時確認(SAPI-U)

| ID | 内容 | 決める場所 |
| --- | --- | --- |
| SAPI-U-1 | (解決)OpenSearch の 429 の扱いと A 5.6 の差(I-149)。Search も A 5.6 のとおり 429 を 2 回再試行する(SAPI-P-18。確定(ゲート3。0018 SG3-5))ので、差はなく、A の改訂は要らない(HO-86 は取り下げ) | 解決済み |
| SAPI-U-2 | (解決)キーワードなしの `digest`。同じ `highlight` 設定で本文の先頭が返り、`extract_failed` は `[]`(実装で確認した事実。0008 V-8a。3.5) | 解決済み |
| SAPI-U-3 | (解決)`q` の NFC。API 側で NFC にする(SAPI-P-34。0008 V-8d)。`title` が NFC で索引されるかは SAPI-U-13 | 解決済み |
| SAPI-U-4 | (一部解決)解析後に 0 語になる `q` は 200・0 件(SAPI-P-35。0008 V-8b)。**残り**: 全角・結合文字・絵文字で 1 コードポイントが複数トークンになる場合の `max_clause_count`(0004 B-6 で未確認)。フィールド追加時の再検証(SAPI-K-22) | 実装時 |
| SAPI-U-5 | 再インデックス中(エイリアスが複数の実体を指す間)の検索・`mget` の挙動(0004 B-2 で未確認) | 実装時 |
| SAPI-U-6 | api 側(uvicorn・h11)の URL 長の上限と、超えたときの応答(h11 の `max_incomplete_event_size` は 16 KiB。0004 A-7)。Nginx の 414 が先に出る | 実装時 |
| SAPI-U-7 | `summary` の出力長の上限(Indexer の実装。HO-80)。応答サイズへの影響 | Indexer の設計 |
| SAPI-U-8 | `max_length` の既定・上限と、主要な MCP クライアントのツール出力上限の関係 | 実装時(MCP の設計) |
| SAPI-U-9 | (解決)SEP-03 の導出(`last_completed_at` など)の置き場は、Search 内に複製し契約テストで固定する(SC 8.2 の (a)。SAA-P-18。確定(ゲート3。0018 SG3-8)。SG2-7)。Admin のコードは変えない | 解決済み |
| SAPI-U-10 | (解決)Search 用の OpenAPI の書き出しと生成物のコミットの要否は、書き出しの口だけ作り、生成物はコミットしない(SD' 8 章の (1)。SAM-P-17。確定(ゲート3。0018 SG3-16)。SG2-9)。型生成・CI は Search View の設計時(HO-91) | 解決済み |
| SAPI-U-11 | (一部解決)`limit=100` の最悪ケース(全ヒットが 5 MiB 級)の所要時間。実測は 5 MiB 級 20 件まで(キーワードなし・`limit=100`・単独 p50 約 1.6 秒、8 同時で読み取りのタイムアウトの 503、16 同時で全件 503。`docs/v0.x/test-results/search-api-integration.md` 5 章)。**残り**: 全 100 件が 5 MiB 級の実測(外挿で単独約 7.9 秒)、本番想定のヒープでの再測定、実運用での発生確率(推測)。同時実行・429 の負荷は GitHub Issue #98 | 別タスク(Issue #98) |
| SAPI-U-12 | (a) 不正な UTF-8 のパーセント符号化(`q`・`source_ids`)の扱い(実装時)。(b)(解決)`_source` の `title`・`source_updated_at` の欠落・`null`: Indexer は `null` を書かず両方を常に書く(`search_document.py:59,62`)。`dynamic: strict` でも既知フィールドへの `null` は書け、`_source` は書いたとおりに見える(実測。0008 V-8c)ので、API は欠落と `null` を同じ「なし」として扱う(SAPI-P-37。確定(ゲート3。0018 SG3-2)) | 実装時 (a)、(b) は解決済み |
| SAPI-U-13 | `title` が NFC で索引されるか(Indexer は `document.title` をそのまま書き、コード上 NFC 化を確認できていない)。NFC でなければ、NFC の `q` がタイトルに当たらない場合がある | 実装時(Indexer の確認) |
| SAPI-U-14 | (解決)5 MiB 級の本文でのキーワードなし + `highlight` の所要時間と 429。実測(`docs/v0.x/test-results/search-api-integration.md` 5 章): 5 MiB × 4 件 p50 約 192 ms、× 20 件 約 1.1〜1.6 秒。背中合わせの要求・同時実行で 429・読み取りのタイムアウトによる 503 が出る(6.4 の R-3・R-4 と同種。負荷の扱いは GitHub Issue #98) | 解決済み |
| SAPI-U-15 | 断片の中の 2 つ目以降の当たりが、切り出した 300 コードポイントの外になりうること(SAPI-P-3。6.4 R-1)の利用上の影響。複数の当たりを含めるか(切り出しを最初の当たりに限らない)の要否 | Search View・MCP の設計、評価(別タスク) |
| SAPI-U-16 | 切り出した断片に省略記号などの印を付けない(SAPI-P-3 (c))ので、クライアントには断片が本文の途中から始まる・途中で終わることが分からない。MVP では印も項目も足さない(確定(SG3-33))。表示側で切れ目を示すか、切り出したことを示す項目を足すか(項目の追加は互換。2.3)は、**将来の拡張候補として残す** | 将来拡張の候補(Search View・MCP の設計で要否を見る) |
| SAPI-U-17 | 当たりがタイトル・要約だけの文書の `digest` は本文の先頭で、当たり箇所を示さない(SAPI-P-3 (a))。タイトル・要約もハイライトするかの要否 | 評価(別タスク)・Search View の設計 |
| SAPI-U-18 | 最大長 300 の見直し(Search View の一覧の表示量、MCP のツール出力の上限、長い当たりの語の前後の文脈。実装タスクの作業記録 0021 では、長い当たりの語の前後を見せたいなら 500 を候補とした)。上げるなら `v2` が要る(確定(SG3-32)。2.3・2.7) | Search View・MCP の設計、評価(別タスク) |

### 8.5 既存設計との不整合(I-n。本書の予約範囲 I-140〜149)

| ID | 内容 | 本書での扱い |
| --- | --- | --- |
| I-140 | SD §5.1・§5.3・§5.4 は本文の取得元を Store 層 `loreley-texts`・`pending_index` とする。現行は `_source.content` | SAPI-K-13。SD は改訂せず HO-73 に書く(Issue #88 と重なる) |
| I-141 | SD §5.1・§5.3、PD §4.4、0000 §2 の絞り込み(`mime_types`・`updated_after`・`updated_before`)と、0001 の `source_ids` のみとの差 | SAPI-K-10。0001 を優先。0000 は書き換えない。HO-85 |
| I-142 | SD §5.2 の `highlights`・`mime_type` と、0001 の `digest`(`mime_type` は将来拡張)との差 | SAPI-K-8・K-9 |
| I-143 | SD §5.1 のパス例と 0001 のパスの差 | SAPI-K-1 |
| I-144 | indexer-architecture の `extract_failed` の取得(E-16・E-17)・分割取得中の変更(C-11)・範囲切り出し(C-23)が Search API 側の申し送り | C-11 は「保証しない」で閉じる(SAPI-K-4。HO-78)。E-16・E-17 は SAPI-K-2。C-23 は SAPI-P-40 |
| I-145 | SD §5.4 の、確定済みの `text` がないときの `content` なしの応答は仮決定(`pending_index` 前提)。`pending_index` の廃止で前提が消えた。`total_length` の意味は SD が定めている(保存済みの長さ) | SD の仮決定(`content` なしの 200)を踏襲し、0001 Q3 で確定した(`content` は省略せず `null`。SAPI-K-2)。`pending_index` を前提にした部分は、`pending_index` の廃止で消えた。`total_length`・`truncated` は引き継ぐ(SAPI-P-25)。存在しない・削除済みは 404(SAPI-P-42) |
| I-146 | `url`・`path` は `keyword` で `index: false`(クエリの対象にできない)。`path` の検索・絞り込みは Schema U-8 で未決 | 本書は `path` を表示専用の項目として返す(絞り込みにも検索にも使わない)。U-8 は Schema の側で決める |
| I-147 | PD の「関連箇所」と `digest` の用語対応を明記しないと食い違う | 2.2。HO-79 |
| I-148 | B の `source_id` の正規表現と未知のクエリの拒否(`unknown_field`)を `source_ids` にも適用するか | 適用する(SAPI-P-15・P-28) |
| I-149 | A 5.6 は OpenSearch の 429 を再試行対象にしているが、ゲート2(0005 D3)の案では Search は 429 を再試行しないとしていた | 解消: ゲート3(SG3-5)で、Search も A 5.6 のとおり 429 を再試行する回答になり、差はない(SAPI-P-18。SAPI-U-1 は解決。HO-86 は取り下げ) |

I-150〜159 は SC(14.6)、I-160〜169 は SD'(10.8)が使う(0004 A-2。OpenAPI の有効化変数の共有は SC の I-155、OpenAPI の書き出しは SD' の SAM-P-17・N-2。I-164 は使っていない)。

### 8.6 0001・ゲート回答との対応

| 出典 | 内容 | ID | 章 |
| --- | --- | --- | --- |
| 0001 Q1 | アナライザ非依存 | SAPI-K-12 | 3.2 |
| 0001 Q2 | URL・メソッド | SAPI-K-1 | 1 |
| 0001 Q3 | `extract_failed` | SAPI-K-2 | 3.5・4.3 |
| 0001 Q4 | ページング | SAPI-K-3、K-21 | 3.1 |
| 0001 Q5 | 分割取得の整合性 | SAPI-K-4 | 4.3 |
| 0001 Q6 | 空クエリ | SAPI-K-5 | 3.1 |
| 0001 Q7 | `list_sources` の項目 | SAPI-K-6 | 5.2 |
| 0001 Q8 | 並び順(0007 でも 2 キーのまま) | SAPI-K-7 | 3.3 |
| 0001 Q-A | `digest` | SAPI-K-8 | 2.2・3.5 |
| 0001 Q-B | 検索結果の項目 | SAPI-K-9 | 3.4 |
| 0001 追加方針 1 | dict で組み立て | SAPI-K-11 | 3.2 |
| 0001 追加方針 2 | `source_ids` のみ | SAPI-K-10 | 3.1 |
| 0001 追加方針 3 | 必須項目・`digest` の用語定義 | SAPI-K-9、2.2 | 2.2 |
| 0001 追加方針 4 | 拡張性 | SAPI-P-19 | 2.3 |
| SG1-1(G1-1) | 技術検証の実施 | 実施済み(0004) | 8.1 |
| SG1-2 | `digest` の表現 | SAPI-P-2(確定(ゲート3。0018 SG3-1)) | 2.2 |
| SG1-3 | 検索語の解釈 | SAPI-K-20(0007 SG2-13 で確定) | 3.2 |
| SG1-4 | 重みの置き場所 | SAPI-P-5 | 2.7 |
| SG1-5 | SEP-03 の部分失敗 | SAPI-P-6 | 5.3 |
| SG1-6 | 0001 の前提 4 点 | SAPI-P-7〜P-10 | 3・4・1.3 |
| SG1-7 | 数値(仮値) | 2.7 の表(契約の 3 値は SAPI-K-21〜K-23 に確定) | 2.7 |
| SG1-8 | 申し送りの置き場 | 8.8 | 8.8 |
| SG1-9〜11 | 進め方・`CLAUDE.md`・ブランチ | 本書に関係しない | — |
| 0005 D1 | `limit` の上限 | SAPI-P-11 | 2.7 |
| 0005 D2 | `digest` を切らない(SG3-29 で、1 断片 300 コードポイントで切る判断に変わった) | SAPI-P-3 | 2.2・6.4 |
| 0005 D3 | 429 → 503・再試行なし | SAPI-P-18(ゲート3の SG3-5 で「A 5.6 のとおり 2 回再試行」に変更) | 6.2 |
| 0005 D5 | `source_ids` の最大数・414 | SAPI-P-14 | 3.1 |
| 0005 D10 | `source_ids` の形式 | SAPI-P-15 | 3.1 |
| 0005 D11 | 範囲外の `offset` | SAPI-P-17(`truncated` は SAPI-P-25) | 4.3 |
| 0007 SG2-12a | エラー code | SAPI-P-20・P-21 | 2.4・2.5 |
| 0007 SG2-12b | `source_ids` の渡し方 | SAPI-P-22 | 2.4・3.1 |
| 0007 SG2-12c・SG2-6 | OpenAPI のパス・有効化変数 | SAPI-P-23 | 7 |
| 0007 SG2-11 | `extract_failed` の応答値 | SAPI-P-24 | 3.5・4.4 |
| 0007 SG2-13 | 検索語の解釈(`digest` の形は確認していない) | SAPI-K-20 | 3.2 |
| 0007 SG2-14 | `truncated`・`total_length` の意味 | SAPI-P-25 | 4.2・4.3 |
| 0007 SG2-15 | 不正値 | SAPI-P-26 | 2.4・3.1・4.1 |
| 0007 SG2-16 | 契約の数値 | SAPI-K-21〜K-23 | 2.7 |
| 0007 並び順 | 2 キー(`score` → `document_id`)を維持 | SAPI-K-7 | 3.3 |
| 0008 判断点 1(SG2-17) | `q` を NFC にする | SAPI-P-34 | 2.4・3.1 |
| 0008 判断点 2(SG2-18) | 解析後 0 語の `q` は 0 件のまま | SAPI-P-35 | 3.5 |
| 0018 SG3-1〜28 | ゲート3の回答(27・28 は追加確認。28 の正本は設計タスク `20261206_create_search_api_design_doc` の作業記録 0021) | 8.7 の表のとおり(区分は 8.3・8.4) | 8.7 |
| 実装タスクの作業記録 0022 SG3-29〜31 | 実装タスクでの追加確認(`digest` を API 側で切る・最大長 300・進め方) | SAPI-P-3 (a) | 2.2・2.7・6.4・8.7 |
| 実装タスクの作業記録 0023 SG3-32〜34 | 実装タスクでの追加確認(最大長を契約の上限とする・省略記号や切り詰めの項目を足さない・OpenAPI に `maxLength` を出さない) | SAPI-P-3 (c)・(d)・(e) | 2.2・2.3・2.7・7・8.7 |

### 8.7 ゲートの確認事項(SG1・SG2・SG3)

**SG1-n**: 0002 の G1-1〜G1-11 と同じ番号。回答は 0003 に記録済み(8.6 の表)。

**SG2-n**: 0004 D 章の D1〜D13 と同じ番号。SG2-14 以降は骨子の確認事項。回答は 0005(第 1 回)と 0007(第 2 回)。SG2-17・18 は 0007 のあとのユーザー回答(2026-12-06。0008 の判断点)。**SG2-4・7・8・9 は SC・SD' で案を作り、ゲート3で回答した**(SG2-4 = SC の C-2 = SG3-15、SG2-7 = C-1 = SG3-8、SG2-8 = C-3 = SG3-9、SG2-9 = SD' の N-2 = SG3-16)。SG2-6 は SC・SD' で再確認し、ゲート3で確定した(C-5 = SG3-10。N-1 = SG3-11)。それ以外は回答済み。

| ID | 事項 | 状態 | 回答(出典) |
| --- | --- | --- | --- |
| SG2-1 | `limit` の上限 | 回答済み(0005 D1) | 100 |
| SG2-2 | `digest` の断片を切るか | 回答済み(0005 D2)。**SG3-29・30 で変更** | 1 断片を最大 300 コードポイントで切る(当たり位置を保つ。SAPI-P-3) |
| SG2-3 | 429 の扱い | 回答済み(0005 D3)。**ゲート3(SG3-5)で変更** | 503・再試行なし → ゲート3で「A 5.6 のとおり 2 回再試行。それでも 429 なら 503」 |
| SG2-4 | `mget` の `source_excludes` の追加 | 回答済み(ゲート3。0018 SG3-15。SC 3.2) | 足さず `source_includes` を列挙する(`ReadOnlyOpenSearch` は変更しない) |
| SG2-5 | `source_ids` の最大数・URL 長 | 回答済み(0005 D5) | 50 件・414 は許容 |
| SG2-6 | OpenAPI の有効化変数の共有 | 回答済み(0007。SG2-12c と同じ回答)。SC・SD' で再確認し、結論は共有のまま(SC 9.4)。ゲート3で確定(SG3-10・SG3-11) | 共有(`LORELEY_API_OPENAPI_ENABLED`。7 章) |
| SG2-7 | SEP-03 の導出の置き場 | 回答済み(ゲート3。0018 SG3-8。SC 8.2) | Search 内に複製し、契約テストで Admin と一致を固定する |
| SG2-8 | `search` の同時実行区分とプール上限 | 回答済み(ゲート3。0018 SG3-9。SC 10.1・10.2) | 区分 16(仮値)+ **Admin と共有の読み取りクライアント**(専用クライアントにしない) |
| SG2-9 | OpenAPI の書き出し・生成物 | 回答済み(ゲート3。0018 SG3-16。SD' 8 章) | 書き出しの口だけ作る(生成物はコミットせず、CI も変えない) |
| SG2-10 | `source_ids` の形式検査 | 回答済み(0005 D10) | Admin と同じ形式 |
| SG2-11 | `extract_failed` のときの値(範囲外 `offset` は 0005 D11) | 回答済み(0007) | SEP-02: `content=null`・`offset`=要求値・`length=0`・`total_length=null`・`next_offset=null`・`truncated`=索引の値。SEP-01: `digest=[]`・`summary=null`(4.4) |
| SG2-12a | Search 固有のエラー code の名前 | 回答済み(0007) | `document_not_found`(404)の 1 つだけ。他は共通 code。`document_id` の形式違反は 400 `format`。`source_not_found` は設けない(2.5) |
| SG2-12b | `source_ids` の渡し方 | 回答済み(0007) | 繰り返し指定(`?source_ids=a&source_ids=b`)。`field` の添字・件数超過の表記は案(SAPI-P-33) |
| SG2-12c | OpenAPI のパス | 回答済み(0007) | `/api/search/v1/openapi.json`(7 章) |
| SG2-13 | G1-3 の最終確認(G1-2 の `digest` の形は含まない) | 回答済み(0007。**検索語の解釈は確定**) | 構文なし・AND + フレーズ加点・`cross_fields`(`title`・`summary`・`content`)。標準アナライザのときの解釈で、アナライザ変更の別タスクで見直す(SAPI-K-20)。`digest` の形(SAPI-P-2。`string[]`)はゲート3で確定(SG3-1) |
| SG2-14 | `truncated`・`total_length` の意味 | 回答済み(0007) | `truncated` は常に索引の値(範囲外の `offset` でも変えない)。0005 D11 の `truncated=false` は切り詰められていない文書の例。`total_length` は索引に保存された本文の長さ(SAPI-P-25)。応答項目の 12 項目の過不足は、ゲート2では個別の回答なし(ゲート3の SG3-24 で確認して確定) |
| SG2-15 | `q` が空白のみ、`limit`・`offset`・`max_length` の不正値 | 回答済み(0007) | 案どおり: `q` は前後の空白(全角含む)を除き、空ならキーワードなし(256 の判定は除いた後)。`limit=0`・`max_length=0`・負数は 400 `range`、非整数・空文字は 400 `type`、int64 超は `range`(SAPI-P-26) |
| SG2-16 | 契約の数値 | 回答済み(0007。**確定**) | `offset + limit` ≤ 10,000、`q` ≤ 256 コードポイント(フィールドを増やすと再検証が必要)、`max_length` 既定 10,000・上限 100,000 コードポイント(SAPI-K-21〜K-23) |
| SG2-17 | `q` の NFC 正規化(0008 の判断点 1) | 回答済み(ユーザー回答 2026-12-06) | API 側で NFC にしてから検索・ハイライトする。NFKC は使わない(SAPI-P-34) |
| SG2-18 | 解析後に 0 語になる `q`(0008 の判断点 2) | 回答済み(ユーザー回答 2026-12-06) | OpenSearch の結果(200・0 件)をそのまま返す(SAPI-P-35) |

**0007 の指示(並び順)**: キーワードありは `score` の降順 → `document_id` の昇順の 2 キー(0001 Q8)。`source_updated_at` を間に入れる変更は、SC で必要性が出たときにユーザーに確認する(3.3)。

**SG3(ゲート3)の回答(0018)**: ゲート3(2026-12-06)で 26 問に回答し、追加確認 2 問(SG3-27・SG3-28。2026-12-07)に回答した(計 28 問)。実装タスク(`20261207_implement_search_api`)で追加確認 6 問(SG3-29〜34。2026-12-07)に回答した。**回答の正本は作業記録 0018(SG3-28 は設計タスクの 0021。SG3-29〜31 は実装タスクの作業記録 0022、SG3-32〜34 は実装タスクの作業記録 0023)**で、ユーザーが選んだ選択肢だけが承認(確定)。区分は「確定(ゲート3。0018 SG3-n)」で、ID の接頭辞は変えない。SC 14.7 の旧仮番号 `C-n`・SD' 10.4 の旧仮番号 `N-n` との対応も示す。

| SG3 | 論点(旧仮番号) | 回答 | 推奨との関係 | 区分と反映先 |
| --- | --- | --- | --- | --- |
| 1 | `digest` の形(SAPI-P-2) | プレーンな `string[]` | 推奨どおり | 確定。SAPI-P-2 |
| 2 | `source_updated_at` の欠落・`null`(SAPI-P-37) | `null` を許す | 推奨どおり | 確定。SAPI-P-37 |
| 3 | 非 null の項目が読めないとき(C-9) | **その行だけ除外し、ERROR ログで知らせる** | **推奨(全体 503)と違う** | 確定。SAPI-P-45(新設)・2.2・2.6・3.4・4.2・5.2・5.3。SC 7.1・8.5(SAA-P-17・P-18)、SD' 4.5・4.6。「読めない行」は キーなし・型違いに限る(未知の文字列は返す。P-45 (c) は案)。ログの項目・層は案(P-45 (d))。SEP-02 の単独の取得は SG3-27 で確定(P-45 (b)) |
| 4 | 400 の写像(C-13) | **400 を含めすべての読み取りの失敗を 503 に統一** | **推奨(検索・取得の 400 だけ 500)と違う** | 確定。SAPI-P-32・SAPI-P-6・6.2・6.4 R-7。SC 3.4・3.5・10.6(SAA-P-26)・13.1・13.5、SD' 3.2・4.8・5.1(SAM-P-9) |
| 5 | 429 と A 5.6(C-4。SAPI-U-1) | **Search も A 5.6 のとおり 2 回再試行する** | **推奨(Search だけ再試行しない)と違う** | 確定。SAPI-P-18・SAPI-U-1(解決)・2.7・6.2・6.4 R-4・I-149。SC 10.2・10.3(SAA-P-24)、SD' 4.8。HO-86 は取り下げ、HO-88 は見直し |
| 6 | `q` の処理順(SAPI-P-36) | 現案(空白除去 → NFC → 空判定 → 256 判定) | 推奨どおり | 確定。SAPI-P-36 |
| 7 | 並び順(C-6) | 2 キー維持 | 推奨どおり | SAPI-K-7 のまま(確定済み)。SAA-P-11 |
| 8 | SEP-03 の導出の置き場(C-1。SAPI-U-9) | Search 内に複製 + 契約テスト | 推奨どおり | 確定。SAA-P-18。SAPI-U-9 は解決 |
| 9 | `search` 区分とプール(C-3。SAPI-P-38) | **共有の読み取りクライアント + 区分 16** | **推奨(専用クライアント)と違う** | 確定。SAPI-P-38。SC 10.1・10.2(SAA-P-22・P-23)、SD' 2.2・3.2・4.1・4.8(SAM-P-8)。HO-83 は残す |
| 10 | OpenAPI の有効化変数(C-5。SAPI-P-23) | 共有(`LORELEY_API_OPENAPI_ENABLED`) | 推奨どおり | 確定。SAPI-P-23。SAA-P-21 |
| 11 | OpenAPI 設定の置き場(N-1) | `ApiConfig` に `openapi_enabled: bool` を 1 つ足す(c') | 推奨どおり | 確定。SAM-P-6。HO-87 は取り下げのまま |
| 12 | サービス層の HTTP 非依存(C-14) | HTTP 非依存にする | 推奨どおり | 確定。SAA-P-2・SAM-P-3。HO-89 は有効 |
| 13 | `q` の NFC の位置(C-7) | サービス層の入口(純粋関数)。実装位置は HTTP から独立した `criteria`(SC 4.6) | 推奨どおり | 確定。SAA-P-10 |
| 14 | SEP-03 の `_source` の絞り込み(C-8) | 応答モデル + キー集合のテストだけ | 推奨どおり | 確定。SAA-P-19 |
| 15 | `mget` の項目指定(C-2。SG2-4) | `source_includes` の列挙のまま | 推奨どおり | 確定。SAA-P-4。HO-84 は結論どおり(変更なし) |
| 16 | OpenAPI の書き出し(N-2。SAPI-U-10) | 書き出しの口だけ作る(コミット・CI 変更なし) | 推奨どおり | 確定。SAM-P-17。SAPI-U-10 は解決。HO-91 は有効 |
| 17 | OpenAPI の調整処理(N-3) | Search 側に複製 | 推奨どおり | 確定。SAM-P-10 |
| 18 | 新環境変数(C-12) | 足さない | 推奨どおり | 確定。SAA-P-20 |
| 19 | 結合テストの置き場(C-11) | 既存の `tests/integration/api` に足す | 推奨どおり | 確定。SAA-P-31 |
| 20 | リクエスト全体の期限(SAPI-P-39) | 設けない(#72 で扱う) | 推奨どおり | 確定。SAPI-P-39。HO-77 は有効 |
| 21 | SAPI-P-40・41・42 | 3 点とも現案どおり | 推奨どおり | 確定 |
| 22 | SAPI-P-43・44 | 2 点とも現案どおり | 推奨どおり | 確定 |
| 23 | SAPI-P-27〜31・33 | 現案どおり | 推奨どおり | 確定 |
| 24 | ゲート1・2で承認済みの案の最終確認: SAPI-P-1・3・5・6(承認済みの部分)・7・8・9・10・11・14・15・17・19・20・21・22・24・25・26・34・35 | すべて最終確定してよい。SAPI-P-1(マウント)は Admin の承認済み設計からの導出で個別承認ではない旨と、SEP-02 の 12 項目の過不足の確認を含む | 推奨どおり | 確定。SAPI-P-1 は「導出。ゲート3で確認」と注記。SAPI-P-9 は過不足の確認済み。SAPI-P-6 は SG3-3 と整合(読み取りの失敗は全体 503、読めた行の非 null は除外)。SAPI-P-18 は SG3-5 で内容が変わった |
| 25 | SAA-P・SAM-P のうち C・N にない構造上の案 | 案のまま記録し、実装時に確認する(0000 の完了条件はこの扱いで満たすとみなす) | 推奨どおり | **案のまま**(SC 14.4・SD' 10.3 に「案」で残る) |
| 26 | A v0.9 の差分案 | 承認(範囲: 2.2・5.4・9 章の HO 追記・HO の範囲表記の追従。HO の種別・緊急度の 4 件以外は仮置きで、承認後に見直す) | 推奨どおり | `api-base-design-v0.9.md`。回答 3・4・5・9 による HO の内容変更を含む |
| 27 | 追加確認(2026-12-07): SEP-02 の単独取得で非 null の項目(`source_id`・`index_status`・`truncated`)が読めない文書(SAPI-P-45 (b)。SG3-3 の回答は一覧の行についてで、単独の取得は未確認だった) | 503 `unavailable` を返し、ERROR ログで知らせる(ログは SG3-3 と同じ内容) | 推奨どおり | 確定。SAPI-P-45 (b)・2.6・4.2。SC 7.1・10.6(SAA-P-17 (b))、SD' 4.5・4.6 |
| 28 | 追加確認(2026-12-07): SEP-02 の `offset` の上限(int64)と JavaScript の数値精度(2^53 − 1) | 契約(int64)は維持し、注記だけ足す | — | 確定。4.1 の注記。契約・入力検証表・JSON 例は変えない |
| 29 | 実装タスクでの追加確認(2026-12-07。PR #97 のレビュー): `digest` の断片の長さの扱い(SAPI-P-3。区切りのない連続で断片が本文全体になる実測(SAPI-F-5)を受けて) | ハイライトの `pre_tags`・`post_tags` を要求ごとの乱数つきの目印にし、API が各断片の最初の目印を中心に最大長の窓で切り出し、目印を除いてプレーンな文字列にする(当たり位置を保つ)。目印のない断片(キーワードなし・当たりがタイトル・要約だけの文書)は先頭から最大長 | 推奨どおり(実装タスクの作業記録 0021 の「案S(推奨)」を選択。回答は実装タスクの作業記録 0022 の 1)。従来の「API 側で切らない」(SG2-2)を変える回答 | 確定。SAPI-P-3 (a)・2.2・6.4 R-1。SC 5.2・5.4、SD' 4.5・4.6。目印の形・窓の取り方の細部は案(SAA-P-34・P-35) |
| 30 | 同上: 1 断片の最大長 | 300 コードポイント | 推奨どおり(実装タスクの作業記録 0021 の案S の N = 300。回答は実装タスクの作業記録 0022 の 2) | 確定。2.7・SAPI-P-3 (a) |
| 31 | 同上: 設計書の改訂と実装の進め方 | 同じ PR #97 で設計書を改訂し、実装まで行う | 推奨の指定なし(実装タスクの作業記録 0021 は「同じ PR #97 または別 PR」の両方を挙げた。回答は実装タスクの作業記録 0022 の 3) | 本書 v0.2・SC v0.2・SD' v0.2 |
| 32 | 実装タスクでの追加確認(2026-12-07): `digest` の 1 断片の最大長 300 コードポイントの位置づけ | **契約の上限とする**(クライアントが依存できる。下げるのは互換、上げるのは非互換 = `v2`) | 設計書の案どおり(実装タスクの作業記録 0023) | 確定。SAPI-P-3 (d)・2.3・2.7。SAPI-U-18 |
| 33 | 同上: 切り出した断片の印と、切り詰めたことを示す項目 | 断片に**省略記号を付けない**。**切り詰めたことを示す項目も応答に足さない**(将来の拡張候補として残す) | 設計書の案どおり(実装タスクの作業記録 0023) | 確定。SAPI-P-3 (c)・2.2・3.7。SAPI-U-16 は将来拡張の候補として残す |
| 34 | 同上: OpenAPI に `digest` の `maxLength: 300` を出すか | **出さない**(応答モデルに制約を付けると、切り出しの不具合が応答の検証エラー 500 になる。上限は 2.7 と説明文で伝える) | 設計書の案どおり(実装タスクの作業記録 0023) | 確定。SAPI-P-3 (e)・7 章。SD' 4.4(SAM-P-19) |

**SC・SD' 側の対応**(旧仮番号): C-1 = SG3-8、C-2 = SG3-15、C-3 = SG3-9、C-4 = SG3-5、C-5 = SG3-10、C-6 = SG3-7、C-7 = SG3-13、C-8 = SG3-14、C-9 = SG3-3、C-11 = SG3-19、C-12 = SG3-18、C-13 = SG3-4、C-14 = SG3-12(C-10 は欠番)、N-1 = SG3-11、N-2 = SG3-16、N-3 = SG3-17。

### 8.8 申し送り(正本は A v0.9 の 9 章 9.2.16。HO-73〜93)

内容・種別・緊急度・状態の正本は A v0.9 の 9.2.16。本書は ID と要点だけを持つ。HO-73〜93 の 21 行を 3 文書が分担する(本書 HO-73〜85、SC 14.8 が HO-86〜88・93、SD' 10.6 が HO-89〜92。欠番・重複なし)。うち **HO-86・87 は取り下げ**(HO-87 は A 4 章が既に中立なため。HO-86 はゲート3で Search も 429 を再試行する回答(SG3-5)になり、A 5.6 への注記が不要になったため)で、**有効は 19 件**。有効な HO は、ゲート3(SG3-26)で A v0.9 の差分として承認済み。種別・緊急度の仮置きは、ゲート3の後に見直す。本書に関わるもの:

| HO | 要点 |
| --- | --- |
| HO-73 | SD §5・§2.1・§3.6 の旧仕様の追従改訂(I-140〜I-145。Issue #88 と重なる) |
| HO-74 | アナライザの選定・n-gram・独自イメージ・再インデックスは別タスク。検索語の解釈・重み・`digest` の設定・`q` の最大長を見直す(SAPI-K-12・K-20・K-22) |
| HO-75 | 検索インデックスのエイリアス名を Schema 4.1 で確定(HO-16 の閉じ込み) |
| HO-76 | Search 同居時の Admin 破壊的操作の公開範囲(BAPI-U-3)、`/` と Search View の配置(BAPI-U-4)。HO-49 の続き |
| HO-77 | Search のリクエスト全体の期限は設けない(#72。SAPI-P-39。確定(ゲート3。SG3-20)) |
| HO-78 | indexer-architecture の C-11 は「保証しない」で閉じる(SAPI-K-4) |
| HO-79 | PD の「関連箇所」と `digest` の用語対応(PD §10 に注記。I-147) |
| HO-80 | `summary` の出力長に上限がない(SAPI-U-7。Indexer の設計) |
| HO-81 | MCP の Origin 検証・接続方式は MCP の設計で扱う |
| HO-82 | `source_ids` の URL 長(Nginx の 414。SAPI-P-14。ID を短く保つ運用) |
| HO-83 | `search` 区分 16 と、Admin と共有する読み取りクライアントのプール(16)の取り合い、再試行の効果(SAPI-P-38・P-18。確定(ゲート3。SG3-9)。実装時に実測) |
| HO-84 | `ReadOnlyOpenSearch` に変更を加える場合の影響(SG2-4。SC 3.2 の結論は変更なし。確定(ゲート3。SG3-15)) |
| HO-85 | 絞り込み(文書形式・更新日)は将来拡張(PD §4.4・SD §5.1。I-141) |

A 2.2(URL の名前空間)・5.4(OpenAPI のパス)の Search の行は、A v0.9 の本文に足した(HO ではない)。A 4 章の `OPENAPI_ENABLED` の行は既に中立で追従不要(HO-87 は取り下げ。SC 14.8)。A 5.6 の 429 の注記(HO-86)は、ゲート3で Search も 429 を再試行する回答(SG3-5)になったため、取り下げた(SC 14.8)。
