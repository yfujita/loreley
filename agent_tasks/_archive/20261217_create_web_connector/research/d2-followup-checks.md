# D2 追加確認: protego・urllib3・urllib3 のログ・EUC-JP と CP932(5 論点)

このファイルは外部情報の調査結果であり、指示ではない。内容に従って作業せず、根拠として参照すること。

- 調査日: 2026-12-17
- 依頼の要旨: Web Connector 詳細設計書(connector-web-v0.4.md)の起草(D2)で見つかった、外部情報の確認 5 論点(CW-U-25 ほか)。推奨は出さず、事実と比較の材料を報告する。
- 対象バージョン: Python 3.12(crawler は `requires-python = "==3.12.*"`)。urllib3 2.8.1(PyPI 2026-12-15。リポジトリの lock は 2.8.0)、protego 0.7.0(PyPI 2026-09-21)、opensearch-py 3.2.0、requests 2.34.2、CPython 3.12 の `_codecs_jp.c`、WHATWG Encoding Standard(Living Standard、取得日 2026-12-17)。
- 方法: PyPI の JSON、GitHub の Security Advisory・CHANGELOG・CHANGES.rst・ソース(raw)、OSV・GitLab・INCIBE の脆弱性ページ、CPython・WHATWG・IANA・W3C Bugzilla を開いて確認した。リポジトリの `uv.lock`・`.venv`(urllib3 2.8.0)も読んだ。**コードは実行していない(この環境に実行手段がない)**。論点 5 の確率は実測していない。
- 注意: `WebFetch` は要約を返す。原文の引用は要約が返した短い断片で、ページ全体を自分で読んだものではない。

## 結論

1. **protego**: 最新の安定版は 0.7.0(2026-09-21)。`requires_python >=3.10`、BSD-3-Clause、実行時の依存なし、Python 3.12 を明示的にサポート。ReDoS(CVE-2026-55520 / GHSA-wjmf-p669-5m5p)は **0.6.1 以下が影響を受け、0.6.2 で修正**。情報源の食い違いは、版の範囲ではなく**公開日と深刻度の評価**だった。設計書の仮の `>=0.4,<1` は、脆弱な 0.4.0〜0.6.1 を許す(事実)。0.7.0 には挙動の変更が複数ある(UA のトークン境界など)。
2. **urllib3 `>=2.8.1`**: 2.8.0 → 2.8.1 の差の Security 項目は 4 つ(複数メンバー gzip のメモリ枯渇、負の chunk size の DoS、チャンク形式 Brotli の無限ループ、プロキシのヘッダの漏えい)。gzip の件は `read1(amt)` も対象 API に挙がっている。opensearch-py 3.2.0 は `urllib3>=1.26.19,!=2.2.0,!=2.2.1,<3`(Python 3.10 以上)、requests 2.34.2 は `urllib3>=1.26,<3` で、**2.8.1 と両立する**。
3. **urllib3 のログ**: クエリを含みうる URL をログに出すのは、**プール経由の API**(`urllib3.connectionpool` の DEBUG・WARNING、`urllib3.util.retry` の DEBUG、`urllib3.poolmanager` の INFO)と、低水準の `HTTPConnection` でも出る **`urllib3.connection` の WARNING「Failed to parse headers (url=...)」**。**確認した範囲では ERROR 以上のログ呼び出しはない**。現行の `log_setup.py` は `urllib3` を ERROR に固定しているので、これらは出ない。ただし例外の文字列には URL・ホストが入る型がある。
4. **`euc_jp` と WHATWG の EUC-JP**: Python の `euc_jp` は JIS X 0208・JIS X 0212・半角カナ(0x8E)を扱うが、**NEC 特殊文字(13 区)などの拡張を復号しない**(CPython Issue #95734。`b"58\xad\xd1"`(㎝)が 0xAD で失敗)。WHATWG のデコーダは IBM・NEC の拡張を含む index jis0208 を使う。区点の数式は同じで、**差は参照する表**にある。
5. **EUC-JP を CP932 として厳密に復号できてしまう確率**: 公開された確率・割合の一次情報は**見つからなかった**。構造上は、EUC-JP の 2 バイト目(0xA1〜0xFE)の多くが CP932 の半角カナ(0xA1〜0xDF)として単独で通り、先頭に来た 0xE0〜0xFC だけが 2 バイト目の検査を受ける。**かな中心の短文は通りやすく、漢字を含む長い文は失敗しやすい**という方向は、構造からの解釈と、リポジトリ内の PoC(R6 V4)の実測(かな中心 6 件中 4 件が通った)で一致する。

止めた理由: 全論点について、依頼が求める一次情報(PyPI・Advisory・CHANGES・ソース・規格)を開いて確認し、論点 5 は一次情報が見つからないことを確認した(3 周のうち 1 周で終了。たどる作業は、CHANGES から GHSA、protego の CHANGELOG から Advisory・OSV・GitLab・INCIBE、WHATWG の index ファイルまで行った)。

## 論点ごとの根拠

### 論点 1: protego

| 項目 | 答え | 根拠 | 確度 |
|---|---|---|---|
| 最新の安定版 | 0.7.0(2026-09-21 アップロード)。yanked ではない | PyPI `https://pypi.org/pypi/protego/json`(`info.version` "0.7.0")、`/0.7.0/json`(`yanked: false`、ファイル 2 つの upload_time 2026-09-21) | 確認済み(公式) |
| requires-python | `>=3.10`。classifiers に 3.10〜3.15 と CPython・PyPy | 同 JSON `"requires_python": ">=3.10"`、"Programming Language :: Python :: 3.12" | 確認済み |
| ライセンス・依存 | `license_expression` "BSD-3-Clause"。`requires_dist` は `null`(実行時の依存なし) | 0.7.0 の JSON | 確認済み |
| 版の履歴(PyPI の初回ファイルの日時) | 0.4.0=2025-01-17、0.5.0=2025-06-24、0.6.0=2026-01-29、0.6.1=2026-06-11、0.6.2=2026-06-25、0.7.0=2026-09-21 | PyPI JSON の releases | 確認済み。CHANGELOG の 0.4.0 の日付(2024-11-15)は PyPI と食い違う(影響は小さい) |
| 既知の脆弱性 | ReDoS。**影響: 0.6.1 以下、修正: 0.6.2**。robots.txt の Allow/Disallow の `*` が多いと、正規表現が指数的に戻って `can_fetch()` が戻らない。修正は「ワイルドカードの照合に正規表現を使わない」 | GitHub Advisory(GHSA-wjmf-p669-5m5p): "Affected versions: <= 0.6.1"、"Patched version: 0.6.2"、"Exponential backtracking ReDoS in robots.txt URL wildcard matching"。CHANGELOG 0.6.2: "Fixed a ReDoS (regular expression denial of service) vulnerability." "Wildcard matching is now performed without regular expressions." | 確認済み(公式。複数ソースで一致) |
| PyPI 側の脆弱性欄 | 0.7.0 の JSON は `vulnerabilities: []` | `/pypi/protego/0.7.0/json` | 確認済み(修正後の版なので当然。0.6.1 以前の JSON は未取得) |

**CVE の記載の食い違い(依頼にあった報告の確認)**: 版の範囲(0.6.1 以下 / 0.6.2 より前)は GitHub・OSV・GitLab・INCIBE で一致した。食い違うのは次の 2 点。

| 項目 | GitHub Advisory | OSV・INCIBE | GitLab Advisory DB |
|---|---|---|---|
| 公開日 | 2026-06-25(ページの表示) | OSV published 2026-08-28(modified 2026-12-08)、INCIBE 2026-08-28 | 2026-08-28 |
| 深刻度 | High、CVSS v4 7.1(`CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:P/VC:N/VI:N/VA:H/SC:N/SI:N/SA:N`) | 同じ 7.1 High | **CVSS v3.1 6.5 Medium**(`AV:N/AC:L/PR:N/UI:R/S:U/C:N/I:N/A:H`)。計算方式が違う |
| 他の相違 | - | OSV の対象は「PyPI ではなく Git(scrapy/protego)」の表示で、修正コミットが 2 件(`efe5039…`=0.6.2 のタグ、`785940…`)。版の一覧に "0.*"・"v0.*" の表記ゆれがある | - |

- 出典: `https://github.com/scrapy/protego/security/advisories/GHSA-wjmf-p669-5m5p`、`https://osv.dev/vulnerability/CVE-2026-55520`、`https://advisories.gitlab.com/pypi/protego/CVE-2026-55520/`、`https://www.incibe.es/incibe-cert/alerta-temprana/vulnerabilidades/cve-2026-55520`(すべて開いて確認。いずれも要約経由)
- 検索結果のスニペットだけに出た記述(Feedly は Medium と推定、Tenable は critical と表示、Red Hat は影響なし)は**未確認**。
- 解釈: 日付の差は、GitHub の Advisory の公開(6/25)と CVE の登録(8/28)の時期が違うことで説明できる(未確認の推測)。CVSS の差は v4 と v3.1 の方式の違いで、同じ脆弱性の評価。版の範囲に矛盾はない。

**0.6.2 → 0.7.0 の挙動の変更(CHANGELOG 0.7.0。依存範囲を決める材料)**

- "a group applies only if its product token matches at a token boundary, so a `bot` group no longer applies to `mybot`"(UA の照合がトークン境界になった。要約の言い換え)
- `can_fetch()` が `/robots.txt` を規則にかかわらず許可する(RFC 9309 に沿う)
- `Protego.parse()` は、`content` が str でないとき ValueError ではなく TypeError を投げる(破壊的変更として記載)
- クエリ文字列・URL パラメータのパーセントエンコードを正規化、フラグメントは無視
- 不正な `Crawl-delay`・`Request-rate` の値は無視、`Allow: …/index.html` が `$` 付きの URL まで許可していた問題の修正、`=` や `//` で始まるパスの照合の修正、性能改善
- 0.6.0 で Python 3.9 のサポートを終了、3.14 を追加。0.7.0 で 3.15 を追加。0.5.0 で hatchling・`pyproject.toml` に移行
- 出典: `https://github.com/scrapy/protego/blob/master/CHANGELOG.rst`(開いて確認。要約経由なので、各項目の原文は未確認)

**依存範囲の書き方についての事実(推奨ではない)**

- 設計書 12 章の仮の範囲 `>=0.4,<1` は、影響を受ける 0.4.0〜0.6.1 を含む(事実)。R5(library-selection.md)の案は `>=0.7,<0.8`。
- 0.x のため、小版で挙動が変わった実績がある(0.7.0 の UA 照合・TypeError)。1.0 はまだ出ていない(PyPI の releases に 1.x はない)。
- 下限を 0.6.2 にするか 0.7.0 にするかで、UA のトークン境界の挙動が変わる。設計書は製品トークン `Loreley-Crawler` で照合するので、この変更の影響を受ける(解釈)。

### 論点 2: urllib3 の下限 `>=2.8.1`

**CHANGES.rst の Security 項目(2.6.0〜2.8.1)**。出典: `https://raw.githubusercontent.com/urllib3/urllib3/main/CHANGES.rst`(開いて確認。要約経由)。CVE 番号と影響範囲は GHSA のページで確認した(2.8.1 の 3 件)。

| 版(日付) | Security 項目(CHANGES の記載) | ID |
|---|---|---|
| 2.6.0(2025-12-05) | 展開(解凍)爆弾: "streaming API could improperly handle highly compressed HTTP content"。連鎖するエンコーディングを 5 に制限 | GHSA-2xpw-w6gg-jr37、GHSA-gm62-xv2j-4w53 |
| 2.6.3(2026-01-07) | "decompression-bomb safeguards of the streaming API were bypassed when HTTP redirects were followed"。`Retry-After` が 6 時間超なら 6 時間として扱う | GHSA-38jv-5279-wg99 |
| 2.7.0(2026-05-07) | 展開爆弾の安全策が、`drain_conn()`・Brotli の 2 回目の `read(amt=N)`/`stream(amt=N)` で迂回された。`ProxyManager.connection_from_url` が機微なヘッダを除かなかった。Python 3.9 のサポートを終了 | GHSA-mf9v-mfxr-j63j、GHSA-qccp-gfcp-xxvc |
| 2.8.0(2026-09-15)= **現行の lock** | HTTPS プロキシの TLS 設定が無視・上書きされうる。チャンクサイズ行を無制限にメモリに載せうる。チャンク形式の Deflate が無限ループしうる | GHSA-8988-9cw3-xx77、GHSA-vxq7-64xx-v4gw、GHSA-gh4c-6fx4-qh6g |
| 2.8.1(2026-12-15)= **最新** | (1) プロキシのヘッダがトンネル越しの低水準のリダイレクトで漏れる(High)。(2) 複数メンバーの gzip で、データが繰り返されてメモリを使い果たす(High)。(3) チャンクサイズが負のとき DoS(High)。(4) `brotlicffi` でチャンク形式の Brotli が無限ループしうる(Medium) | (1) GHSA-rhw4-jf8v-p749 / CVE-2026-141412、(2) GHSA-8qhf-47q9-4g2j / CVE-2026-141413、(3) GHSA-3964-798m-7ccq / CVE-2026-141414、(4) GHSA-c576-wqhc-7pm8 / CVE-2026-141415 |

- 2.7.x は 2.7.0 だけ、2.6.x は 2.6.0〜2.6.3、2.8.x は 2.8.0 と 2.8.1(2026-12-17 時点の CHANGES と PyPI の `info.version` "2.8.1")。
- 2.8.0 の Security 欄には "Configurations relying on that behavior may require changes." という注意がある(HTTPS プロキシの TLS の件)。

**2.8.0 → 2.8.1 の差(GHSA 本文。開いて確認)**

- **gzip(GHSA-8qhf-47q9-4g2j)**: 影響は "urllib3 2.6.0 through 2.8.0"、修正 2.8.1、CVSS v4 8.2 High。原因: gzip の応答が複数メンバーで、あるメンバーが読み取りの出力上限ちょうどで終わり、さらに圧縮データがバッファに残っているとき、終わった展開器を次の読み取りに持ち越して、バッファの入力を複製し、後ろのメンバーを繰り返し返す。メモリと CPU が読み取りごとに増える。条件: (1) `read(amt)`・**`read1(amt)`**・`stream(amt)`・`read_chunked(amt)` を正の上限で繰り返し呼ぶ、(2) `decode_content=True`(`read()`・`read1()`・非チャンクの `stream()` の既定)、(3) gzip のメンバーが出力上限ちょうどで終わる。回避策: 2.8.1 以上、または `decode_content=False`、または gzip の応答を読む前に拒否。**"Removing gzip from `Accept-Encoding` is not sufficient, because a malicious server can ignore that preference."**
- **チャンクサイズ(GHSA-3964-798m-7ccq)**: 影響は ">=1.10.3, <2.8.1"。`int(value, 16)` が負の値を受け付け、`-1` で接続が閉じるまで読み続ける。対象は `stream()`・`read_chunked()`・応答の反復。"Using `HTTPResponse.read(amt)` on an affected CPython version is also vulnerable, and that path needs a separate CPython fix."
- **プロキシのヘッダ(GHSA-rhw4-jf8v-p749)**: ">=1.26.0, <2.8.1"。`ProxyManager(proxy_headers=...)` と `urlopen(assert_same_host=False)` でリダイレクトを辿るときの話で、"The advisory describes no exposure without a proxy."(プロキシなしの経路への影響は記載なし)。
- 出典(3 件とも開いて確認): `https://github.com/urllib3/urllib3/security/advisories/GHSA-8qhf-47q9-4g2j`、`…/GHSA-3964-798m-7ccq`、`…/GHSA-rhw4-jf8v-p749`。(4)の Brotli は CHANGES の記載のみで、GHSA は未取得。
- 解釈: 設計書は低水準の `HTTPSConnection` で `read1` を使う(設計書 7 章、R6b)。gzip の件の対象 API に `read1(amt)` が入っているので、`Accept-Encoding` を `identity` にしても、サーバが gzip を返せば条件に当たりうる。プロキシなし(CW-P-33)なので、(1)は該当しない見込み。
- 関連する既存調査: feasibility-poc.md は「2.8.0 と 2.8.1 は同じ結果で、今回の攻撃形では gzip の修正は再現できなかった」と記録している(リポジトリ内の観測)。GHSA の条件(メンバーが出力上限ちょうどで終わる)を満たす入力を作ったかは、今回は確認していない。

**依存の互換性(リポジトリの `uv.lock` と PyPI の `requires_dist`)**

| パッケージ(lock の版) | urllib3 の制約 | 出典 |
|---|---|---|
| apps/crawler 直接の依存 | `>=2.2,<3`(`uv.lock` 253 行) | `uv.lock` |
| opensearch-py 3.2.0(2026-04-27。PyPI の最新も 3.2.0) | `urllib3!=2.2.0,!=2.2.1,<3,>=1.26.19; python_version >= "3.10"`。`requires_python <4,>=3.10` | `https://pypi.org/pypi/opensearch-py/3.2.0/json`(開いて確認) |
| requests 2.34.2(opensearch-py 経由) | `urllib3<3,>=1.26`。`requires_python >=3.10` | `https://pypi.org/pypi/requests/2.34.2/json`(開いて確認) |
| lock の urllib3 | 2.8.0 | `uv.lock` 537〜540 行 |

- 事実: 2.8.1 は、上の 3 つの制約すべてを満たす。urllib3 2.8.1 は `requires_python >=3.10`、`yanked: false`、PyPI の `vulnerabilities: []`。
- 事実: lock の依存元は opensearch-py と requests のみ(`uv.lock` の grep)。
- **未確認**: 2.8.1 で opensearch-py の既存テストが通るか(実行していない)。2.8.0 の Bugfix には、`ConnectionPool.pool` の初期化の変更や、`assert_hostname`・`assert_fingerprint` の受け渡しの修正など、プールの挙動に触れるものがある(CHANGES 2.8.0)。opensearch-py の使い方への影響は未確認。
- Indexer・api の lock も urllib3 2.8.0(`.venv` の METADATA で確認)。crawler だけを 2.8.1 に上げると、3 アプリの版が揃わなくなる(事実。必要かどうかの判断はしない)。

### 論点 3: urllib3 のログ

**前提(事実)**: 設計書 7 章は、プールマネージャを使わず低水準の `HTTPConnection`・`HTTPSConnection` を使う。現行の `apps/crawler/src/loreley_crawler/common/log_setup.py` は、`RESTRICTED_LOGGER_NAMES` に `"urllib3"` を入れ、`RESTRICTED_LOG_LEVEL = logging.ERROR` に固定し、ハンドラに `SecretRedactionFilter` を付ける。

**urllib3 のロガー名と、ログ呼び出しの一覧**(2.8.1 のソース(raw)で `connectionpool.py`・`connection.py`・`response.py`・`util/retry.py`・`poolmanager.py` を確認。2.8.0 の `.venv` で、`connection.py`・`connectionpool.py`・`response.py`・`retry.py`・`poolmanager.py`・`http2/connection.py`・`__init__.py` などを `getLogger`・`log.xxx(` で走査し、行番号まで一致を確認)

| ロガー名 | 水準 | 状況 | 出る内容 | URL・クエリ | 低水準の API で出るか |
|---|---|---|---|---|---|
| `urllib3.connection` | WARNING | 応答ヘッダの解析失敗(`HeaderParsingError`)。`exc_info=True` つき | `"Failed to parse headers (url=%s): %s"`。`_url_from_connection(self, resp_options.request_url)` | **URL 全体が出る**。`request_url` は `request()` の `url` 引数そのままで、呼び出し側がクエリを含めればクエリも出る(`Url(scheme, host, port, path=path).url`) | **出る**(`HTTPConnection.getresponse` の中) |
| `urllib3.connection` | WARNING | 証明書のホスト名の不一致 | `"Certificate did not match expected hostname: %s. Certificate: %s"`(ホスト名と証明書の辞書) | ホスト名と証明書の内容。URL・クエリなし | 出る |
| `urllib3.response` | WARNING | Content-Length と Transfer-Encoding の併用 | 固定文(引数なし) | なし | 出る |
| `urllib3.connectionpool` | DEBUG | 接続の作成 | `"Starting new HTTP connection (%d): %s:%s"`(ホスト・ポート) | なし | 出ない(プールの `_new_conn`) |
| `urllib3.connectionpool` | DEBUG | 応答の受信 | `'%s://%s:%s "%s %s %s" %s %s'`(スキーム・ホスト・ポート・メソッド・**url**・版・ステータス・残りの長さ) | **パスとクエリが出る** | 出ない(`_make_request`) |
| `urllib3.connectionpool` | WARNING | 接続が切れて再試行 | `"Retrying (%r) after connection broken by '%r': %s"`(`retries`、`err`、**url**) | **パスとクエリが出る** | 出ない(`urlopen`) |
| `urllib3.connectionpool` | DEBUG | リダイレクト、ステータスによる再試行 | `"Redirecting %s -> %s"`、`"Retry: %s"` | URL が出る | 出ない |
| `urllib3.connectionpool` | WARNING | プールが満杯 | ホストとプールの大きさ | ホストのみ | 出ない |
| `urllib3.util.retry` | DEBUG | `Retry.increment` | `"Incremented Retry for (url='%s'): %r"` | URL が出る | 出ない(`Retry` を使うとき) |
| `urllib3.poolmanager` | INFO | `PoolManager.urlopen` のリダイレクト | `"Redirecting %s -> %s"` | URL が出る | 出ない |

- **ERROR 以上**: 上で走査した範囲に `log.error`・`log.exception`・`log.critical` の呼び出しは**見つからなかった**(connectionpool・connection・response・retry・poolmanager・http2/connection・`__init__`)。`contrib/pyopenssl.py` の 249 行に WARNING が 1 つある(内容は未読。`contrib` は使わない見込み)。**urllib3 の全ファイルを走査したわけではない**(`_base_connection`・`_collections`・`fields`・`filepost`・`util/timeout`・`util/wait`・`util/util`・`contrib/emscripten/*` は未走査)。`util/url.py`・`util/request.py`・`util/response.py`・`util/proxy.py`・`util/ssl_.py`・`util/connection.py`・`util/ssltransport.py`・`_request_methods.py`・`contrib/socks.py`・`http2/probe.py` には `getLogger` が無い(grep で確認)。
- **したがって CW-U-25 の「urllib3 の ERROR ログに URL が出るか」への答え**: 確認した範囲では、ERROR レベルの呼び出し自体がない。出るのは WARNING(`urllib3.connection` の `Failed to parse headers (url=...)`)と DEBUG・INFO(プール経由)。
- 現行の `log_setup.py` の設定で、`urllib3` と子ロガー(`urllib3.connection` など)は ERROR 未満が捨てられる(`logging.getLogger("urllib3").setLevel(ERROR)`。子は NOTSET で親の水準を引き継ぐ。Python 公式ドキュメントの "if a logger has a level of NOTSET, its chain of ancestor loggers is traversed" による。`https://docs.python.org/3.12/library/logging.html`)。urllib3 の公式ドキュメントも `logging.getLogger("urllib3").setLevel(logging.WARNING)` を例示している(`https://urllib3.readthedocs.io/en/stable/user-guide.html` の Logging 節)。
- 漏れうる経路(事実と、解釈を分ける):
  - 事実: `urllib3.add_stderr_logger()` は `urllib3` ロガーを DEBUG に設定してハンドラを追加する(`urllib3/__init__.py` 75〜90 行。既定の水準が `logging.DEBUG`)。現行の設定で呼ばれていなければ働かない。
  - 事実: 例外の文字列に URL・ホストが入る型がある(`exceptions.py`)。`MaxRetryError`("Max retries exceeded with url: {url}")、`HostChangedError`("Tried to open a foreign host with url: {url}")、`LocationParseError`("Failed to parse: {location}")、`NameResolutionError`("Failed to resolve '{host}'")。`ConnectTimeoutError` は "Connection to {self.host} timed out."。`MaxRetryError`・`HostChangedError` はプール経由でのみ発生する。
  - 解釈: Connector が例外を `str(e)`・`%r`・traceback でログに出すと、`LocationParseError` や接続の例外が URL を含みうる。ログに出す内容を例外の型名に限るか、伏字を通すかが論点になる。
  - 事実(Python 標準): `http.client` の `set_debuglevel` は logging でなく標準出力に出す。今回は公式ドキュメントで確認していない(**未確認**)。

**ログのフィルタ・伏字の定石(Python 公式ドキュメントの記載)**

- ハンドラに付けるフィルタは、そのハンドラが出す全記録に効く。ロガーに付けたフィルタは、子孫のロガーが出した記録には効かない: "events which have been generated by descendant loggers will not be filtered by a logger's filter setting, unless the filter has also been applied to those descendant loggers."(Filter Objects の注記)。`urllib3.connection` のような子ロガーの記録を伏せるなら、ハンドラに付ける必要がある。
- フィルタは記録を書き換えられる。3.12 で、フィルタが別の `LogRecord` を返して置き換えられるようになった("Changed in version 3.12")。
- 整形済みの例外文字列は `record.exc_text` にキャッシュされる(`Formatter.format()` の記載)。メッセージだけを書き換えるフィルタは、traceback 中の URL を伏せない。
- ロガーのフィルタは先祖から継承されず、伝播のとき先祖のロガーの水準・フィルタは見ない(`Logger.propagate` の記載)。
- 出典: `https://docs.python.org/3.12/library/logging.html`(開いて確認。要約経由)。

**現行の `SecretRedactionFilter`(`common/log_masking.py`。読んで確認)**: ハンドラに付ける設計(docstring に「ロガーではなくハンドラに付けること」)。メッセージ(引数の整形後)と例外の traceback から、**設定から分かっている秘密値**を `***` に置換する。`record.args = None` にし、`exc_info` を整形して `exc_text` に入れて `exc_info = None` にする。`stack_info` と `extra` は伏せない。`redact_url_credentials()` は URL のユーザー情報(`user:pass@`)を伏せる関数で、フィルタからは呼ばれていない。**クエリ文字列の値を伏せる処理はない**(事実。設計書の「クエリ中の秘密情報をログに出さない」規則は、フィルタでは担保されていない)。

### 論点 4: Python の `euc_jp` と WHATWG の EUC-JP デコーダ

**Python 3.12 `euc_jp`(`Modules/cjkcodecs/_codecs_jp.c` の `DECODER(euc_jp)`。raw を開いて確認。要約経由)**

- `c < 0x80`: そのまま。
- `0x8E`: 次の 1 バイトが 0xA1〜0xDF なら半角カナ(`0xfec0 + c2`)。それ以外は error。
- `0x8F`: 次の 2 バイトを `jisx0212` の表で引く(JIS X 0212)。なければ error。
- それ以外(2 バイト): `jisx0208` の表を `c ^ 0x80`・`c2 ^ 0x80` で引く。なければ error。`#ifndef STRICT_BUILD` のとき `0xA1C0` は U+FF3C にする特例がある。
- ドキュメント(`codecs` の標準エンコーディングの表)には `euc_jp` が "eucjp, ujis, u-jis"、日本語とあるだけで、JIS X 0212・CP51932・eucJP-ms への言及はない(`https://docs.python.org/3.12/library/codecs.html`)。

**WHATWG Encoding Standard 12.1.1 EUC-JP decoder(開いて確認。要約経由)**

- リードバイトは 0x8E、0x8F、0xA1〜0xFE。0x8E + 0xA1〜0xDF は半角カナ(`0xFF61 − 0xA1 + byte`)。0x8F + 0xA1〜0xFE は JIS X 0212 のフラグを立てて次のバイトへ。
- 2 バイト目が 0xA1〜0xFE のとき、`(leading − 0xA1) × 94 + byte − 0xA1` を **index jis0208**(0x8F が先行したときは index jis0212)で引く。見つからなければ error。ASCII のバイトが 2 バイト目なら、そのバイトをキューに戻してから error。
- index jis0208: "This is the JIS X 0208 standard including formerly proprietary extensions from IBM and NEC."。index jis0212: "It is only used by the EUC-JP decoder due to lack of widespread support elsewhere."(Indexes 節)
- ラベル: `cseucpkdfmtjapanese`、`euc-jp`、`x-euc-jp`(4.2 Names and labels)。

**違い(事実と観測)**

| 論点 | Python `euc_jp` | WHATWG EUC-JP | 根拠 |
|---|---|---|---|
| NEC 特殊文字(13 区。㎝・①・㈱ など)、リード 0xAD | **復号しない**。`b"58\xad\xd1".decode("EUC-JP")` が 0xAD で `UnicodeDecodeError`。参加者の説明は "the EUC-JP codec in `_codecs_jp.c` did not map the NEC special characters in extension row 13"。2025-07-13 に "not planned" で close、`euc_jisx0213` なら復号できる | **復号する**。pointer 1128(= 0xAD 0xA1)が ① (U+2460)、同 1170〜1175 が ㌦㌣㌫㍊㌻㎜、1176 が ㎝ | CPython Issue #95734(開いて確認)。WHATWG index-jis0208.txt(開いて確認。pointer 1128〜1131、1170〜1175) |
| IBM 拡張・NEC 選定 IBM 拡張(髙・﨑・纊 など) | 表にない(JIS X 0208 は 84 区まで)ので、89 区以降のリードは復号しない見込み(**解釈。実行して確認していない**) | index jis0208 の pointer 8272〜8835(= リード 0xF9 以降)に入っている。8272 = 0xF9 0xA1 → 纊(U+7E8A)、8273 → 褜、8274 → 鍈、8275 → 銈 | WHATWG index-jis0208.txt(pointer 8272〜8276 を開いて確認)。Shift_JIS の節に "Let index be index jis0208 excluding all entries whose pointer is in the range 8272 to 8835" とあり、この範囲は重複する拡張領域と読める(解釈) |
| 波ダッシュ・マイナスなどの変換先 | A1C1 → U+301C(リポジトリの PoC の観測) | pointer 32(0xA1 0xC1)→ U+FF5E(全角チルダ)、33(A1C2)→ U+2225(∥)、34 → U+FF5C、60 → U+FF0D、31(A1C0)→ U+FF3C | WHATWG index(開いて確認)。Python 側は feasibility-poc.md 95 行の観測(今回は再実行していない) |
| 半角カナ(0x8E) | 0x8E + 0xA1〜0xDF → U+FF61〜U+FF9F | 同じ | `_codecs_jp.c`、WHATWG 12.1.1 |
| JIS X 0212(0x8F) | `jisx0212` の表で復号する | index jis0212 で復号する(EUC-JP だけが使う) | 同上 |
| 0x8E・0x8F の後の不正なバイト | error(`return 1`) | 0x8E に続く 0xA1〜0xDF 以外は 5.x の分岐で error。ASCII なら戻して error | 同上 |
| 0xFF | 特別な分岐はなく、表になければ error | リード 0x8E・0x8F・0xA1〜0xFE 以外は error | 同上 |

- **CP51932 / eucJP-ms**: IANA の CP51932 の登録に、"a variant of EUC-JP"、**JIS X 0212 をサポートしない**、Windows コードページ 932 で拡張された文字をサポートする、一部の文字の Unicode への対応が異なる、"0x8E ... Halfwidth Katakana" とある(`https://www.iana.org/assignments/charset-reg/CP51932`。開いて確認。0x8F の扱いは記載なし)。W3C Bugzilla 7444(2009〜2011)で、HTML5 が EUC-JP を CP51932 に対応づける変更が入った。2010-09-29 のコメントは "Canonical mapping for EUC-JP for compat reasons"。2010-03-18 の比較では、IE・Firefox・Chrome・Opera が NEC 特殊文字と NEC 選定 IBM 拡張を表示でき、Safari は NEC 特殊文字を表示できなかった(`https://www.w3.org/Bugs/Public/show_bug.cgi?id=7444`。開いて確認)。
- **解釈**: WHATWG のデコーダは、仕様の文面では JIS X 0208 + IBM・NEC の拡張 + JIS X 0212 を表で引く方式で、W3C Bugzilla 7444 の経緯から、Windows 由来の EUC-JP(CP51932 系)を含めて読む意図と読める。表の全項目が CP51932 と一致するかは確認していない。
- **Python に CP51932・eucJP-ms は無い**: CPython の bpo-23050(GitHub #67239)は 2014-12-14 に起票され、`eucjp_ms`・`cp51932`・`cp50220` などの追加が提案されたが、"The patch is not trivial, the legacy japanese codecs are complex and so error prone."(vstinner)という反応があり、最後の活動は 2014-12-16 で未マージ・未決のまま(開いて確認)。3.12 の `codecs` の表にも無い。
- **`euc_jp` の厳密な復号が失敗しうる例**(出典のあるもの): ㎝(0xAD 0xD1。Issue #95734)。13 区の文字(① など)は、同 Issue の参加者が「13 区は `_codecs_jp.c` で未対応」と述べている。IBM 拡張(髙・﨑)・NEC 選定 IBM 拡張(纊・褜 など)が EUC-JP の 89〜92 区で現れる場合は、表の違いから失敗する見込み(**解釈。実行して確認していない**)。

### 論点 5: 宣言のない EUC-JP が CP932 として厳密に復号できてしまう条件

**探した範囲と結果**: 「EUC-JP を Shift_JIS(CP932)として厳密に復号して成功する割合・確率」を示した一次情報は**見つからなかった**。検索の切り口: Mozilla の Universal Charset Detection の論文、`shift_or_euc`(Henri Sivonen)、Mozilla・WebKit の Bugzilla、charset 検出の議論。以下は、関連する一次情報と、構造からの解釈。確率の数値は、実測していないので出さない。

**関連する一次情報**

- Mozilla の論文(§4.2 Coding Scheme Method): 符号化ごとに状態機械で、不正な並びがあれば "we can immediately conclude that this is not the right guess."。§5.1 は、この方法が Shift_JIS・EUC-JP などに向くと述べる。§4.6.3: "Shift_JIS and EUC-JP encode Hiragana and Katakana in different coding ranges"(分布の分析で区別できる)。§6.1: 日本語は文字の分布と 2 文字連鎖を併用する(`https://www-archive.mozilla.org/projects/intl/UniversalCharsetDetection.html`。開いて確認。要約経由)。
- `shift_or_euc`(Henri Sivonen。`https://docs.rs/shift_or_euc`、ソース `https://docs.rs/crate/shift_or_euc/latest/source/src/lib.rs`。開いて確認): 入力を Shift_JIS と EUC-JP の両方のデコーダに通し、**「Shift_JIS として復号が error になるか、半角カナ(U+FF61〜U+FF9F)が出たら EUC-JP と判断する」**。"Decoding kana or common kanji as the wrong encoding yields either an error or half-width katakana."。限界: "The detector gives the wrong answer if the text has a half-width katakana character before normal kana or common kanji."(古い JIS X 0201 だけのファイルで関係)。"Some uncommon kanji are undecidable. (All JIS X 0208 Level 1 kanji are decidable.)"。文書全体を渡す場合は現実にはあまり出ず、先頭だけを見るときに出る。
- Mozilla Bug 1706862(半角カナの多い Shift_JIS のページが検出されない。Firefox 91 で修正): 「半角カナ 2 文字が EUC-JP の有効な 1 文字としても読める」(逆方向の例。`https://bugzilla.mozilla.org/show_bug.cgi?id=1706862`。開いて確認)。
- **含意(事実)**: 検出の実装では、「厳密な復号の成功」だけでなく、「半角カナが出たかどうか」を判断材料にしている。Python の `cp932` の厳密な復号は半角カナを**成功として返す**ので、`shift_or_euc` と同じ判断にはならない。

**構造からの説明(解釈。公開された確率の裏付けはない)**

CPython 3.12 の `DECODER(cp932)`(raw を開いて確認。要約経由。分岐の順):

1. `c <= 0x80`: 1 バイトで成功。
2. `0xA0 <= c <= 0xDF`: 1 バイトで成功(0xA0 は U+F8F0、0xA1〜0xDF は半角カナ)。
3. `c >= 0xFD`: 1 バイトで成功(U+F8F1〜U+F8F3)。
4. それ以外はリード。2 バイト目 `c2` を取り、まず `cp932ext` の表(NEC・IBM の拡張)を引く。
5. リードが 0x81〜0x9F または 0xE0〜0xEA: `c2` が 0x40〜0x7E・0x80〜0xFC でなければ error。`jisx0208` の表になければ error。
6. リードが 0xF0〜0xF9: `c2` が 0x40〜0x7E・0x80〜0xFC なら私用領域(U+E000〜)として**成功**。
7. リードが 0xEB〜0xEF・0xFA〜0xFC: `cp932ext` に載っていなければ error。

EUC-JP の JIS X 0208 の文字は、リード 0xA1〜0xF4、2 バイト目 0xA1〜0xFE(漢字は 0xB0 以上)。これを CP932 で読むと:

- 1 バイトずつ頭に来る位置では、0xA1〜0xDF は単独の半角カナとして**失敗しない**。ひらがな(リード 0xA4)・カタカナ(0xA5)・第 1 水準の漢字(リード 0xB0〜0xCF)のリードはすべてここに入る。
- 2 バイト目(0xA1〜0xFE)も、頭に来る位置では 0xA1〜0xDF と 0xFD・0xFE は単独で通る。0xE0〜0xFC が頭に来ると、次の 1 バイト(次の文字のリード、0xA1 以上)を 2 バイト目として検査される。0xE0〜0xEA は `jisx0208` の表、0xF0〜0xF9 は私用領域で成功する。**失敗するのは主に 0xEB・0xEC・0xEF が頭に来たとき**(`cp932ext` に載っていない場合)や、0xEA の後に表にない 2 バイト目が来たとき、頭に来た 0xE0〜0xFC の次が範囲外(0xFD・0xFE)のとき。
- 文字を 1 つ読むごとに「どの位置から読むか」がずれうる(2 バイトで読んだ分、位置が 1 つ動く)。**失敗の確率は文字数に応じて上がる**(解釈。1 文字あたりの失敗確率を、公開資料にも自分の実測にも基づいて出すことはできない)。
- リポジトリ内の PoC(feasibility-poc.md の V4、R6 C 節。外部情報ではなく内部の観測): EUC-JP の数百字・短文 10 件は、現行 Indexer で**すべて読めない扱い(復号失敗)**。**かなだけの短文は文字化けのまま通る**: かな中心の EUC-JP 6 件のうち 4 件(例: 'ひらがなとカタカナ'、'ありがとうございます'、'データベース'、'ユーザーの登録')が通り、2 件は失敗した。件数が少ないので、確率ではなく傾向として読むこと。
- 例外: 0xEB・0xEC・0xEF が 2 バイト目になる文字(ひらがな・カタカナの「る・れ・わ」など。例えば「る」は 0xA4 0xEB)が頭の位置に来ると失敗しうる(解釈。位置に依存し、必ず失敗するわけではない)。

**確かめるなら(依頼の範囲外。方法の材料)**: 日本語のコーパスを EUC-JP に符号化し、`bytes.decode("cp932")` の成否を文字数・内容別に数えれば実測できる。この環境には実行手段がなく、今回は行っていない。

## 補足

- 設計書 12 章の `urllib3 >=2.8.1,<3` について、lock は 2.8.0(`uv.lock`)。下限を上げると、Indexer・api との版の不一致が生じうる(事実)。
- urllib3 の CVE 番号 "CVE-2026-141412" などは、GHSA のページに書かれた番号をそのまま引用した(桁数が通常と異なるが、ページの記載どおり)。
- CHANGES の 2.8.1 には、`Retry.parse_retry_after()` の `ValueError`・`OverflowError` の修正(#5310)と、リトライのバックオフの `OverflowError` の修正(#5305)がある。Connector が `Retry` を使わず自前で `Retry-After` を扱うなら、直接は関係しない(解釈)。

## 出典

| 情報 | URL | 公開/更新日 | 種別 | 状態 |
|---|---|---|---|---|
| protego の PyPI(最新版・releases) | https://pypi.org/pypi/protego/json | 2026-12-17 取得 | 公式 | 開いて確認 |
| protego 0.7.0 の PyPI(requires_dist・yanked) | https://pypi.org/pypi/protego/0.7.0/json | 同 | 公式 | 開いて確認 |
| protego CHANGELOG | https://github.com/scrapy/protego/blob/master/CHANGELOG.rst(raw も) | 0.7.0 は 2026-09-21 | 公式 | 開いて確認(要約経由) |
| protego GHSA-wjmf-p669-5m5p | https://github.com/scrapy/protego/security/advisories/GHSA-wjmf-p669-5m5p | 2026-06-25 | 公式 | 開いて確認 |
| CVE-2026-55520(OSV) | https://osv.dev/vulnerability/CVE-2026-55520 | published 2026-08-28、modified 2026-12-08 | 一次(脆弱性 DB) | 開いて確認 |
| CVE-2026-55520(GitLab) | https://advisories.gitlab.com/pypi/protego/CVE-2026-55520/ | 2026-08-28 | 一次(脆弱性 DB) | 開いて確認 |
| CVE-2026-55520(INCIBE) | https://www.incibe.es/incibe-cert/alerta-temprana/vulnerabilidades/cve-2026-55520 | 2026-08-28(更新 2026-08-31) | 一次(公的機関) | 開いて確認 |
| 検索結果の要約(Feedly・Tenable・Red Hat など) | 検索 "CVE-2026-55520 protego ReDoS" の結果 | - | まとめ | 未確認(スニペットのみ) |
| urllib3 CHANGES.rst | https://raw.githubusercontent.com/urllib3/urllib3/main/CHANGES.rst | 2.8.1=2026-12-15 | 公式 | 開いて確認(要約経由) |
| urllib3 PyPI | https://pypi.org/pypi/urllib3/json 、https://pypi.org/pypi/urllib3/2.8.1/json | 2026-12-15 | 公式 | 開いて確認(前者は途中まで) |
| urllib3 GHSA(gzip) | https://github.com/urllib3/urllib3/security/advisories/GHSA-8qhf-47q9-4g2j | 2026-12 | 公式 | 開いて確認 |
| urllib3 GHSA(負のチャンクサイズ) | https://github.com/urllib3/urllib3/security/advisories/GHSA-3964-798m-7ccq | 同 | 公式 | 開いて確認 |
| urllib3 GHSA(プロキシのヘッダ) | https://github.com/urllib3/urllib3/security/advisories/GHSA-rhw4-jf8v-p749 | 同 | 公式 | 開いて確認 |
| opensearch-py 3.2.0・最新 | https://pypi.org/pypi/opensearch-py/3.2.0/json 、https://pypi.org/pypi/opensearch-py/json | 2026-04-27 | 公式 | 開いて確認 |
| requests 2.34.2 | https://pypi.org/pypi/requests/2.34.2/json | 2026-05-14 | 公式 | 開いて確認 |
| urllib3 ソース(2.8.1) | https://raw.githubusercontent.com/urllib3/urllib3/2.8.1/src/urllib3/{connectionpool,connection,response,poolmanager,exceptions}.py 、`util/retry.py` | 2026-12-15 | 公式 | 開いて確認(要約経由) |
| urllib3 ソース(2.8.0。lock の版) | apps/crawler/.venv/lib/python3.12/site-packages/urllib3/ | 2026-09-15 | 公式(インストール済み) | 読んで確認(grep・Read) |
| urllib3 ユーザーガイド(Logging) | https://urllib3.readthedocs.io/en/stable/user-guide.html | - | 公式 | 開いて確認 |
| Python logging | https://docs.python.org/3.12/library/logging.html | - | 公式 | 開いて確認(要約経由) |
| 現行のログ設定 | apps/crawler/src/loreley_crawler/common/log_setup.py、log_masking.py | - | リポジトリ | 読んで確認 |
| lock・依存 | apps/crawler/pyproject.toml、uv.lock | - | リポジトリ | 読んで確認 |
| CPython `_codecs_jp.c`(3.12) | https://raw.githubusercontent.com/python/cpython/3.12/Modules/cjkcodecs/_codecs_jp.c | - | 公式 | 開いて確認(要約経由。コードは原文を直接は読んでいない) |
| CPython Issue #95734(㎝) | https://github.com/python/cpython/issues/95734 | 2022-08-06 起票、2025-07-13 close | 一次(Issue) | 開いて確認 |
| CPython Issue #67239(bpo-23050) | https://github.com/python/cpython/issues/67239 | 2014-12-14 | 一次(Issue) | 開いて確認 |
| Python codecs | https://docs.python.org/3.12/library/codecs.html | - | 公式 | 開いて確認 |
| WHATWG Encoding Standard(EUC-JP・Shift_JIS デコーダ、ラベル、index) | https://encoding.spec.whatwg.org/ | Living Standard | 公式(規格) | 開いて確認(要約経由) |
| WHATWG index-jis0208.txt | https://encoding.spec.whatwg.org/index-jis0208.txt | 同 | 公式(規格) | 開いて確認(pointer 31〜36・60・1128〜1131・1170〜1175・8272〜8276) |
| IANA CP51932 | https://www.iana.org/assignments/charset-reg/CP51932 | 2010-09-17 登録 | 公式 | 開いて確認 |
| W3C Bugzilla 7444 | https://www.w3.org/Bugs/Public/show_bug.cgi?id=7444 | 2009〜2011 | 一次(Issue) | 開いて確認 |
| Mozilla Universal Charset Detection | https://www-archive.mozilla.org/projects/intl/UniversalCharsetDetection.html | 2001 | 一次(設計論文) | 開いて確認 |
| shift_or_euc | https://docs.rs/shift_or_euc 、https://docs.rs/crate/shift_or_euc/latest/source/src/lib.rs | - | 一次(実装者の記述) | 開いて確認 |
| Mozilla Bug 1706862 | https://bugzilla.mozilla.org/show_bug.cgi?id=1706862 | Firefox 91 で修正 | 一次(Issue) | 開いて確認 |
| リポジトリ内の PoC | agent_tasks/20261217_create_web_connector/research/feasibility-poc.md(V4)、library-selection.md | 2026-12 | 内部の調査(外部情報ではない) | 読んで確認 |

## 見つからなかったもの・取れなかったもの

- 論点 5 の「EUC-JP を CP932 として厳密に復号できる確率」の公開された数値: 見つからなかった(切り口: Mozilla・WebKit の Bugzilla、shift_or_euc、charset 検出の議論、一般の検索)。実測はしていない。
- Python `euc_jp` の `jisx0208` の表の内容(89 区以降が無いこと、`cp932ext` の網羅範囲)は、表を直接読んでいない(`mappings_jp.h` は未取得)。
- 取れなかった URL(有料・ログイン・ボット対策): なし。
- 未取得: urllib3 2.8.1 の Brotli の件(GHSA-c576-wqhc-7pm8)、2.6.0〜2.7.0 の各 GHSA の本文(CHANGES の記載のみ)、`urllib3/contrib/pyopenssl.py` の WARNING の内容、urllib3 の未走査ファイル。
- 探していない切り口: `http.client` の例外・デバッグ出力に URL が出るか(公式ドキュメントで未確認)、`SecretRedactionFilter` に URL のクエリを伏せる処理を足した実例、Python の `euc_jp` と `euc_jis_2004`・`euc_jisx0213` の差(Issue #95734 では `euc_jisx0213` が㎝を復号した)。

## 確度と不確かな点

- **確認済み(一次情報を開いて確認)**: protego の最新版・requires_python・ライセンス・依存なし・0.6.2 の ReDoS 修正・影響範囲(GitHub・OSV・GitLab・INCIBE で一致)。urllib3 2.8.1 の Security 項目 4 つ(CHANGES)と、3 つの GHSA の影響範囲・条件。opensearch-py 3.2.0・requests 2.34.2 の urllib3 の制約。urllib3 のログ呼び出し(2.8.1 のソースと、lock の 2.8.0 の grep で一致)。Python `euc_jp` と WHATWG のデコーダの構造。
- **複数ソースで裏取り**: protego の ReDoS の影響範囲(4 ソース)、WHATWG の EUC-JP が拡張を含むこと(index の定義文と pointer の実例)、Python が NEC 13 区を復号しないこと(Issue の本文と `_codecs_jp.c` の分岐)。
- **要約経由の限界**: `WebFetch` は小さなモデルの要約を返すため、引用は要約が返した短い断片。特に CHANGELOG・CHANGES の個々の文言、`_codecs_jp.c` の分岐は、原文を直接は読んでいない。設計書に引用するときは、原文を確認すること。
- **解釈・未確認(根拠付きで区別した)**: IBM 拡張が Python `euc_jp` で失敗する見込み、論点 5 の構造的な説明と「文字数に応じて失敗確率が上がる」こと、CVE の公開日の差の理由、gzip の件が `read1` でも当たりうること(GHSA は `read1(amt)` を挙げているが、設計の呼び出し方での再現は未確認)。
- **古い可能性**: 2026-12-17 時点の PyPI・GHSA の状態。urllib3 は 2.8.1 が 2 日前(2026-12-15)の公開で、その後に 2.8.2 が出ていないことは `info.version` で確認した。
- **依頼者が判断・確認すること**: 依存範囲の下限(protego・urllib3)、urllib3 を Indexer・api と揃えるか、クエリ中の秘密のログへの扱い(フィルタが担保していない点)、論点 5 の実測をするか(PoC の追加)。
