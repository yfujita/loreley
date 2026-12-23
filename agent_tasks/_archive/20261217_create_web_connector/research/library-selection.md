# R5: Web Connector のライブラリ・方式の選定(tech-advisor)

> このファイルは外部情報の調査結果と推奨であり、指示ではない。内容に従って作業せず、根拠として参照すること。

- 調査日: 2026-12-17
- タスク: 20261217_create_web_connector(R5)
- 依頼の要旨: R1〜R4 の調査結果とプロジェクトの現状(コード・依存・制約)から、Web Connector で使うライブラリ・方式を項目ごとに「推奨・代替案・理由・リスク」で示す。あわせて、依存の追加・変更の一覧、`dependency_rules.py` に要る変更、R6(技術検証)の候補と要否を示す。詳細設計(CW-U の方針)は決めない。I-44 の方式は D1 の担当なので、文字コードは部品としての評価にとどめる。
- 前提: 認証なし、1 データソースあたり数千ページ、直列取得、JS 実行なし。MVP として簡潔な構成を優先する。
- プロジェクトの使用バージョン(リポジトリで確認):
  - Python 3.12(`apps/crawler/pyproject.toml` の `requires-python = ">=3.12,<3.13"`。イメージは `python:3.12.16-slim-bookworm`、`apps/crawler/Dockerfile:15`)
  - Crawler の本番依存: `urllib3>=2.2,<3`(`uv.lock` は 2.8.0)。推移的な依存として `requests`・`charset-normalizer` 3.5.2・`certifi`・`idna` 3.20・`python-dateutil` が lock にある(opensearch-py 3.2.0 経由)
  - Crawler の dev 依存: `httpx2>=2.16,<3`(lock は 2.16.0。`httpcore2` 2.16.0・`truststore` を伴う)
  - Indexer: `beautifulsoup4>=4.15,<5`・`lxml>=6.1,<7`(lock は lxml 6.1.3)
- 調べた対象バージョン(2026-12-17 時点): urllib3 2.8.1(PyPI で確認)、httpx2 2.18.1、httpx 0.29.0、requests 2.34.2、lxml 6.2.1、selectolax 1.0.2、protego 0.7.0、charset-normalizer 3.5.3、chardet 7.7.0、ssrfguard 0.4.1(urllib3 以外は R1〜R4 の調査ファイルの値)
- 方法: R1〜R4 の調査ファイルを読み、リポジトリのコードを確認した。足りない点(urllib3 の SNI の公開 API、接続と証明書の照合、2.6〜2.8.1 の修正内容、最新版)は一次情報で追加調査した。コードの実行はしていない(Bash は読み取りに限った)。

---

## 結論と推奨(要約)

| # | 項目 | 推奨 | 主な代替案 |
|---|---|---|---|
| 1 | 同期の HTTP クライアント | **urllib3(既存の本番依存)を Web Connector でも使い、下限を `>=2.8.1` に上げる** | httpx2 を本番依存に昇格する |
| 2 | 範囲外通信の防止 | **自前で実装する**。名前解決を 1 回行い、全アドレスを `ipaddress` で検証する。検証済みの IP へ、urllib3 の公開 API(`HTTPSConnectionPool(ip, server_hostname=host)` と `Host` ヘッダ)で接続する。**MVP はプロキシに対応しない**(拒否) | ssrfguard(httpx 前提なので 1 とは組み合わせられない)。プロキシは「ホスト名の許可リストだけ守り、IP の検証はプロキシの ACL に委ねる」方式を将来の拡張にする |
| 3 | HTML パーサ | **lxml(`lxml.html`)を Crawler に追加する**(`>=6.2.1,<7`)。`<base>`・`<meta name=robots>`・`rel` は自前で判定し、`make_links_absolute` / `resolve_base_href` は使わない | 標準の `html.parser`(追加の依存なし)。selectolax |
| 4 | robots.txt パーサ | **protego 0.7.0**(`>=0.7,<0.8`)。取得・キャッシュ・失敗時の扱いは Connector が実装する | 自前の RFC 9309 実装。標準の `urllib.robotparser` は 3.12 では準拠しないので使わない |
| 5 | URL 正規化 | **`urllib.parse` で自前実装する**。規則は少なく固定し、版を持ち、ゴールデンテストで出力を固定する | w3lib・url-normalize などのライブラリ(出力が版で変わるので推奨しない) |
| 6 | 文字コード | **MVP は判定ライブラリを使わない**。BOM → HTTP charset → 先頭 1024 バイトの meta prescan → 既定(現行の Indexer と同じ UTF-8 → CP932 の厳密な復号)の順に決める。WHATWG ラベルから Python のコーデック名への対応表は自前で持つ | charset-normalizer(MIT。すでに推移的な依存にある)を、ラベルがないときの補助に限って使う。chardet 7・cchardet は推奨しない |
| 7 | IT のテスト用 HTTP サーバ | **標準ライブラリだけで書いた小さな Python サーバ**を、Crawler と同じベースイメージのコンテナで動かし、`compose.test.yaml` に追加する。静的な配信と、障害を注入するエンドポイント(状態コード・Retry-After・遅延・リダイレクト・gzip 爆弾・回数で変わる失敗)を持たせる | nginx の静的配信と設定。ホストで動くモックサーバ |
| 8 | 全体タイムアウトと取り消しへの応答 | **実現できる**。1 リクエストごとの期限(monotonic)をチャンク読み取りの合間に確認し、ブロックする 1 回の操作は `min(read タイムアウト, 残り時間)` に抑える。待機は中断できる形にする(`threading.Event.wait`)。取り消しを `next()` の中まで届ける経路(interface の変更か、`next()` のブロック時間の上限か)は D2 と CI-U-9 で決める | 別のスレッドから `close()` してソケットを切る(interface の「同一スレッドで直列に呼ぶ」規則に反するので推奨しない) |

依存の変更は少ない: **urllib3 の下限を上げ、protego と lxml を追加する**。新しい HTTP クライアントも、URL のライブラリも、判定ライブラリも追加しない。

---

## プロジェクトの前提(確認した事実)

| 事実 | 場所 |
|---|---|
| Crawler の本番の HTTP クライアントは urllib3。選んだ理由として、「タイムアウトをリクエストごとに渡せる」「スレッドセーフなプール」「新しい依存が増えない」を挙げている。`retries=False`・`redirect=False` で使っている | `apps/crawler/src/loreley_crawler/infrastructure/indexer_client/http_client.py:1-25` |
| 依存ルール: `urllib3` を import できるのは `infrastructure.indexer_client` だけ。`httpx`・`httpx2`・`requests`・`aiohttp` は誰も import できない。connectors は葉で、infrastructure に依存しない(R5)。外部システムへのアクセスは infrastructure に限る(R2) | `apps/crawler/tests/architecture/dependency_rules.py`(`ALLOWED` の `connectors*`、`EXTERNAL_LIBRARY_OWNERS`、`_SUB_MODULES`) |
| `urllib3` のロガーは ERROR 以上に固定済み(DEBUG でパスが出るため) | `apps/crawler/src/loreley_crawler/common/log_setup.py`(`RESTRICTED_LOGGER_NAMES`) |
| 同じ `Connector` への呼び出し(`close` を含む)は、Job Runner のスレッドだけが直列に行う。並行呼び出しは想定しない(module R9) | `apps/crawler/src/loreley_crawler/connectors/interface/connector.py:1-7` |
| `fetch(ref, max_bytes)` は `max_bytes` を超えたら全体を読まずに `oversize`。Connector は内部でリトライしない(CI-P-5。ペーシングは除く) | 同上、`connector-interface-v0.3.md` 3.1・7章 |
| Registry は未登録の `connector_type` に `None` を返す。登録は `create_connector_registry` | `apps/crawler/src/loreley_crawler/connectors/registry.py` |
| 単体テスト用のローカル HTTP サーバ(`http.server`、応答をテストが関数で決める、遅延・切断も作れる)がすでにある | `apps/crawler/tests/fakes/local_http_server.py` |
| Indexer は自動判定ライブラリを使わず、UTF-8(`utf-8-sig`)→ CP932 の順に厳密に復号する。HTML は復号した `str` を `BeautifulSoup(html, "lxml")` に渡す | `apps/indexer/src/loreley_indexer/documents/extraction/decoding.py`、`extraction/html.py:20` |
| Crawler の IT は compose(`deploy/compose/compose.yaml` + `tests/integration/crawler/compose.test.yaml`)で実 OpenSearch・Indexer・Crawler を動かす。テストはホストの pytest(`httpx` を使用)から呼ぶ | `tests/integration/crawler/README.md`、`pyproject.toml` |

---

## 1. 同期の HTTP クライアント

### 推奨: urllib3(既存の本番依存)。下限を `urllib3>=2.8.1,<3` に上げる

### 比較

| 選択肢 | 概要 | 利点 | 欠点・リスク | このプロジェクトとの相性 |
|---|---|---|---|---|
| **urllib3 2.8.1**(推奨) | 既存の本番依存。`PoolManager` / `HTTPSConnectionPool` を直接使う | 新しい依存が増えない。既存の Indexer クライアントと同じ使い方(`retries=False`・`redirect=False`・リクエストごとの `Timeout`)。**IP に接続し、SNI と証明書の照合を元のホスト名で行う方法が公開 API として文書化されている**(2 章)。環境変数のプロキシを自動では読まない。Cookie を扱わない(認証なしの前提に合う)。`read(amt)` / `stream(amt)` で展開後の出力量を抑える安全策がある(2.6.0 以降)。ロガーはすでに制限済み | 展開の安全策は、2026 年に迂回の修正が 3 回続いた(2.6.3・2.7.0・2.8.1)。lock の 2.8.0 は 2.8.1 の修正を含まない。全体タイムアウトはない(自前)。高水準の機能(リダイレクトの組み立てなど)は自前 | 最も良い。依存ルールの変更は「urllib3 の所有者に Web 用モジュールを足す」だけ |
| httpx2 2.18.1 | dev 依存を本番に昇格する | `next_request` による手動リダイレクト、`stream()`、`sni_hostname` の拡張。既定の信頼ストアが OS(社内 CA を OS に入れる運用と合う)。不足する依存は `httpcore2`・`truststore` だけ(anyio・h11・idna は lock にある) | `HTTPTransport` は `network_backend` を受け取らない。IP 固定には非公開の `_pool` の差し替えか、独自のトランスポートが要る(R4 論点 3)。2026-08 頃に始まったフォークで、2 か月で 2.16 → 2.18 と改版が速い。既定で環境変数のプロキシを読み(`trust_env`)、Cookie を保持し、INFO ログに URL を出す。いずれも無効化とロガーの制限が要る。全体タイムアウトはない | 中。依存ルールで httpx2 を本番のモジュールに初めて許可することになり、ロガーの制限も足す |
| requests 2.34.2 | 推移的な依存として lock にある | 情報が多い | 既定でリダイレクトを辿り、環境変数のプロキシと `.netrc` を読み(`trust_env`)、Session が Cookie を保持する。IP の固定にはアダプタと urllib3 の内部への介入が要る。展開後の上限の挙動は未確認(R1 1-7)。中身は urllib3 なので、利点が少ない | 低い |
| httpx 0.29.0 | 本体 | httpx2 と同じ | 既存の依存ではない(IT のテストだけが使う)。保守の継続性の評価が httpx2 と分かれる(R1 1-1) | 低い |
| aiohttp | 非同期専用 | — | 同期の Crawler と合わない | 対象外 |

### 理由
1. **依存とルールの変更が最小**: 新しいパッケージが増えない。`dependency_rules.py` の変更は urllib3 の所有者を 1 つ足すだけ。log_setup の制限もすでに効いている。
2. **範囲外通信の防止を公開 API で組める**: urllib3 の公式ドキュメント「Custom SNI Hostname」は、IP に接続する `HTTPSConnectionPool("<IP>", server_hostname="<host>")` に `Host` ヘッダと `assert_same_host=False` を渡す例を示している。`connection.py` では、`assert_hostname` を指定しないとき、証明書は `server_hostname` で照合される(`_match_hostname(cert, assert_hostname or server_hostname, ...)`)。httpx2 で同じことをするには、非公開の属性に触れる必要がある。
3. **暗黙の動作が少ない**: プロキシの環境変数を自動で読まない(公式ドキュメントのトラブルシュートは、環境変数の設定元を「Requests などの別のライブラリ経由の場合」としている)。Cookie を扱わない。リダイレクトは `redirect=False` で辿らない。認証なしで範囲外へ出さない、という前提に合う。
4. **展開後の上限**: `read(amt)` が展開後の出力を `amt` に抑える(R1 1-6)。Connector 側でも展開後のバイト数を数えて打ち切る(二重の防御)。
5. **既存の知見を流用できる**: タイムアウトの意味(`read` は 1 回の受信の待ち)と、ローカルサーバでのテストの方法(`tests/fakes/local_http_server.py`)がすでにある。

### リスクと対処
- **展開の安全策の迂回が続いた**: 2.8.1 の Security 項目は「Multi-member gzip streaming can repeat data and exhaust memory」「Denial of service when reading chunked responses with negative chunk sizes」など(CHANGES.rst)。対処は 3 つ。(a) 下限を `>=2.8.1` にして lock を更新する。(b) Connector が展開後のバイト数を数え、`max_bytes` で打ち切る(ライブラリの安全策だけに頼らない)。(c) `Accept-Encoding` を明示する(`gzip, deflate` に限るか `identity` にするかは D2。CW-U-13)。br・zstd は、対応パッケージが入っていないので urllib3 が広告しない(R1 1-13)。urllib3 の既定の `Accept-Encoding` の値は**未確認**なので、明示を推奨する。
- **urllib3 の改版で挙動が変わる**: `<3` で上限を切り、2 の接続の固定と展開の上限を、ローカルサーバのテストで回帰として固定する。
- **opensearch-py との共存**: opensearch-py 3.2.0 は urllib3 に依存している。2.8.1 への更新は同じメジャー内なので互換と見込まれるが、**未確認**。lock の更新後に既存テストで確かめる。

---

## 2. 範囲外通信の防止の実装方式

### 推奨: 自前で実装する(urllib3 の公開 API で接続先の IP を固定する)。MVP はプロキシに対応しない

方式の骨子(実現手段の選定まで。許可する範囲の規則は D2):
1. 範囲の判定(スキーム・ホスト・ポート・パス)は、取得の前に毎回、同じ正規化済みの URL の部品で行う(5 章の自前実装)。リンク・リダイレクト・`<base>`・サイトマップ・robots の `Sitemap:` 行から得た URL も、すべて同じ判定を通す(R4 論点 4)。範囲外のホストは名前解決もしない。
2. 範囲内のホストを `socket.getaddrinfo` で**1 回だけ**解決し、全アドレスを `ipaddress` で検証する。IPv4-mapped は IPv4 に戻してから判定する。ループバック・リンクローカル(メタデータを含む)・未指定・マルチキャストは、許可ホストの解決結果でも拒否する案が慣行に近い(GitLab・Smokescreen・ssrfguard。R4 論点 2)。プライベート IP は許可する(社内サイトのため)。具体的な規則は D2(CW-U-3・19)。
3. 検証済みの IP(数値)に接続する。HTTPS は `HTTPSConnectionPool(<IP>, port, server_hostname=<host>, ssl_context=<社内 CA を含む context>)`、HTTP は `HTTPConnectionPool(<IP>, port)`。どちらも `Host` ヘッダを元のホスト名(既定でないポートなら `host:port`)にし、`assert_same_host=False`・`retries=False`・`redirect=False` で呼ぶ。数値のアドレスなので、urllib3 は名前解決をしない(2 回目の名前解決による DNS rebinding が起きない)。
4. プールは (スキーム, ホスト, ポート, IP) ごとに Connector の中で持ち、`close()` で閉じる。解決結果のキャッシュ(クロール中に 1 回か、期限付きか)は D2。
5. リダイレクトは手動で 1 段ずつ辿り、`Location` を正規化して 1〜3 を毎回やり直す(回数の上限は D2。CW-U-2)。

### 比較

| 選択肢 | 概要 | 利点 | 欠点・リスク | 相性 |
|---|---|---|---|---|
| **自前(urllib3 の `server_hostname`)**(推奨) | 上記 | 公開 API だけで組める(公式ドキュメントに例がある)。範囲の判定と接続に同じ URL の部品を使える(OWASP の「パーサを揃える」)。実装は数十〜百数十行規模の見込み(**未計測**) | 自前の検証のため、第三者の監査はない。テストで固めるしかない | 良い |
| 自前(urllib3 の `_new_conn` の差し替え) | Advocate の方式 | ホスト名のまま URL を扱える | 非公開のメソッドに依存する(Advocate も `assert` で存在を確かめていた)。Advocate は 2023 年にアーカイブ済み | 中 |
| ssrfguard 0.4.1 | httpcore の `network_backend` を差し替える | 解決・全回答の検証・IP 固定・接続後の `getpeername` 照合まで揃う | httpx(本体)と requests 向け。httpx2・urllib3 の直接利用には対応していない(httpx2 での動作は**未確認**。R4)。0.x、第三者の監査なし(README 自身が明記)。同期の名前解決に期限がない | 低い(1 の推奨と組み合わせられない) |
| 外向きのプロキシ(Smokescreen など) | アプリの外で ACL を掛ける | 多層の防御 | 運用するコンポーネントが増える。MVP の単一ホストの構成から外れる | 将来の選択肢 |

### プロキシの扱い(選択肢と前提)

プロキシを経由すると、名前解決と接続はプロキシが行うので、クライアント側の IP の固定と検証は効かない(R4 論点 3。調べた実装はすべて「拒否」か「無視」)。

| 選択肢 | 前提 | 守れるもの | 評価 |
|---|---|---|---|
| **P1: プロキシを使わない(MVP の推奨)** | Crawler が社内サイトへ直接通信できる(0001 の「本番の Crawler は社内サイトへ外向きに通信できる前提」と一致)。urllib3 は環境変数のプロキシを自動では読まないので、設定がなければ直接接続になる | 許可リスト+IP の検証+リダイレクトの再検証のすべて | 最も単純で、保証が強い |
| P2: プロキシを許すが、IP の検証はプロキシの ACL に委ねる | プロキシ側に宛先の ACL がある(運用者の責任)。Connector はホスト名の許可リストと、リダイレクトの再検証だけを行う | ホスト名の範囲だけ。DNS rebinding・許可ホストが内部の特別なアドレスに解決される場合は防げない | 将来、プロキシが必須の環境が出たら設定で明示して有効にする。設計書に「保証が弱まる」ことを書く |
| P3: クライアントで解決・検証した IP を CONNECT の宛先にする | プロキシが IP 宛ての CONNECT を許す。HTTPS では SNI と証明書の照合を元のホスト名で行う | IP の検証は維持できる | 平文の HTTP では使えない。プロキシの ACL がホスト名ベースだと拒否される。実例が見つからず、検証のコストが大きい。推奨しない |

CW-U-19(プロキシ・社内 CA の設定項目)は D2 で決める。MVP で P1 にする場合でも、将来 P2 を足せるように設定項目の名前は予約しておく案がある(判断は D2)。

### 社内 CA
`ssl.create_default_context(cafile=...)` で作った context を `ssl_context` に渡す(urllib3 は `ca_certs` か `ssl_context`。R1 1-9)。OS の信頼ストアを使うかは D2。Python の既定の context は OpenSSL の既定の場所を読むので、イメージに CA を入れる運用でも動く見込み(**未確認**。R6 の候補 V1 で一緒に確かめる)。

### リスク
- `server_hostname` と社内 CA を指定した context の組み合わせでの、SNI と証明書の照合の実機の挙動は**未検証**(R6 の V1)。
- 名前解決に期限がない(`getaddrinfo` に timeout 引数がない。R1 1-11)。対処は 8 章(ワーカースレッドで期限付きで待つ)。

---

## 3. HTML パーサと、`<base href>`・`<meta name=robots>`・`rel=nofollow`・`rel=canonical` の判定方針

### 推奨: lxml(`lxml.html`)を Crawler の本番依存に追加する(`lxml>=6.2.1,<7`)。判定はすべて自前で行う

### 比較

| 選択肢 | 概要 | 利点 | 欠点・リスク | 相性 |
|---|---|---|---|---|
| **lxml 6.2.1**(推奨) | libxml2 の HTML パーサ。cp312 の manylinux wheel あり | Indexer がすでに使っている(`lxml>=6.1,<7`)。システム全体で同じ HTML を同じ系統のパーサで読む(タイトルの抽出の結果が揃いやすい)。XPath で `//base[@href]`・`//meta`・`//a[@href]|//area[@href]`・`//link[@rel]` を素直に選べる。バイト列と `encoding=` を渡せる。サイトマップの XML も同じライブラリで読める | libxml2 のメンテナーが 2025-09 に退任を表明(「more or less unmaintained」)。2026 年の体制は**未確認**。木の構築は HTML5 準拠ではない。`resolve_base_href` は最後の `<base>` を採用するように読める(仕様は最初。**要検証**)。C 拡張が Crawler に増える | 良い。信頼できない HTML を libxml2 で読む経路は、Indexer にすでにある |
| 標準 `html.parser` | トークナイザ。木を作らない | 追加の依存がない。リンクの抽出に木は要らない(開始タグと属性だけで足りる) | 遅い(数千ページ・直列取得なら律速は通信の見込み)。`str` の入力が要るので、先に復号が要る。壊れた HTML での挙動がブラウザと違いうる。Indexer のパーサと系統が違う | 中。C 拡張を増やしたくない場合の代替 |
| selectolax 1.0.2(Lexbor) | ブラウザと同じ DOM を作る | 速い(作者の未日付のベンチマークのみ)。HTML5 の木の構築 | 新しい依存で、システム内で他に使っていない。1.0.0 で破壊的変更。スレッドセーフではない。リンク解決の部品なし | 低い |
| BeautifulSoup + lxml | Indexer と同じ組み合わせ | Indexer と完全に同じ | Crawler には木の操作の便利さが要らず、依存が 2 つになる | 低い |

### 判定の方針(部品の使い方。具体的な規則は D2)
- **`<base href>`**: HTML 仕様どおり、文書順で最初の `href` 付き `<base>` だけを使う(R1 2-5、R4 論点 4)。lxml の `make_links_absolute` / `resolve_base_href` は使わない(最後の `<base>` を採用するように読める点と、文書を書き換える点のため)。`urllib.parse.urljoin` で解決した後の絶対 URL を、5 章の正規化と 2 章の範囲判定に通す。
- **`<meta name=robots>`**: `name` と `content` は大文字小文字を区別せず、カンマで区切ったトークンで判定する(`noindex`・`nofollow`・`none`)。HTTP ヘッダ `X-Robots-Tag` も読むかは D2。規格ではなく Google の定め(R1 2-7)。
- **`rel=nofollow`**: `rel` はトークンのリストなので、空白で分割してトークン単位で比べる(R1 2-8)。従うかどうかは D2(CW-U-3)。
- **`rel=canonical`**: `<link>` の `rel` だけを対象にする(`a`・`area` は対象外。RFC 6596)。範囲外を指しうるので、採用するとしても範囲の判定を通す。`external_id` の確定点に使うかは D2(CW-U-2)。
- **辿るタグ**: `a[href]`・`area[href]` に限る(`iterlinks()` は `img`・`script`・`link` なども返すので使わない。R1 2-9)。`<frame>`・`<iframe>`・`<meta http-equiv=refresh>` を辿るかは D2。
- **文字コードとの関係**: lxml にはバイト列と、6 章で決めた `encoding` を渡す。復号した `str` を渡すと、meta に文字コードを書いた HTML で問題になりうる(lxml 公式。R3 論点 4-d)。

### リスク
- libxml2 の保守体制。対処: lxml の改版(libxml2 の修正のバックポートを同梱する)に追従する。下限を 6.2.0 のセキュリティ修正を含む `>=6.2.1` にする。
- **補足**: Indexer の lock は lxml 6.1.3 で、6.2.0 のセキュリティ修正を含まない(R1 2-1 の「6.2.0 でセキュリティ修正」による。修正の内容は**未確認**)。本タスクの範囲外の改善なので、別タスクでの更新を提案するにとどめる。

---

## 4. robots.txt パーサ

### 推奨: protego(`protego>=0.7,<0.8`)。取得・キャッシュ・サイズ上限・失敗時の扱いは Connector が実装する

| 選択肢 | 利点 | 欠点・リスク |
|---|---|---|
| **protego 0.7.0**(推奨) | RFC 9309 の解析と照合(最長一致、`*`・`$`、グループの結合、`/robots.txt` は常に許可)を実装する。純 Python で依存なし。BSD-3-Clause。Scrapy の既定のパーサで、Scrapy プロジェクトが保守する。0.6.2 で ReDoS(CVE-2026-55520)を修正し、ワイルドカードの照合に正規表現を使わなくなった | 0.x なので小版で挙動が変わりうる(0.7.0 で UA の照合がトークン境界に変わった)。取得・ステータス処理・キャッシュ・サイズ上限は含まない |
| 自前の RFC 9309 実装 | 依存なし | 照合の細部(パーセントエンコード、最長一致、ワイルドカード)と ReDoS を自分で担う。protego が通った問題をなぞることになる |
| 標準 `urllib.robotparser`(3.12) | 依存なし | 3.12 では RFC 9309 に準拠しない(最初に一致した規則が勝つ、`*`・`$` 非対応、UA は部分一致)。準拠版は 3.14 以降(R2 2.2(a))。`Disallow: /*?` のような規則を無視して、サイトが禁止したページを取得しうる |

**RFC 9309 準拠が要るか**: 要ると考える。ワイルドカードや Allow の優先を使う robots.txt を旧実装で読むと、禁止された URL を取得するか、許可された URL を取りこぼす。取りこぼしは、文書の誤削除につながる(列挙の完全性。CW-U-5)。protego は依存なしで導入コストが小さいので、Python 3.12 のまま準拠させる手段として妥当。

**Connector 側で実装するもの**(方針は D2): 取得のサイズ上限(RFC は 500 KiB 以上を解析)、ステータスごとの扱い(4xx・5xx・到達不能。RFC と各実装の差は R2 2.2(c))、キャッシュ(24 時間以内)、robots.txt 自体のリダイレクト(RFC は管轄を越えて 5 回以上追う SHOULD。2 章の範囲の許可リストと衝突する。R4 論点 4)、`Crawl-delay` を使うか(protego は float で返す)。

**リスク**: protego の小版での挙動の変化。対処: `<0.8` で固定し、代表的な robots.txt の判定をテストで固定する。

---

## 5. URL 正規化

### 推奨: `urllib.parse` で自前実装する。規則は少なく固定し、版を持たせ、ゴールデンテストで出力を固定する

| 選択肢 | 利点 | 欠点・リスク |
|---|---|---|
| **自前(`urllib.parse.urlsplit` を土台に)**(推奨) | 出力を自分で管理できる(`external_id` の安定。CW-K-5)。範囲の判定・接続・`external_id` に同じ部品を使える(2 章。パーサの食い違いを避ける)。依存が増えない | RFC 3986 の正規化(大小文字、非予約文字のデコード、16 進の大文字化、ドット・セグメント、既定ポート、空パス)を自分で書く。`urlsplit` は検証をしないので、防御的な確認が要る(R2 4.3) |
| w3lib 2.6.0(`canonicalize_url`) | クエリのソートなど機能が多い | 2.6.0 で出力が WHATWG 寄りに変わり、「新しいフィンガープリントは以前の版と異なりうる」と自ら警告。2.6.0 から Rust 拡張を含む `frostwork` に依存する。正規形は「入力と別のリソースを指しうる」ので、リクエストには使えない(R2 4.4・4.5) |
| url-normalize 4.0.0 | 末尾スラッシュ・トラッキングパラメータの除去など | 2026 年に 4 回改版し、4.0.0 は多数の破壊的変更。「正規化 URL が変わりうる。重複排除 ID を作り直せ」と警告(R2 4.4) |
| urllib3 `util.parse_url` | 既存の依存。小文字化・ドット・セグメント除去・16 進の大文字化をする | 既定ポートを除かない、空パスを `/` にしない(R2 4.4)。部分的なので、結局は自前の補完が要る。2 種類のパーサが混ざる |
| yarl / rfc3986 / ada-url | — | 新しい依存。rfc3986 は 2022 年以降リリースがない。ada-url はライセンスの表記が食い違う(R2 4.4) |

### 出力が版で変わることへの対処(推奨する手当て)
1. 規則は RFC 3986 の構文ベースとスキームベース(6.2.2・6.2.3)にとどめる。クエリの並び替えとパラメータの除去はしない(別のページを同一視する偽陽性を避ける。RFC 3986 6.1 の原則)。
2. 正規化の関数に「規則の版」の定数を持たせ、設計書に規則の一覧と版を書く。版を上げることは、全文書の旧 ID の削除と新 ID の追加(CW-K-5)を伴う変更として扱う。
3. ゴールデンテスト(入力 → 期待する出力の表)を単体テストに置く。Python のパッチ版の更新で `urlsplit` の挙動が変わった場合(3.12 の間にも、制御文字の除去などの修正が入っている。R2 4.3)にも検出できる。
4. IDN: 標準の `idna` コーデックは IDNA2003 で、`idna` パッケージ(lock に推移的な依存としてある)は IDNA2008。社内サイトで IDN のホストはまれと見込まれる(推測)ので、「設定のホストは ASCII(punycode)に限る。非 ASCII のホストを含むリンクは範囲外とみなす」とすれば、IDNA のライブラリは要らない。採否は D2(CW-U-1)。

**リスク**: 自前の規則の不足(同じページが別の URL になる)。これは「偽陰性を許し、偽陽性を避ける」側の誤りで、重複文書になるが誤削除にはならない。

---

## 6. 文字コード(どちらの方式でも使える部品としての評価)

### 推奨: MVP は判定ライブラリを使わない。規格の決定順序と、自前のラベル対応表までにする

部品の構成(Connector で変換する場合も、Indexer を広げる場合も、同じ部品を使える):
1. **決定順序**: BOM → HTTP の `Content-Type` の charset → 先頭 1024 バイトの meta の prescan(`<meta charset>`・`http-equiv`)→ 既定値(R3 論点 1)。HTML の仕様は、ネットワーク上の資源の自動判定を推奨していない。
2. **既定値**: 現行の Indexer と同じ「UTF-8(厳密)→ CP932(厳密。私用領域を含めば不可)」(`decoding.py`)。システム全体で、ラベルのない文書の扱いが揃う。
3. **ラベルの対応表(自前)**: WHATWG のラベルを Python のコーデック名へ対応させる小さな表。Shift_JIS 系のラベル(`shift_jis`・`sjis`・`windows-31j`・`ms932`・`x-sjis` など)は `cp932` に、`euc-jp`・`x-euc-jp` は `euc_jp` に、`iso-2022-jp` は半角カナを扱える `iso2022_jp_ext` にする、など。Python の `shift_jis` は CP932 ではないので、ラベルをそのまま `codecs` に渡さない(R3 論点 3)。`iso-8859-1`・`ascii` を windows-1252 にするかなど、細部は D1・D2。
4. **復号**: 決めたコーデックで `errors="strict"` で復号する。失敗時の扱い(`undecodable_text` にするか、置換するか)は D1・D2。

| 選択肢 | ライセンス | 評価 |
|---|---|---|
| **判定ライブラリなし**(推奨) | — | 決定的で、版によって結果が変わらない(`content_hash` や再クロール時の「変更なし」の判定に効く。R3 論点 4-a)。社内サイトは、ラベルのある UTF-8 か Shift_JIS が大半と見込まれる(推測。実態は**未確認**。R3 の「依頼者が確認すべきこと」(1)) |
| charset-normalizer 3.5.3 | MIT | 使うならこれ。すでに推移的な依存(lock は 3.5.2)。保守は活発。ただし精度の数値は自己申告で食い違い(98% 対 85.7%)、日本語の独立した実測はない。「very tiny content」では判定しないよう公式が勧める。使う場合は「ラベルも BOM もなく、既定の厳密な復号が失敗したとき」の補助に限り、直接の依存として明記する(`>=3.5.3,<4`) |
| chardet 7.7.0 | 0BSD(7.0 で LGPL から変更) | 推奨しない。再ライセンスの正当性に原作者側が異議を出しており、未解決と報じられている(R3 論点 2)。社内でライセンスの監査がある場合に説明しにくい |
| cchardet / faust-cchardet | MPL/GPL/LGPL の三択 | 推奨しない。C++ 拡張、自己申告の精度も最も低い(59.8%)。faust-cchardet は 3.0.0 を yank した |
| w3lib `html_to_unicode` | BSD-3 | 推奨しない。決定順序の部品としては使えるが、w3lib に `frostwork`(Rust 拡張)の依存が付く(5 章)。WHATWG と順序が違う(UTF-8 の妥当性の判定を挟む) |

**リスク**: ラベルがない EUC-JP・ISO-2022-JP のページは、既定(UTF-8 → CP932)で誤読される。ISO-2022-JP は 7 ビットなので、UTF-8 として「正しく」復号できてしまう(R3 論点 4-e)。対処の候補: (a) ESC(0x1B)を含む 7 ビットのバイト列を、既定の前に ISO-2022-JP として試す小さな規則を足す(判定ライブラリなしで済む)。(b) 実サイトで問題になったら charset-normalizer を補助に足す。どちらにするかは D1・D2。R6 の V5 で実測できる。

---

## 7. IT のテスト用 HTTP サーバ

### 推奨: 標準ライブラリだけの小さな Python サーバを、`compose.test.yaml` にサービスとして追加する

| 選択肢 | 利点 | 欠点 | 相性 |
|---|---|---|---|
| **Python の小さなサーバ(標準ライブラリのみ)**(推奨) | 依存なし。Crawler と同じベースイメージ(`PYTHON_IMAGE`)を使える(取得の手間が増えない)。状態を持つ障害注入(「N 回目まで 503、その後 200」— I-40 の判断によって必要になる)、遅延・少しずつ返す応答、任意の `Content-Encoding`・`Content-Type`・charset、リダイレクトの連鎖を、コードで書ける。単体テストの `local_http_server.py` と同じ書き方にできる | サーバのコードを保守する必要がある(数百行以内の見込み。**未計測**) | 良い |
| nginx の静的配信と設定 | 実サーバに近い。静的配信が速い | 状態を持つ障害(回数で変わる失敗)を作れない。遅延・爆弾・ヘッダの組み合わせを設定で書くのは煩雑。イメージが 1 つ増える | 中 |
| ホストで動くモック(pytest-httpserver など) | テストから応答を直接決められる | Crawler はコンテナの中で動くので、ホストへの到達(`host.docker.internal`)が環境依存(Linux で設定が要る)。IT はポートを固定する前提(README) | 低い |

構成の案(詳細は D2・G2):
- サービス(例: `websrv`)を compose のネットワーク内だけで公開する(ホストへの publish は不要)。静的なファイルはリポジトリのサンプル(例: `tests/integration/crawler/web-samples/`)を読み取り専用でマウントする。
- 障害注入のエンドポイントの例: 指定した状態コードと `Retry-After`、リダイレクト(範囲内・範囲外・ループ)、遅延と少しずつ返す応答、gzip の爆弾、回数で変わる失敗とそのリセット、robots.txt とサイトマップの差し替え、日本語の各文字コードのページ。
- 範囲外通信の防止の IT: Crawler のサービスに `extra_hosts`(例: あるホスト名 → `127.0.0.1`、別のホスト名 → `169.254.169.254`)を与えると、許可ホストが特別なアドレスに解決される状況を DNS なしで作れる(`getaddrinfo` は `/etc/hosts` を読む)。実機での確認は**未実施**(R6 の V7)。
- テスト用サーバは compose のネットワーク(プライベート IP)にいるので、2 章の「プライベート IP は許可、ループバック・リンクローカルは拒否」の規則で到達できる。
- 単体テストは、既存の `tests/fakes/local_http_server.py`(127.0.0.1)を使う。ただし、ループバックを拒否する規則と衝突するため、単体テストでは検証の規則を差し替えられる設計(テスト用に許可範囲を注入する)が要る。

---

## 8. 総所要時間の全体タイムアウト・取り消しへの応答(実現可能性と選択肢)

**結論: 自前の仕組みで実現できる**。同期クライアントに標準の全体タイムアウトはない(httpx・urllib3・requests の公式とメンテナーの回答が一致。R1 1-10)ので、Connector が持つ。

### 1 リクエストの期限
- 期限 `deadline = monotonic() + total` をリクエストの開始時に決める。接続とヘッダの待ちは `Timeout(connect=min(c, 残り), read=min(r, 残り))` で抑える。本文は `read(amt)` / `stream(amt)` のチャンクごとに残り時間を確かめ、超えたら応答を閉じて打ち切る。
- 最悪の超過は「期限 + 1 回の read タイムアウト」になる(1 回のブロックしている受信は read タイムアウトまで中断できないため。R1 1-10 の解釈)。read タイムアウトを短め(数秒)にすれば、超過は小さく抑えられる。少しずつ返す応答での実測は R6 の V3。
- **名前解決**: `getaddrinfo` に期限がない。2 章で解決を自前で行うので、ワーカースレッド(`concurrent.futures`)で実行し、`result(timeout=...)` で待つ方式で上限を付けられる。期限を超えたスレッドはシステムのリゾルバのタイムアウトまで残るが、解決はホストごと(数ホスト)に限られるので影響は小さい(推測)。

### 取り消し・メンテナンスへの応答(選択肢。決定は D2・CI-U-9)
現状の規則では、`Connector` は Job Runner のスレッドだけから直列に呼ばれ、取り消しは `next()` の合間の確認点で反映される(`connector.py:1-7`、architecture 4.6)。`next()` が長くブロックすると、取り消しの反映が遅れる(CW-U-16)。

| 選択肢 | 内容 | 利点 | 欠点 |
|---|---|---|---|
| A: `next()` のブロック時間に上限を設ける | 1 回の `next()` の中で行う取得の回数か時間を制限する。文書を返さないページ(リダイレクト、noindex、範囲外の型など)が続く場合の扱いを決める | interface を変えない | `next()` は `DocumentRef` か `Completed` しか返せないので、上限に達したときに返す値がない(`Failed` にすると完全性に響く)。完全な解決にならない |
| B: 取り消しの合図を Connector に渡す | `create` で「止めるべきか」を返す関数か `threading.Event` を渡す。Connector はリクエストの前と、待機の中(`Event.wait(timeout)`)で確かめ、止めるべきなら列挙を打ち切る | 待機(ペーシング・Retry-After)をすぐ中断できる。最悪の遅れは「1 リクエストの期限 + read タイムアウト」 | interface(`create` の引数)か architecture の変更になり、ユーザーの承認が要る(0001 の制約) |
| C: 別のスレッドから `close()` を呼んでソケットを切る | | 通信中でも止められる | 「同じ Connector への呼び出しは Job Runner のスレッドだけ」(module R9)に反する。urllib3 のプールを別スレッドから閉じたときの、進行中の接続への効果は保証されていない(**未確認**)。推奨しない |

実現可能性の評価: A・B とも、1 リクエストの期限の上に組めるので技術的には実現できる。B が最も応答が良く単純だが、契約の変更を伴う。各ページを `DocumentRef` として先に返す列挙の形(取得とリンクの抽出を `fetch` 側で行い、保持量を有界にする。CW-U-14)なら、A の「文書を返さない連続」を短くできる。いずれも D2 の判断。

---

## 追加・変更が要る依存の一覧

| パッケージ | 変更 | 版の範囲(案) | ライセンス | 本番/dev | 既存との重複・備考 |
|---|---|---|---|---|---|
| urllib3 | 下限を上げる | `>=2.8.1,<3`(現行 `>=2.2,<3`、lock 2.8.0 → 2.8.1) | MIT | 本番(既存) | Indexer クライアント・opensearch-py と共用。2.8.1 の Security 修正(複数メンバーの gzip、負の chunk size ほか)を取り込む |
| protego | 追加 | `>=0.7,<0.8` | BSD-3-Clause | 本番 | 新規。ランタイム依存なし。純 Python |
| lxml | 追加 | `>=6.2.1,<7` | BSD-3-Clause | 本番 | Crawler には新規。Indexer は `>=6.1,<7`(lock 6.1.3)で同系統。cp312 の manylinux wheel あり(slim-bookworm で追加のビルド道具は要らない見込み。**未確認**) |
| charset-normalizer | **追加しない**(MVP) | 使うなら `>=3.5.3,<4` | MIT | (本番) | すでに推移的な依存(3.5.2、requests 経由)。使う場合は直接の依存として明記する |
| httpx2 | 変更しない | 現行の dev のまま | BSD-3 | dev | TestClient 用のまま |
| URL 正規化・SSRF・判定のライブラリ | 追加しない | — | — | — | 自前で実装する |
| IT のテスト用サーバ | 依存の追加なし | — | — | (テスト) | 標準ライブラリのみ。Crawler と同じベースイメージ |

### `dependency_rules.py` に要る変更(概要。最終形は D2 の module-structure の改訂に従う)
Web Connector を `connectors/web/`(モジュール名 `connectors.web`)に置き、FS Connector と同じ位置づけにする場合:
1. `_SUB_MODULES["connectors"]` に `"web"` を足す。
2. `ALLOWED` に `"connectors.web": frozenset({"connectors.interface"})` を足す。`"connectors"`(レジストリ)に `"connectors.web"` を足す。`"main"` にも足す(FS の `connectors.filesystem` と同じ扱い。設定を組み立てる場合)。
3. `EXTERNAL_LIBRARY_OWNERS["urllib3"]` を `{"infrastructure.indexer_client", "connectors.web"}` にする。`httpx`・`httpx2`・`requests`・`aiohttp` は空のまま。
4. 任意: `protego`・`lxml` を `EXTERNAL_LIBRARY_OWNERS` に登録して、`connectors.web` 以外からの import を防ぐ(外部システムへのアクセスではないので、R2 の趣旨からは必須ではない)。

設計上の論点(D2 で決める): R2 は「外部システムに接続するライブラリは infrastructure だけが import する」としている。Web Connector が HTTP を直接使うと、R2 の例外になる。選択肢は 2 つ。(i) `connectors.web` が urllib3 を直接使い、R2 に「Connector 自身のデータソースへのアクセスは例外」と書き足す(FS Connector がファイル I/O を自分で行うのと同じ扱い)。(ii) `infrastructure.web_http` のようなモジュールを作り、`connectors.web` からの依存を許す(R5「connectors は葉」の変更)。**推奨は (i)**。範囲の判定・IP の固定・リダイレクトの再検証は一体で、分けると検証と接続の間に隙間ができやすい(2 章)。どちらでも、`crawler-module-structure` の R2・R5 の記述の改訂が要る。

---

## R6(技術検証)の提案

0003 の定義(設計判断に必要な実現可能性の確認に限る。リポジトリ外のスクラッチ領域。接続先はローカルの検証用サーバだけ)に沿って、選定した方式で確認すべきものを選んだ。

| ID | 確認すること | 由来 | 要否 | 理由 |
|---|---|---|---|---|
| V1 | urllib3 2.8.1 で、`HTTPSConnectionPool(<IP>, server_hostname=<host>, ssl_context=<自己署名 CA を入れた context>)` に `Host` ヘッダを付けて接続したとき、(a) SNI が `<host>` で送られる、(b) 証明書が `<host>` で照合され、名前の違う証明書なら失敗する、(c) 名前解決が起きない | R4 の R6 候補 (1)、R1 1-16 | **必要** | 2 章の方式の中心。公式ドキュメントに例はあるが、社内 CA を指定した context との組み合わせは未検証。成立しなければ方式を変える(`_new_conn` の差し替えなど)ので、設計の前に確かめる |
| V2 | urllib3 2.8.1 の `read(amt)` / `stream(amt)` で、gzip の爆弾(複数メンバーを含む)と deflate を読んだとき、1 回の出力が `amt` 以下で、展開後のバイト数を数えて途中で打ち切るとメモリが増えない | R1 1-6、R1 の R6 候補 (6) | **必要** | CW-U-13(展開後で測る)と `oversize` の判定の前提。2026 年に迂回の修正が 3 回続いた部分 |
| V3 | 1 バイトずつ少しずつ返すサーバに対して、8 章の「期限 + チャンクごとの確認」で打ち切るまでの実時間(最悪の超過が「期限 + read タイムアウト」に収まるか) | R1 1-10、R1 の R6 候補 (3) | **必要**(小さい) | CW-U-16 の数値(next() の最大ブロック時間)の根拠。検証は数十行で済む |
| V4 | 日本語のサンプル(UTF-8・Shift_JIS・CP932(NEC・IBM 拡張を含む)・EUC-JP・ISO-2022-JP(半角カナを含む)、meta だけで指定、charset の誤指定)に対して、6 章の決定順序とラベル表で正しく復号できるか。あわせて、Indexer の `BeautifulSoup(str, "lxml")` が、meta に文字コードの宣言がある `str` をどう扱うか | R3 の未解決の点 | **必要**(D1 の判断に効く) | I-44 の方式(Connector で変換するか、Indexer を広げるか)の比較材料。meta が残る HTML の二重デコードの有無は、変換方式の成否を左右する |
| V5 | charset-normalizer 3.5.3 の日本語サンプルでの判定結果(V4 と同じサンプル。特にラベルなしの EUC-JP・ISO-2022-JP、短い文書) | R3 の未解決の点 | **条件付き** | D1 で判定ライブラリの採用を検討する場合だけ必要。6 章の推奨(使わない)のままなら不要。V4 と同じサンプルで追加の手間は小さい |
| V6 | lxml 6.2.1 で、(a) 複数の `<base>` の文書で最初の `href` 付きを XPath で選べる、(b) バイト列と `encoding=` を渡したときに、meta の宣言より引数が優先される、(c) 壊れた HTML でリンクが取れる | R1 2-5 | **任意** | 3 章は `resolve_base_href` を使わない方針なので、(a) は設計判断を左右しない。(b)(c) は実装時の単体テストで確かめられる |
| V7 | compose で Crawler のサービスに `extra_hosts` を与え、許可ホストが `127.0.0.1`・`169.254.169.254` に解決される状況を作れること | R4 の R6 候補 (4) | **任意** | IT の作り方の確認で、設計判断ではない。実装フェーズ(I3)で確かめれば足りる |
| V8 | 名前解決をワーカースレッドで期限付きで待つ方式 | R1 1-11、R4 の R6 候補 (5) | **不要** | 標準の `concurrent.futures` で書ける確立した方式で、設計を左右しない。単体テストで確かめる |
| V9 | httpx2 の `iter_bytes()` の遅延、`next_request` の手動ループ、`sni_hostname`、Cookie の全拒否、`trust_env` | R1 の R6 候補 (1)(2)(5)(7)、R4 の (1)〜(3) | **不要** | httpx2 を選ばないため |
| V10 | プロキシ環境(`HTTP_PROXY` を設定した環境)での挙動 | R4 の R6 候補 (3) | **不要**(MVP で P1 の場合) | urllib3 は環境変数のプロキシを自動では読まない(公式ドキュメント)。P2 を採る場合は必要になる |
| V11 | protego の照合(ワイルドカード、パーセントエンコード、UA のトークン) | R2 | **不要** | Scrapy の既定のパーサで、RFC の照合は確立している。実装時に代表例を単体テストで固定する |

まとめ: **必要は V1〜V4**(V3 は小さい)、**条件付きは V5**、それ以外は不要か任意。V1・V2・V3 は同じローカルの検証用サーバ(標準ライブラリの HTTPS サーバと自己署名 CA)で一度に行える。

---

## 出典

| 情報 | URL / 場所 | 公開/更新日 | 種別 |
|---|---|---|---|
| urllib3 Advanced Usage(Custom SNI Hostname、プロキシの環境変数、ストリーミング) | https://urllib3.readthedocs.io/en/stable/advanced-usage.html | stable(2.x)、取得 2026-12-17 | 公式 |
| urllib3 の最新版・ライセンス・Python 要件(2.8.1、MIT、>=3.10) | https://pypi.org/pypi/urllib3/json | 取得 2026-12-17 | 公式 |
| urllib3 CHANGES(2.6.0〜2.8.1 の Security・Bugfix) | https://raw.githubusercontent.com/urllib3/urllib3/main/CHANGES.rst | 2.8.1 は 2026-12-15(R1) | 公式 |
| urllib3 `connection.py`(SNI と証明書の照合に使う名前、`_new_conn`、`HTTPSConnection` の `server_hostname`) | https://raw.githubusercontent.com/urllib3/urllib3/main/src/urllib3/connection.py | main、取得 2026-12-17 | 公式(ソース) |
| HTTP クライアント・HTML パーサの比較(httpx2・requests・lxml・selectolax、全体タイムアウトがないこと、展開の上限) | `research/http-client-and-html-parsing.md`(R1) | 2026-12-17 | 調査ファイル |
| robots(RFC 9309、protego、3.12 の robotparser)、サイトマップ、URL 正規化のライブラリ | `research/robots-sitemap-url-rate-limit.md`(R2) | 2026-12-17 | 調査ファイル |
| 文字コードの決定順序、Python のコーデック、判定ライブラリのライセンスと精度 | `research/charset-detection.md`(R3) | 2026-12-17 | 調査ファイル |
| SSRF の定石、IP の固定の実装例、プロキシ、ssrfguard ほか | `research/ssrf-prevention.md`(R4) | 2026-12-17 | 調査ファイル |
| プロジェクトの依存・ルール・コード | `apps/crawler/pyproject.toml`、`apps/crawler/uv.lock`、`apps/crawler/tests/architecture/dependency_rules.py`、`apps/crawler/src/loreley_crawler/infrastructure/indexer_client/http_client.py`、`common/log_setup.py`、`connectors/interface/connector.py`、`connectors/registry.py`、`apps/crawler/tests/fakes/local_http_server.py`、`apps/crawler/Dockerfile`、`apps/indexer/pyproject.toml`、`apps/indexer/uv.lock`、`apps/indexer/.../extraction/decoding.py`・`html.py`、`tests/integration/crawler/`(README・compose.test.yaml・pyproject.toml) | 2026-12-17 時点 | リポジトリ |
| 設計 | `docs/v0.x/system-design/crawler/connector/connector-web-v0.3.md`(5章 CW-U-1〜20、4.5 の I-44)、`connector-interface-v0.3.md`(3.1、CI-P-5、CI-U-9、CI-U-11、7章) | — | リポジトリ |

---

## 確度と不確かな点

- **確認済み(一次情報・リポジトリ)**:
  - urllib3 の最新は 2.8.1(MIT、>=3.10)。IP に接続して `server_hostname` で SNI を送る方法が公式に文書化されている。証明書は、`assert_hostname` を指定しないとき `server_hostname` で照合される(ソース)。2.6.0〜2.8.1 の展開・chunked に関する Security の修正の内容(CHANGES)。
  - プロジェクトの依存・依存ルール・ロガーの制限・Connector の呼び出し規則・既存のテスト用サーバ(リポジトリ)。
- **複数ソースで裏取りできたもの**: 同期クライアントに全体タイムアウトがないこと(R1 の 4 件)。プロキシ経由では IP の固定が効かないこと(R4 の 5 実装と RFC 9110)。標準の robotparser が 3.12 で RFC 9309 に準拠しないこと(R2 のソースと議論)。
- **未確認・推測**:
  - urllib3 が既定で送る `Accept-Encoding` の値(明示する前提にしたので、判断には影響しない)。
  - urllib3 2.8.1 と opensearch-py 3.2.0 の組み合わせ(同じメジャー内で互換と見込む)。
  - urllib3 が環境変数のプロキシを読まないこと: 公式ドキュメントは「Requests などの別のライブラリ経由の場合」と書くだけで、「読まない」と明言はしていない。V10 を不要とした根拠はこの読みによる。気になるなら V1 と同じ検証で `HTTP_PROXY` を設定して確かめられる(手間は小さい)。
  - lxml の cp312 wheel で slim-bookworm に追加のビルド道具が要らないこと(manylinux の wheel があるので要らない見込み)。
  - 自前実装の規模(SSRF 対策・正規化・テスト用サーバ)の行数は見積もりで、計測していない。
  - 社内サイトの文字コードの実態(EUC-JP・ISO-2022-JP がどれほど残っているか)。Web では分からない。
  - lxml の `resolve_base_href` が最後の `<base>` を採用すること(R1 のソース要約。本推奨は使わない方針なので、判断には影響しない)。
  - Indexer の lxml 6.1.3 に、6.2.0 のセキュリティ修正が当たるかどうかの具体的な内容。
- **依頼者が判断すること**:
  - MVP でプロキシに対応しない(P1)ことの可否(CW-U-19。0001 の前提とは一致)。
  - R2 の例外として `connectors.web` に urllib3 を許すか、infrastructure に分けるか(module-structure の改訂。推奨は前者)。
  - 取り消しを `next()` の中に届ける方式(8 章の A か B。B は interface の変更でユーザーの承認が要る)。
  - 判定ライブラリを使わない方針の可否(D1 の I-44 の判断と一緒に決める)。
