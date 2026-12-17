# 0010 D3: 詳細設計書 v0.4 のレビュー結果

日付: 2026-12-17
担当: document-reviewer(報告をメインエージェントが保存)。レビュー対象: `docs/v0.x/system-design/crawler/connector/connector-web-v0.4.md`(起草直後の版)

## 総評

結論: **修正が必要**(Critical 1 / Important 10 / Suggestion 9 / Nitpick 3)。設計の骨格は堅い(列挙の `Failed` と削除の安全性、R6・R6b の反映、リトライ (a) とペーシング、取り消し案 (B)、ロールバックの事実関係、CW-K-6〜13 は 0001・0008 の範囲内、CW-P-7〜37 は全件が未確認の「案」)。

## メインエージェントによる事実確認(重要な指摘のコード照合)

- Critical は事実: `apps/web/src/search/components/ResultRow.vue:82`・`PreviewDialog.vue:126` が `:updated-at="item.source_updated_at"` を `DocumentOrigin.vue` に渡し、`DocumentOrigin.vue` は null でなければ「更新 <TimeText>」を描く。`apps/api/src/loreley_api/search/query/sorting.py` は、キーワードなしの一覧を `source_updated_at` の降順(日付なしは末尾)で並べる。`responseShapes.ts:32` は `source_updated_at` が NULLABLE。つまり Search API・Search View は null を既に扱える
- 私用領域ガードは事実: `apps/indexer/.../extraction/decoding.py:12,40` に、CP932 のデコード結果が私用領域(U+E000〜U+F8FF)を含めば読めない扱いにするガードがある(EUC-JP を CP932 と誤って復号したときの文字化けを防ぐ意図)。案 B で Connector が UTF-8 にして送ると、このガードを迂回する
- 取り消し案 (B): 設計書 11.2 で、(A) は反映の遅れに上限がなく、(B) は interface・保護ラッパ・`crawl` の変更を伴う(レビューは、さらに `documents/enumeration.py`・`documents/fetching.py`・`crawl/run.py` の例外変換も対象になると指摘)

## 指摘一覧

### Critical
- C-1 CW-P-21 の根拠「Search View は `source_updated_at` を表示しない」が誤り(9.2、17章 CW-P-21、16章の Admin View の行)。固定値 1970-01-01 を採ると、Last-Modified のない動的ページ(Web では多数派)が Search View で「更新 1970/01/01」と表示され、キーワードなしの一覧で末尾に沈む。0001 の前提「Search API・Search View は変更しない」にも反する。提案: 9.2 と 17章を訂正し、(a) 固定値を維持して Search View に「1970-01-01 は日付なしとして扱う」変更を入れる、(b) interface 4章を変えて null を許す(Indexer のバリデーション `DocumentBody.source_updated_at` が必須で、変更なし判定の改訂が要る。Search API・View は null 対応済み)、(c) 取得時刻は不可、を比較して U2 に出す。16章に Search View・Search API の追従改訂を足す

### Important
- I-1 `ConnectorInterrupted` が既存の例外変換 4 か所で `connector_internal_error` に変わる(11.3、12.4、16章): `documents/enumeration.py:104`、`documents/fetching.py:51`、`crawl/run.py:391`、`connectors/registry.py` の保護ラッパが、`ConnectorError` 以外の例外を変換する。シナリオ: 列挙中に取り消し → `connector_internal_error`(source)に変換 → ジョブが `cancelled` でなく `failed(enumeration_failed)`。fetch 中は document・unknown に変換され、リトライ・スキップ記録・連続スキップの計数に入る。提案: 11.3・16章に「3 つの変換箇所は `ConnectorInterrupted` を通す」を追記、module の documents の節も改訂対象に、fetch 中の扱いを明記、13.1 に結合テスト(取り消し → `cancelled`、スキップ記録が増えない)
- I-2 判定表 8.2 に、決定的でない観測を「存在しない」として列挙から落とす行がある(誤削除の経路)(8.2「範囲外への転送」「リダイレクトのループ・回数超え」「その他の 4xx」、8.4 (ii)): (a) 範囲外への転送は、既定の `login_url_prefixes` が `[]` なので、SSO・WAF・メンテナンス画面(別ホスト)への一時的な 302 が静かに「文書にしない」になる。(b) リダイレクトのループは、Cookie を保持しない(7.1)ので「Cookie を付けてから同じ URL へ転送する」型のページは必ずループする。(c) 「その他の 4xx」に 408(Request Timeout)・425・423 が含まれる(408 は一時的でリトライ対象にすべき)。シナリオ: 範囲内の `/docs/team/` 配下が、IdP の障害の間だけ別ホストへ 302 される → 配下の既存文書が列挙されない → `Completed` → TTL 後に削除(割合ルールは部分的な消失を防げない)。提案: 範囲外への転送とループは既定を `Failed`(`enumeration_incomplete`)にし、意図して外部へ移した URL は `exclude_prefixes` で除く。408 は 7.5 のリトライ対象に、425・423 は判定不能として `Failed`。CW-P-19 の中身の変更なのでユーザー判断
- I-3 10.1 のセッション ID の URL を「範囲外」にすると、列挙が静かに欠落する(10.1、4.1 の規則 3): Cookie を保持しない匿名クライアントに対して、Tomcat 系などは全リンクへ `;jsessionid=…` を付ける(PHP の `session.use_trans_sid` も同様)。設計書の規則では内部リンクがすべて範囲外になり、起点以外に辿れる文書がほぼなくなる(件数をログに出すだけで `Failed` にも warnings にもならない)。提案: セッション ID 系(`jsessionid`・`phpsessid`・`sid`・`sessionid` など)は除外でなくパスのパラメータ・クエリから該当部分を削除して正規化する(`URL_RULE_VERSION` に含める)。`token`・`signature`・`x-amz-*` など認証値は範囲外にしつつ、件数を warnings(または `Failed`)に出す。13.4 に「セッション ID が全リンクに付くサイト」のケースを加える
- I-4 文字コード変換 B が Indexer の私用領域ガードを迂回する。9.5「Indexer の `decode_text` と同じ順」は不正確(9.5 の決定の順序 5、欠点 5): 宣言のない EUC-JP が cp932 でたまたま復号でき(EUC-JP の 0xF0 以降の先頭バイトは私用領域に写る)、Web が UTF-8 にして送ると、Indexer は復号に成功し、私用領域を含む文字化けを索引化する(直接 CP932 を送れば `undecodable_text`)。欠点 5 の「Indexer の既存の制約と同じ」は事実と異なり、B によって悪化する。提案: 9.5 の cp932 の候補に Indexer と同じ私用領域チェックを入れる(含めば「復号できない」→ 原本のまま送る)。欠点 5 の記述と 13.1 の charset のテストを直す。Indexer 側のガードが変わったときのために整合を保つテストを置く
- I-5 0003 の I3 のテスト条件(URL 表記違いで重複しない)を、設計が満たしていない・明示もしていない(5.1、13.4): 0003 は「URL の正規化・リダイレクト・末尾のスラッシュ・クエリの並び順の違いで同じ文書が重複して登録されない」ことを求める。5.1 は末尾の `/` の付け外しとクエリの並べ替えを意図してしない。13.4 のケース 2 は同一 URL の再クロールの安定だけ。`/docs` と `/docs/`、`?a=1&b=2` と `?b=2&a=1` は、リダイレクトされない限り別文書になる。提案: 逸脱を明記し(理由: 別ページを誤って併合するリスク。重複が出る前提はリダイレクトでまとまるものだけ)、ユーザーに確認する。または規則の追加(空パスとルートの統一、クエリの並べ替え)を検討する。13.4 にもテストを足す
- I-6 既定の `include_prefixes` が、末尾の `/` のない起点でホスト全体に広がる(4.1 の規則 1): 既定は「スキーム・ホスト・ポート + パスの最後の `/` まで」。`https://wiki.example/docs`(末尾の `/` なし。実際はディレクトリ)は最後の `/` がホスト直後なので `https://wiki.example/` になり、ホスト全体が範囲になる(`https://wiki.example/docs?x=1` も同様)。提案: 起点の最後のセグメントにドットがなく末尾が `/` でないときはディレクトリとして扱う(`/docs` → `/docs/`)か、既定を設けず `include_prefixes` を必須にする。例を表に追加し、Admin View の説明文に書く
- I-7 「connectors/web は common に依存しない(R5)」は誤り。R11 の表示整形も落ちる(10.2 末尾、12.1): R5 は connectors が opensearch・indexer_client・他の機能に依存しないというルール。common は R10 で全層から使える(module 4.10)。FS は `connectors/filesystem/errors.py:19` で `common.display_text.format_display_text` を import している。提案: 「common は使える(R10)。説明文は `format_display_text` を通す。URL の表示形(クエリの伏字)だけ `web/redaction.py` で作る」と直す。`common.log_masking.redact_url_credentials` の再利用の可否も書く
- I-8 protego の版が「>=0.4,<1(仮)」(12.3): R5 は `>=0.7,<0.8` を推奨し、0.6.2 で ReDoS(CVE-2026-55520)を修正、0.7.0 で UA 照合の挙動も変わった。「>=0.4」は脆弱な版を許す。提案: `>=0.7,<0.8` を案として書き、CW-U-25 は最新版の確認だけを残す。lxml は Indexer と同じ `>=6.1` でよいか(Indexer の lock は 6.1.3)も一緒に確認する
- I-9 取り消しの反映の遅れの上限「120 秒 + 1 秒」が無条件に書かれている(11.3、17章 CW-P-27・28): `DeadlineGuard` は接続ができた直後に起動する(7.4)。名前解決(10 秒)・TCP 接続(10 秒)・TLS ハンドシェイクは対象外。ハンドシェイクは CW-U-21 で未確認、かつ 1 回の送受信ごとのタイムアウトだけで、バイトを少しずつ送るサーバーで全体の期限なしに延びうる。提案: 上限を「`request_deadline` + dns + connect(+ ハンドシェイクは CW-U-21 の結果次第)」と書く。先に生のソケットを作って Timer を起動する形(CW-U-21 の予備案)を、最初から設計に入れるか検討する
- I-10 外向き通信の既定(`denied_networks` が空)で、同じネットワークの内部サービスに届く(4.2 の 2・6、3.3、17章 CW-P-10): 管理者(MVP は認証なし)が `start_urls` に `http://opensearch:9200/` や `http://indexer:8001/` を登録できる。Docker のサービス名はプライベート IP に解決されるので 4.2 は通す。GET だけでも、`loreley-sources` の設定やジョブ記録などを、索引化された文書として検索できる。追加の拒否範囲の候補: `0.0.0.0/8`、`100.64.0.0/10`(100.100.100.200 は Alibaba のメタデータ)、AWS IPv6 のメタデータ `fd00:ec2::254`(`fc00::/7` 内)、6to4・NAT64 の埋め込み。提案(ユーザー判断): 同梱の compose で `LORELEY_CRAWLER_WEB_DENIED_NETWORKS` に自前のネットワークを既定で入れる。ドットを含まない(単一ラベルの)ホスト名を既定で拒否する案もある(社内の wiki のような短い名前が使えなくなるので設定で緩められるように)。固定の拒否に上の範囲を足す

### Suggestion(要点)
- S-1 17章の優先度が冒頭の定義と合わない(CW-P-9・CW-P-35 は「安全性・削除」に関わるので高に上げる。CW-P-19 の影響欄も直す)
- S-2 9.1「`size_hint` は Crawler は使わない」は事実と異なる(`documents/fetching.py` は `ref.size_hint > max_raw_bytes` のとき fetch の前に `oversize` を送出する。architecture 6.5)
- S-3 7.5 の対象の表の「確定(0008 Q-40-1 の範囲)」は不正確(確定は (a) の方式と「列挙中の HTTP 取得に限る」まで。対象の集合は CW-P-18 の案)
- S-4 HTML 解析の抜け: `<meta http-equiv="refresh" content="0;url=…">` をリンクの要素に加える。lxml の解析失敗・打ち切り(`huge_tree` 無効時の巨大ノード・深い入れ子)を検知する条件を決め、判定不能(`Failed`)にする
- S-5 名前解決用スレッド(`ThreadPoolExecutor`)がプロセスの終了を妨げうる(常駐の daemon スレッドにするか、CW-U-23 に終了時の挙動を加える。`close()` が executor を解放することを 11.5 に書く)
- S-6 4.2 の接続先の選び方が未定義(複数アドレスが返ったとき、検証済みのアドレスを順に試す。接続タイムアウトは合計で打ち切る、など)
- S-7 `max_pages` の数え方の曖昧さ(推奨: 範囲内 URL の最初の要求 1 件につき 1)
- S-8 3.2 の固定文の契約として足りない点(`request_interval_seconds`・`max_pages` の範囲外に許容範囲が含まれない。複数違反時の報告順序が未定義。説明文に添字が入るかが未定義)
- S-9 12.2 の「R2 の例外」は、module CM-U-8 への回答にあたる(R2 の文言変更は不要または最小限)
- S-10 8.1 の複数の起点(最大 20 件)で、辿った経路による分類の曖昧さ(「起点 URL は辿った経路によらず 8.1 の表で分類する」)

### Nitpick
- N-1 ホスト名の末尾のドット(`wiki.example.`)の正規化が 5.2 にない
- N-2 8.3 に、fetch でのリダイレクト先が robots で拒否された場合の行がない
- N-3 案の一覧が 2.1・16・17・18 に重複している(17章を正本にして、他は参照にとどめる案)

### 追加のレビュー指摘: cp1252 の候補順
9.5 の表で、latin1 系の宣言(us-ascii・iso-8859-1・windows-1252)に対し「utf-8 を先に、次に cp1252」としているが、サーバーの既定が ISO-8859-1 で実体が Shift_JIS のページ(Apache の `AddDefaultCharset` など)では、cp1252 が(0x81 などの未定義バイトを含まない短い仮名中心の文書で)成功して文字化けになりうる。cp1252 は最後の候補(meta の宣言と cp932 の後)にするか、外すことを推奨する。

## I-49(登録されていない connector_type のソースを PUT で更新すると 500 になる見込み)の事実確認

- 事実(レビューがコードを読んで確認。実際の HTTP 応答は未実行): `apps/crawler/src/loreley_crawler/api/routes.py:80-92` の PUT は保存済みの connector_type で `check_connector_config` を呼ぶ。`sources/validation.py:139-141` はレジストリが None を返すと `ValueError("connector_type is not registered")` を送出し、`check_connector_config`(`request_parsing.py:139-`)は `ConnectorError` だけを捕まえるので、ValueError は上へ抜ける。crawler-api の middleware が想定外の例外を 500 にする(module 4.1 の記述。middleware 自体は未確認)
- 影響は、Web を未登録に戻した後(ロールバック後)に、Web のソースを PUT で更新したときに限られる。通常の運用では起きない。15.2 の手順 1「戻す前に `schedule_cron` を null にする」で回避できる(設計書にすでに書いてある)。0000 は「Web の実装に直接関係しない既存機能の改善」をスコープ外としている
- レビューの推奨: 本タスクでは直さない。15.1 の既知の制約として残し、必要なら別 Issue にする(修正するなら、`routes.py` で `registry.find(stored.connector_type) is None` のとき明示的な応答(409 など)を返す小さな変更)。最終判断はユーザー

## ユーザー判断が要る点(U2 で確認する)

1. CW-P-21 `source_updated_at`(Critical): (a) 固定値 + Search View の変更、(b) interface・Indexer で null を許す(Search API・View は対応済み)
2. CW-P-19 判定表(I-2): 範囲外への転送・ループを既定で `Failed`にするか、現行の「文書にしない」+ 件数の警告にするか。408 のリトライ対象への追加
3. CW-P-29 秘密を含みうる URL(I-3): セッション ID は除外ではなく正規化して同一性を保つ案
4. 0003 の I3 条件(URL 表記違いの重複)(I-5): 規則を足すか、逸脱として承認するか
5. CW-P-10 `denied_networks`(I-10): 既定を空のまま README で推奨するか、同梱 compose で既定を入れるか、単一ラベルのホスト名を既定で拒否するか
6. CW-P-27 取り消しの方式: (B) は interface・architecture・module・documents の変更を伴う(I-1。範囲が広い)。(A) で足りるかも含めて判断
7. I-49: 本タスクで直すか、別 Issue にするか(推奨は別 Issue)
8. CW-K-9 / I-44(B): 欠点 1〜5 への対処(復号できないときの扱い、サイズ上限を変換後で判定、私用領域ガードを Connector にも入れる(I-4)、cp1252 を最後の候補にするか外す、meta の宣言)を再確認

## 設計書の良い点(維持すべき判断。レビュー報告より)

- CW-K-6〜13 は 0001・0008 の範囲内。CW-K-9 は「方向として採用。対処は案」と区別されている。CW-P-7〜37 は全件が「案」で、17章に優先度と選択肢つきで一覧されている
- robots.txt を取得できないときに、全面拒否を「範囲外」にせず `Failed` にしている(6.3)。0 件の `Completed` で削除が進む経路を塞ぐ判断
- `max_pages` に達したとき `Completed` にせず `Failed` にする。リトライ (a) の範囲を列挙中に限り、fetch は Crawler のリトライに任せる(3×3 回の掛け合わせを回避)
- R6・R6b の反映は正確(`read1` + `DeadlineGuard`、`preload_content=False`、`assert_hostname=False` を使わない、`Content-Encoding` 6 段以上は `DecodeError`、HTTP と TLS で切断の戻り値が違うこと)
- ロールバックの事実関係は実コードと一致(`crawl/start.py` の登録済みチェック、`scheduler._schedule` が `connector_type` を見ない、ジョブ記録は自動で消えない)。引用した行番号の抜き取り確認は一致

## 確認できなかった点

- crawler-api の middleware が想定外の例外を 500 にすることの実行確認。lxml の `huge_tree=False` での巨大ノードの扱い(実装時に実測)。Python の `euc_jp` と WHATWG の差、宣言なしの EUC-JP が cp932 で復号できてしまう割合(web-researcher に確認中)。ハンドシェイク中の期限(CW-U-21)、Linux での `shutdown`(CW-U-22)、実サイトの TLS。規模・時間の見積もり(推測)

## 変更したファイル

- 本作業記録のみ(レビュアーはファイルを書いていない)

## 未対応事項・次にやること

- web-researcher の外部情報 5 論点(`research/d2-followup-checks.md`)の結果を受け取る
- U2: 上の判断をユーザーに確認する
- 回答を「確定済みの回答」として、レビューの Critical / Important / Suggestion と一緒に system-designer に渡し、v0.4 を修正する(同じ v0.4 を直す。ユーザー確認前の版なので版は上げない) → 再レビュー
