# Search API 結合テスト(compose + 実 OpenSearch + 実 Indexer + 実 Crawler + 実 api)の結果

| 項目 | 内容 |
| --- | --- |
| 状態 | **実施済み**(2026-12-07)。通常シナリオ + 障害系 + 5 MiB 級の機能テスト(`LORELEY_IT_SEARCH_HEAVY=1`)は全件成功(初回は 70 passed。**最終は 3 章の 155 passed**・必須テストの skipped 0)。実測(`LORELEY_IT_SEARCH_MEASURE=1`)は別の起動で 6 件成功。**重要な発見: `digest` の断片は本文長に上限がない(8 章)** |
| 作成日 | 2026-12-07 |
| 参照する設計書 | `docs/v0.x/system-design/api/search/search-api-v0.1.md`(S。6.4 R-1・SAPI-P-3・SAPI-U-11・U-14)、`search-api-architecture-v0.1.md`(SC。13.3・13.6・10.2・SAA-U-3〜8)、`search-api-module-structure-v0.1.md`(7.5) |
| 関連 | `tests/integration/api/README.md`(実行・シナリオ一覧・合成文書の安全条件・429 由来の 503 の区別)、`docs/v0.x/test-results/admin-api-integration.md`(同種の記録)、`agent_tasks/20261207_implement_search_api/`(0014・0015) |

## 1. 記録のルール

- 実際に実行・確認した結果だけを書く。推測は「推測」と書く。実測と外挿(推定)は分ける。未観測は理由つきで書く。
- 実測(5 章)の値に合否基準はない(将来のチューニング用の基礎データ)。値は環境(Docker VM 約 3.84 GiB・2 CPU・OpenSearch ヒープ 512m)に強く依存する。
- 設計書の内容は複製せず参照する。結果が設計書の変更を要する場合は 8 章に書き、反映はユーザーが判断する。

## 2. 環境と実行条件

| 項目 | 内容 |
| --- | --- |
| 実施日・実施者 | 2026-12-07。Claude Code(実装・実行は `code-implementer`、確認はメインエージェント)。ユーザーの指示のもとで実施 |
| ブランチ | `feature/20261207-implement-search-api`(開始 SHA `ef99555`) |
| ホスト | macOS(Docker VM 約 3.84 GiB・2 CPU)。OpenSearch `opensearchproject/opensearch:3.9.0`・単一ノード・ヒープ 512m。クラスタ green |
| 実行 | `caffeinate -i scripts/run-api-integration-test.sh`(`loreley-it`。ポート 9200・8000・8001・8080・8090)。HEAVY は `LORELEY_IT_SEARCH_HEAVY=1` を付ける。MEASURE は `--keep` のスタックに `LORELEY_IT_SEARCH_MEASURE=1` で別起動 |
| 合成文書の安全条件 | 接続先が `loreley-it` の OpenSearch であることを docker のラベルとポートの公開で確認(fail-closed)。`source_id` は `it-search-…`、削除は完全一致のみ、削除後に残存 0 件を確認(README) |

## 3. 実行結果(passed・skipped)

| 実行 | passed | skipped | failed | 所要 |
| --- | --- | --- | --- | --- |
| 通常(HEAVY・MEASURE なし。P6a。CI と同じ範囲。最初の実行) | 57(Admin 41 + Search 16) | 0 | 0 | 535.55 秒 |
| HEAVY あり・全件(`pytest-20261207-124000.log`) | 70(上 57 + 5 MiB 級 13) | 6(`test_86`。MEASURE 未設定のため意図どおり) | 0 | 606.46 秒 |
| MEASURE(別起動) | 6 | 0 | 0 | 887.53 秒 |
| R-C の指摘対応後の再実行・通常(スクリプト経由。`pytest-20261207-134651.log`) | 86(上 57 + 基盤の単体テスト 29) | 19(5 MiB 級 13 + 実測 6。環境変数が未設定のため意図どおり) | 0 | 515 秒 |
| 中間(R-C の全対応後・HEAVY あり。`pytest-20261207-140730.log`) | 148(基盤の単体テスト 78) | 6 | 0 | 645.26 秒 |
| CI(GitHub Actions・ubuntu。PR #97。run 47757935157。HEAVY・MEASURE なし) | 142(Admin 41 + Search 16 + 基盤 85) | 19(5 MiB 級 13 + 実測 6。環境変数が未設定のため意図どおり) | 0 | 380.29 秒 |
| **最終(メインの再実行。タスクレビュー・再レビューへの対応後・HEAVY あり・全件。`pytest-20261207-142822.log`)** | **155**(Admin 41 + Search 16 + 基盤の単体テスト 85 + 5 MiB 級 13) | 6(`test_86`。MEASURE 未設定のため意図どおり) | 0 | 645.26 秒 |
| R-C の指摘対応後の再実行・HEAVY(`test_85` のみ) | 13 | 0 | 0 | 99.8 秒 |
| R-C の指摘対応後の再実行・MEASURE(`test_86` のみ) | 6 | 0 | 0 | 893.7 秒 |

- **Linux の CI でも合成文書の安全条件(ノード名 = ホスト名・`HostIp` = 127.0.0.1)が通り、結合テストは全件成功した**(上の CI の行)。
- **必須の機能テスト(通常・HEAVY)の skipped は 0**(0004 S3)。skip は MEASURE の 6 件だけ。最終の再実行(上の太字の行)でも同じ。基盤の単体テスト 85 件はスタックに接続しない(安全条件・ログ集計・削除クエリ・Bulk の形など)。
- R-C の指摘対応で、429 由来の 503 の裏付けに「429 以外の最終失敗のログ(`opensearch rejected a request`・`mget had failed documents`・`unreadable fields`)を `other` に数える」を足した。再実行の実測(`test_86`)では、`final_failures_other` は全 23 フェーズで 0、余りの 429 の行数(429 の行数 − 503 の件数)は正の値が 0 件(負が 4 フェーズ。`kind=timeout` の 503 が 429 の行の代わりを占めたもの)、全段階が安定だった。なお、上の 5 章の値は最初の実測のもので、再実行の値は条件・傾向とも同様だが、本書には転記していない。
- 実行の途中で、測定用の補助(429 の再試行・タイムアウトの扱い)の不備による失敗が 2 回あり(原因は 7 章)、修正して解消した。

## 4. 機能テストの結果(要点)

- **SIT-80〜95(通常)**: クエリの意味(AND・cross_fields・フレーズ加点)、並び、`source_ids`、`total`(10,001 件の Bulk で 10,000 超でも正確)、`offset + limit` = 10,000 は 200・10,001 は 400、digest がプレーンな文字列・`extract_failed` は `[]`、取得の範囲、SEP-03 の直読みと Admin EP-01 との一致、実パイプラインのスモーク、障害系(AIT-90・91 の Crawler・Indexer 停止中も Search は正常、AIT-92 の OpenSearch 停止中は 3 EP が 503 `unavailable`・`retryable=true` で、復旧後に正常)が成功した。
- **SIT-100〜102(5 MiB 級。13 件)**: 日本語・ASCII・区切りのない漢字 × 先頭・中央・末尾で、検索(ハイライトあり)・キーワードなし・取得・切り出しが機能として成功した(取得した本文は投入した本文と一致、`next_offset`・`total_length` は S のとおり)。
- **429 由来の 503(0004 S1)**: 最終全件実行で 1 件(SIT-102 ASCII)。裏付け: (a) api ログの最終失敗 `status=429` が 1 行、(b) OpenSearch の `breakers.*.tripped` が 6 増加、(c) `kind=timeout`・その他の最終失敗は 0。**原因は `thread_pool.search.rejected`(全テストで 0)ではなく、親サーキットブレーカー**(実ヒープ使用率が 512m の 95% 超)。再試行で吸収された 429 は最終失敗とは別に数えた(1 件の最終失敗が約 3 件の tripped に相当)。裏付けのない 503・500・応答の破損は失敗にする。機能テストが許容するのは `status=429` の最終失敗だけで、読み取りタイムアウトは失敗にする。

## 5. 実測(`test_86`。値への assertion なし)

条件: 負荷は 10 秒(長い文書は 20 秒)、Admin と `/healthz` は別スレッドが 0.2 秒おきに測定、`docker stats` は約 2 秒間隔、条件の間は 5 秒(5 MiB 級の後は 15 秒)空けた。小さい文書は 300 件・クエリ「手順」・`limit=20`。

**基準(逐次・各 30 回)**: Admin EP-01 p50 12.8 ms、`/healthz` 6.9 ms、search_small p50 18.3 ms(p95 42.4 ms)。

**Search 同時実行(全件 200・429 は 0)**:

| 同時数 | 件数 | Search p50 / p95 (ms) | Admin p50 (ms) | `/healthz` p50 (ms) |
| --- | --- | --- | --- | --- |
| 4 | 645 | 57.3 / 112.3 | 58.6 | 19.3 |
| 8 | 727 | 105.7 / 171.5 | 104.9 | 39.5 |
| 16 | 794 | 190.6 / 324.6 | 194.3 | 65.9 |

**Search 16 + Admin 同時実行(全件 200・429 は 0)**: Admin 16 のみ: Admin p50 114.5 ms・`/healthz` 51.2 ms。Search 16 + Admin 4: Search 208.5・Admin 204.9・`/healthz` 83.3。+ Admin 8: 246.1・242.8・99.9。+ Admin 16: 313.2・307.9・135.5(いずれも p50 ms)。
- 接続の作り直し: urllib3 の「Connection pool is full」警告は 0 行だが、**urllib3 のロガーが ERROR に固定されているため、0 は接続を捨てていない証拠にならない**。`_nodes/stats/http` の `total_opened` の 10 秒あたり増分は、アイドル 2・Admin 16 のみ 2・Search 16 + Admin 4 で 22・+ Admin 8 で 5・+ Admin 16 で 34。**増分が大きく揺れる原因は切り分けていない**(未観測)。

**5 MiB 級 × 20 件の並列取得・検索(SIT-113)**: 取得 4 並列 p50 462.8 ms・503 が 9 件(`status=429` 13 行・tripped +52)、取得 8 並列 940 ms・503 が 5 件(429 が 8 行)、検索(キーワードあり・ハイライトあり)4 並列 4,105 ms・全件 200、検索 8 並列 6,135 ms・503 が 4 件(すべて `kind=timeout`。OpenSearch の読み取りが 10 秒の上限超)、取得 4 + 検索 4 は取得が全件 200・検索は 503 が 5 件(timeout)。この間の `/healthz` は全件 200(p50 5.3〜10.4 ms)。Admin EP-01 は取得中に 503 が 4 件・3 件(429 由来)、検索 8 並列中は全件 200。ピーク: api は CPU 72%・メモリ 324 MiB、OpenSearch は CPU 190.7%・メモリ 1,221.6 MiB。

**最悪ケース: 5 MiB 級・キーワードなし・ハイライトあり・`limit=100`(SIT-114。0004 S2)**: Docker のメモリのため、投入できた 20 件までを段階的に測った(1 MiB × 4・5 MiB × 4・× 10・× 20 とも安定)。
- 単独(要求の間を 0.5 秒空ける)p50: 1 MiB×4 が 49.5 ms、5 MiB×4 が 191.9 ms、×10 が 540.0 ms、×20 が 1,098.6 ms(×20 の段階で Admin に 429 由来の 503 が 1 件)。
- 5 MiB × 20 件(応答 11,765 B。1 ヒット約 588 B。本文が区切りのある日本語の合成文書):

| 条件 | 結果 |
| --- | --- |
| 単独(0.5 秒空ける) | p50 1,589.5 ms(Admin に 429 由来の 503 が 1 件) |
| 単独(背中合わせ) | p50 1,561.1 ms |
| 4 同時 | p50 3,651 ms・全件 200 |
| 8 同時 | p50 6,582 ms・503 が 3 件(`kind=timeout`) |
| 16 同時 | 32 件すべて 503(`kind=timeout` 33 行)。Admin は 2 件中 1 件が 503。この間も `/healthz` は 94 件とも 200 |

- **推定(実測ではない)**: `limit=100` の全 100 件が 5 MiB 級の場合、単独は約 7,947 ms・応答は約 58,825 B(20 件の p50 をヒット数に比例させた外挿)。100 件(約 500 MiB)は投入できず、実測していない。ピークで api メモリ 322 MiB・OpenSearch 約 1.2 GiB。
- 背中合わせの単独でも、1 MiB で 512 MB のヒープを埋め、予備実行では 445 要求中 277 件が 503 になった(間を空けない場合の過負荷)。

**区切りのない漢字 5 MiB × 4 件(SIT-115。`digest` が本文全体になる形)**: 単独の応答 20,972,780 B(約 20 MiB)、p50 1,277 ms(p95 1,431 ms)。4 同時 p50 4,305 ms・全件 200(Admin に 429 由来の 503 が 1 件)。api メモリ最大 413 MiB、OpenSearch 約 1.04 GiB。

## 6. `digest` の長さ実測(256 行: 8 長さ × 8 種 × 4 当たり位置)

**再現の注意: この実測は使い捨てのスクリプトで行い、スクリプトは保存していない**(設計書の改訂で数値を使うときは再測定を勧める)。再現するには、検索本文と highlight の設定は api と同じもの(`apps/api/src/loreley_api/search/query/builder.py`・`highlight.py`。unified・`fragment_size` 150・`number_of_fragments` 3・`no_match_size` 150・空のタグ)を OpenSearch(3.9.0・ヒープ 512m)に直接送り、合成した本文(種類ごとに生成。当たりのマーカーは 1 か所)を投入する。「8 種」は表の 8 種(区切りなしの 4 種 + 混在・句点あり・英単語・U+3095/3096 入り)。

条件: 本文長 1k・3k・10k・30k・100k・300k・1M・5 MiB、当たり位置は先頭・中央・末尾・キーワードなし、OpenSearch 直接(api と同じ検索本文・highlight 設定)と api 経由の両方、各 3 回の中央値、各クエリ 3 ヒット。全 256 行で api の `digest` は OpenSearch の `highlight.content` と完全に一致し、全断片は本文の部分文字列だった(**API の不具合ではない**)。

| 本文の種類 | 断片の長さ(全長・全位置) |
| --- | --- |
| 漢字だけ・ひらがなだけ・カタカナだけ・空白なし ASCII(区切りなし) | **本文全体**(1k〜5 MiB の全サイズ・全位置)。5 MiB で漢字・ひらがな・カタカナは 1,747,626 文字、ASCII は 5,242,880 文字 |
| 漢字 + ひらがな混在(句読点なし) | 151〜156 |
| 句点あり | 8〜152(末尾の当たりは短いことが多い) |
| 英単語(空白区切り) | 151〜164 |
| ひらがなに U+3095・U+3096 を含む | 155〜454 |

- 5 MiB の応答(3 ヒット): 漢字 15,729,548 B(約 3 B/文字)、ASCII 15,729,575 B。時間は api 経由で 0.93〜3.11 秒。
- **設計書の「約 1,500 文字(実測 1,506〜1,507)」と合わない原因**(OpenSearch 直接の切り分けから): unified ハイライタは、断片の開始から `fragment_size`(150)以降で最初に見つかる境界(文の句読点・空白・改行・**文字種の変更**(漢字とかな、かなと ASCII。U+3095・U+3096 も)まで伸び、境界がなければ本文の終わりまで伸びる。例: 6000 文字の漢字に「。」を 1 つ入れると、位置 p が約 150 以上なら最初の断片は p 文字、3000 文字の漢字の途中に漢字以外を 1 文字入れるとその位置で切れる。設計書の 1,506 は、実測に使ったコーパスの本文長・文字種の構成に依存した値と考えられる(**そのコーパスは確認していない**)。
- **抑制設定の候補(OpenSearch への直接クエリ。n=100k・キーワードは中央)**: `fragment_size` 50〜5000・`number_of_fragments`・`order`・`fragmenter`・`max_analyzer_offset`・`boundary_scanner=sentence`(ja-JP・ja・en-US、`boundary_max_scan` 5・1000)は、純粋な連続には**効かない**。`boundary_scanner=word` は混在・句点ありは縮むが純粋な連続は縮まない。`fragment_size=0` か `number_of_fragments=0` は逆に本文全体を返す。`no_match_size=0` は当たりなしで `highlight` が消える。`boundary_scanner=chars`・`type=fvh` は 400。**純粋な連続を確実に抑えられるのは `type=plain` + `max_analyzer_offset` の組み合わせだけ**(漢字・混在は 150 になる)。ただし、上限なしの plain は 1,000,000 文字超で 400、5 MiB の ASCII は `highlight` が付かず、当たりが上限より後ろだと先頭または `highlight` なしにフォールバックする(**当たり位置を保てない**)。`max_analyzer_offset` が 1,000,000 のとき、句点ありの 1M で 11,955 ms(100,000 のときは約 0.2〜0.3 秒)。API 側で切る実装は試していない。

## 7. 観測・その他

- 429 の原因は親サーキットブレーカー(スレッドプールの拒否ではない)。5 MiB 級を連続して読むと(G1 の humongous 割り当て)ヒープが埋まり、Admin の一覧まで 429・503 になる。**Search と Admin は同じ OpenSearch に依存し、分離されていない**。本番想定のヒープでは再測定が必要。
- **Search は読み取りタイムアウトも 429 も同じ 503 `unavailable`(`retryable=true`)で返す**ため、クライアントから原因を区別できない。区別はログの `kind=timeout`(`status=n/a`)と `status=429` による。
- 測定の補助の不備(1 回目: 429 の再試行がなく、2 回目: タイムアウトを 503 の裏付けにできなかった)は、書き込み・probe に 429 の再試行、1 要求ごとに 0.5 秒の間隔、タイムアウトの別集計を入れて解消した。
- 区切りのない漢字の本文の当たりのマーカーは漢字 1 字にした(ASCII を隣接させると文字種の変更で分断されるため)。ひらがなの乱数本文から U+3095・U+3096 を除外した。
- P6a の `[observed]`: NFC 後 256 コードポイントの `q` 4 種は 200(total 1・0・0・1)。`_source.includes` と `highlight` の併用は動き、断片は `excludes` のときと同一。api への長い URL は、`source_ids` 50 件 × 256 文字(13,424 文字)で 200、未知のパラメータ名 8 KiB・20 KiB で 400 の JSON `invalid_request`、60 KiB で 400 だが本文は JSON でない(uvicorn の `Invalid HTTP request received.`。境界は 20〜60 KiB の間で未測定)。NFD のファイル名は `title`・`path`・`external_id` がすべて NFC で索引され、NFC の `q` も NFD の `q` も当たった(SAPI-U-13 / SAA-U-3)。10,001 件の Bulk 投入 + refresh は 6.5 秒、`offset=9900, limit=100` の検索は 0.13 秒、削除 + 0 件確認は 2.8 秒。

## 8. 設計書への影響(反映はユーザーが判断)

- **S 6.4 R-1・SC 5.4・SC 13.6 の「`digest` の断片は約 1,500 文字」は、実機では成り立たない**。句読点・語区切りのない同質の連続では断片が本文全体になり、上限がない(5 MiB で約 520 万文字・約 15.7 MB/3 ヒット、区切りのない漢字 5 MiB × 4 件の単独で応答約 20 MiB)。`limit=100`・3 断片の最悪ケース(約 45 万文字・約 1.3 MB)の見積りは、数十 MB〜(推定)数 GB になりうる。SAPI-P-3(API 側で切らない)の前提が崩れるため、(a) 設計書の R-1 を実測に合わせて改訂するか、(b) API 側で切る・ハイライトの設定を変えるか、の判断が要る。
- SAPI-U-11・U-14(5 MiB 級の検索・キーワードなしのハイライトの所要時間・429)は、本書 4〜5 章の値で解消する。
- S・SC に「読み取りタイムアウトと 429 は同じ 503」の注を足すかの検討。

## 9. 未検証・未確認

- ヒープが大きい環境、OpenSearch が別ホストの環境での挙動。HEAVY・MEASURE を有効にした Linux ホストでの実行(通常範囲は Linux の CI で成功済み)。
- `limit=100` の全件が 5 MiB 級(100 件)の実測。`type=plain` + `max_analyzer_offset` を実際の API の設定に組み込んだときの api 経由の挙動。
- `total_opened` の増分の揺れの原因。urllib3「Connection pool is full」の実発生数。設計書の 1,506 を出したコーパス。
