# G0 ゲート: 期限の保証・lxml の打ち切り検知のスパイク(CW-U-21・22・28)

日付: 2026-12-18
実施: code-implementer(使い捨てのスパイク。報告をメインエージェントが保存)
結論: **ゲート通過(G0 の全条件を満たした)**。ただし、通過した形に 2 つの条件がある(下の「設計書に反映が要ること」)。

- コード: `gate-deadline-spike/code/`(スクリプト一式。再現用。本実装には入れない)
- 出力: `gate-deadline-spike/out/main.out`(8 ケース × 10 回の 1 回ごとの値)、`ctrl_hs.out`(対照)
- 実施環境の詳細: Linux コンテナ(Docker Desktop の VM、カーネル 5.10.104-linuxkit、x86_64)。リポジトリは変更していない

## 1. 使った版

| 項目 | 値 |
|---|---|
| 基盤イメージ | `python:3.12.16-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df`(Crawler の Dockerfile と同じ) |
| OS | Debian 12 bookworm |
| Python / OpenSSL | 3.12.16 / 3.0.22 |
| Docker | クライアント・サーバとも 20.10.13 |
| urllib3 | 2.8.1(本命)。補足で 2.8.0・2.7.0・2.6.3・2.5.0・2.2.3 も同じ検証 |
| lxml | 6.2.1(libxml2 2.14.6 を同梱) |
| cryptography | 51.0.1(証明書の生成だけ) |

依存は使い捨ての仮想環境に `--only-binary :all:` で入れた。

## 2. CW-U-21 (1): ソケット生成の差し替え(合格)

`HTTPConnection._new_conn` を上書きした `PinnedHTTPSConnection` / `PinnedHTTPConnection`(`code/conn.py`)で、次の 3 点を同じ場所で行う: ソケットを作った直後に `guard.register(sock)`、検査済みの IP へ `connect`、元の `_new_conn` と同じ型の例外(`NewConnectionError`・`ConnectTimeoutError`)にそろえる。

`t1_functional.py` の結果(urllib3 2.8.1):

| 確認 | 結果 |
|---|---|
| ホスト名 `site.test` のまま、接続先だけを 127.0.0.1 に固定 | 200。`is_verified=True`。TLS 1.3 |
| サーバが受けた SNI | `site.test`。Host ヘッダは `site.test:<port>` |
| 名前解決 | `getaddrinfo` の呼び出しは 0 回 |
| 登録の順序 | `registered` → `connect-start` → `connected`。登録は TCP 接続の前 |
| 接続先 | `getpeername()` は 127.0.0.1 |
| CA を渡さない | `SSLCertVerificationError` |
| 別名 `other.test` で同じ IP へ接続 | 検証と SNI は `other.test` で行われ、`Hostname mismatch` で失敗 |
| 別形(host=IP 文字列、`server_hostname="site.test"`) | 200。検証も SNI も `site.test` |
| 登録の時点で期限切れ | `DeadlineExpired` を送出し、接続しない。ソケットは閉じる |
| 接続拒否 | `NewConnectionError` |
| 平文 HTTP | 同じ `_new_conn` で動く |

**依存する urllib3 の内部 API**

- `urllib3.connection.HTTPConnection._new_conn() -> socket`(`_` 付き。公開 API ではない)。`HTTPConnection.connect()` と `HTTPSConnection.connect()`(`self.sock = sock = self._new_conn()`)が呼ぶ。HTTPS では戻り値のソケットを urllib3 がモジュール内の関数 `_ssl_wrap_socket_and_match_hostname` で TLS にラップする(この関数は触らない)
- 上書きした `_new_conn` が読む属性: `self.port`、`self.timeout`、`self.socket_options`、`self.host`。`self._dns_host` は読まない(IP 固定のため)
- 使う公開 API: `request(..., preload_content=False)`、`getresponse()`、`read1(amt, decode_content=True)`、`is_verified`、`urllib3.exceptions.NewConnectionError` / `ConnectTimeoutError`
- **版の範囲**: 2.2.3・2.5.0・2.6.3・2.7.0・2.8.0・2.8.1 で同じ上書きが動いた(`version_check.py`)。2.0・2.1・3.x は未確認。設計書の範囲 `>=2.8.1,<3` では 2.8.1 だけが実在する
- urllib3 2.8.1 の `HTTPSConnection.connect` は、`"h2" in ssl_.ALPN_PROTOCOLS` のときだけ HTTP/2 の探りを入れる。既定では入らない

**補足(接続の最中)**: backlog を使い切ったローカルの待ち受けへ接続し、SYN が進まない状態を作った(接続の待ち 30 秒、期限 3 秒)。3 回とも 3.00〜3.01 秒で `NewConnectionError`、`expired=True`。Linux では、接続の最中のソケットへの `shutdown` が `connect` を中断する(`connect_phase.py`)。

## 3. CW-U-21 (2) と CW-U-22、10 回連続(全合格)

条件: 期限 5 秒、1 回の受信の待ち 30 秒(`settimeout` では止まらない条件)、判定は「`guard.expired` が真で、所要時間が期限 + 1 秒(6.0 秒)以内」。所要時間はガードの作成から `disarm`・`close` の完了まで。

| ケース | 回数 | 最小 | 最大 | 平均 | 期限切れ | 戻り方(判定には使わない) |
|---|---|---|---|---|---|---|
| hs_trickle: TLS ハンドシェイクを 1 バイト / 0.2 秒で返す | 10/10 | 5.001 | 5.012 | 5.007 | 10/10 | `SSLEOFError` |
| hs_silent: TCP は受けて何も返さない | 10/10 | 5.002 | 5.012 | 5.007 | 10/10 | `SSLEOFError` |
| hdr_http: ヘッダを 1 バイトずつ | 10/10 | 5.003 | 5.012 | 5.007 | 10/10 | 例外なし。status 200、本文 0 バイト |
| hdr_https: 同上(TLS) | 10/10 | 5.003 | 5.013 | 5.006 | 10/10 | 例外なし。status 200、本文 0 バイト |
| body_http: 本文を 1 バイトずつ | 10/10 | 5.002 | 5.011 | 5.007 | 10/10 | `ProtocolError`(25 バイト読んだ後) |
| body_https: 同上(TLS) | 10/10 | 5.002 | 5.010 | 5.007 | 10/10 | `ProtocolError` |
| gz_http: gzip 本文を 1 バイトずつ(`read1(65536, decode_content=True)`) | 10/10 | 5.003 | 5.008 | 5.006 | 10/10 | `ProtocolError`(復号後の出力 0 バイト) |
| gz_https: 同上(TLS) | 10/10 | 5.003 | 5.012 | 5.006 | 10/10 | `ProtocolError` |

- 超過は最大でも +0.013 秒。80 回すべてが条件を満たした
- HTTP のヘッダ途中の切断は、`getresponse()` が例外を出さず status 200 を返した。**期限切れは戻り値や例外ではなく、`guard.expired` で判定する必要がある**(R6b と同じ結論)
- ガードは `read1` の中で複数回受信して戻らない gzip のケースでも止めた。`read1` が戻るのを待たずに、別スレッドの `shutdown` で受信待ちが戻る
- fd 数・スレッド数は、全実行(10 回 × 8 ケース)で増減なし

**対照実験**(ガードなし。試験が効いている証拠): ctrl_hdr_http は 8.02〜8.08 秒(サーバが 8 秒で終えるまで戻らない)、ctrl_gz_https は 8.08〜8.17 秒、ctrl_hs_trickle は 8.06〜8.20 秒。proxy_sanity(遅い中継の間隔 0.002 秒)は 200・`is_verified=True`・4.49 秒で、0.2 秒の中継は遅いだけの正しい TLS ハンドシェイクを返している。ctrl_hs_trickle の最初の試行は中継側の不具合で 30 秒になり、`shutdown` を先に呼ぶよう直して 8 秒の値を得た(上の値は直した後)。

**負の対照(ソケットのオブジェクトをそのまま保持する形。`dup=False`)**: 安全弁 15 秒で止めた。nodup_hs_trickle・nodup_body_https とも 15.01〜15.02 秒で、`shutdown_error = OSError: [Errno 9] Bad file descriptor`。期限(5 秒)の時点では何も止まらなかった。

## 4. CW-U-28(合格。検知の条件は 1 つに決まった)

呼び出し方は設計書どおり: `lxml.html.HTMLParser(encoding="utf-8", huge_tree=False)` を作り、UTF-8 のバイト列を `etree.fromstring(data, parser)` に渡す(`document_fromstring`・`etree.HTML`・`html.fromstring` でも同じエラーログ)。

**検知の条件(1 つ)**:

```python
failed = root is None or any(e.level == etree.ErrorLevels.FATAL for e in parser.error_log)
```

`ErrorLevels.FATAL` は 3、`ERR_RESOURCE_LIMIT` は 114。`ERR_RESOURCE_LIMIT` だけの条件でも今回の全ケースで結果は同じ。FATAL にした理由は、打ち切りに当たる中断の総称で、将来の libxml2 で型が変わっても拾えるため。回帰テストで、下の境界値の入力を固定する。

**打ち切りのケース(34 件すべて検知)**: いずれも FATAL、`ERR_RESOURCE_LIMIT`、根は `html`(`None` ではない)。末尾の目印リンクが木から消え、`huge_tree=True` で再解析すると戻る(深さ 2 万・10 万を除く)。

- メッセージは 2 種類: `Resource limit exceeded: Buffer size limit exceeded, try XML_PARSE_HUGE` と `Excessive depth in document: 256, use XML_PARSE_HUGE option`
- テキスト系(11 MB): `<p>`、body 直下、`<script>`、`<style>`、`<textarea>`、`<title>`、コメント、属性値、doctype、処理命令、`<![CDATA[`、引用符なしの属性値、空白だけ、UTF-8 の 3 バイト文字、実体参照名
- 深さ系: `<div>`・`<span>`・`<b>`・`<ul><li>`・`<table>` の入れ子 255 以上、未閉じの `<b>`・`<font>`・`<span>`・`<div>`・`<i>` を 300 個。200 個では起きない

**通常の壊れた HTML(誤検知 0)**: 手作りの 33 件は FATAL が 0 件(閉じタグの欠落、不正な入れ子、`<a>` の入れ子、不正な文字参照、`<` を含むテキスト、不正な doctype、`<?php`、BOM、NUL、不正な UTF-8、深さ 250、テキスト 9.9 MB、属性 5000 個、リンク 20 万個、1 行 5 MB)。ランダムな壊れた HTML 2 万件(20% はバイト列を変異)でも FATAL は 0 件。一方、ERROR 水準は通常の壊れた HTML で頻出する(33 件中 5 件、ランダム 2 万件で 11.7 万項目: `ERR_TAG_NAME_MISMATCH`・`HTML_STRUCURE_ERROR`・`ERR_INVALID_ENCODING`)。**ERROR 水準以上を失敗にしてはいけない。**

**設計書 18.4 の逃げ道(根が得られないときだけを失敗にする)は足りない**: 打ち切りの全ケースで根は `html` なので、34 件中 0 件しか拾えない。根が `None` になる入力は、0 バイト・空白だけ・doctype だけ・コメントだけ・XML 宣言だけ・`</p>` だけ・未終了のコメントだけで、いずれも通常の「リンクのないページ」(ランダム 2 万件では 213 件、1.1%)。`etree.fromstring` / `etree.HTML` は根がないとき `None` を返し、`lxml.html.document_fromstring` / `fromstring` は `ParserError("Document is empty")` を出す。実装はどちらかに統一する。

**境界(参考)**: 打ち切りは、1 つのテキストノードの大きさではなく、約 10,000,000 バイトの上限に当たる。単独のテキストは 9,999,900 バイトまで通り、10,000,000 バイトで失敗する。合計 15 MB を 30 KB 以下のチャンクで置くと通り、100 KB 以上のチャンクだと失敗する。1 MB ずつ別の `<div>` に 11 個(11 MB)でも失敗する。9 MB + 小さい塊で 11 MB の合計は通る。小さな塊は数えられていない。合計のどこまでを数えるかの内部の規則は確定できていない(予測せず、エラーログで検知する)。深さは html・body を含めて 256。未閉じの `<a>`・`<li>`・`<p>`・`<tr>`・`<option>` は 300 個でも自動で閉じられ、起きない。

**ログに何も出ず、検知できないもの**(ブラウザと同じ意味上の打ち切り。上限による打ち切りではない): 閉じられないコメント、閉じられない `<script>`、閉じられない属性値の引用符(`<a href="/x>y</a>`)、EOF で途切れたタグ。以降のリンクは失われるが、エラーログは空。この残るリスクは、設計書の条件(上限による打ち切り)の外で、18.4 の逃げ道でも拾えない。

## 5. 設計書に反映が要ること(P1-11。判断を変えるものではない)

1. **7.4・11.3 の「ソケットを作った直後に登録」は、ソケットのオブジェクトをそのまま保持する形では HTTPS で成り立たない**。`ssl.SSLContext.wrap_socket` が元のソケットを `detach()` するため、元のオブジェクトの fd が -1 になり、ラップ後の `shutdown` は `OSError [Errno 9]` で期限で止まらない(負の対照)。**登録時に `sock.dup()` した別の fd を保持し、`disarm` で閉じる形**なら通る。実装はこの形にする
2. 18.4 の CW-U-28: 検知の条件は上の `FATAL` 水準(または根が `None`)。逃げ道(根が得られないときだけ)は採らない。残るリスク(ログに出ない意味上の打ち切り)を 10.1 / README の既知の制約に書く
3. 運用上の論点(設計どおりの安全側の挙動): 未閉じの `<b>`・`<font>`・`<span>`・`<div>`・`<i>` が 256 個以上ある実ページ、または 100 KB 級のテキストの塊が合計 10 MB を超えるページは、1 ページで列挙全体が `Failed`(`enumeration_incomplete`)になる
4. 根が `None`(リンクのない正常なページ)は失敗にしない

## 6. 未確認事項

- 実行環境は Docker Desktop の VM(カーネル 5.10.104-linuxkit、x86_64)。ネイティブな Linux のホストと arm64 は未確認(CI は ubuntu で動くので、13.2 のテストが回帰を兼ねる)
- TLS は TLS 1.3 のみ。TLS 1.2、ほかの OpenSSL の版、中間 CA、HTTP/2、プロキシ、接続の再利用は未確認
- ハンドシェイクの遅延は、本物のサーバの返答を 1 バイトずつ中継する形で再現した。ClientHello を途中まで受けて止まる形は試していない
- ケースを 1 つずつ直列に実行した。同時に複数の要求が走るときの Timer の遅延、期限 120 秒のときの動作は未確認
- 期限の発火と主スレッドの `close` の競合は、Linux では専用の試験をしていない(通常実行 80 回では例外・ハング・fd のリークなし)
- 名前解決の補助スレッド(CW-U-23)は範囲外
- lxml: 1 つのパーサを複数スレッドで共有したときのエラーログの扱いは未確認(同じパーサを続けて使うと、ログは解析ごとに消える)。libxml2 2.14.6 同梱の lxml 6.2.1 だけが対象

## 7. 片付けの確認(実施者の報告)

検証サーバとコンテナ(`g0-spike-671681`)を停止・削除済み。`docker ps` は空。他のコンテナは触っていない。ポート 9200・8000・8001 は使っていない。

## 8. `guard.py`・`conn.py`

全文は `gate-deadline-spike/code/guard.py`・`conn.py`。要点: `DeadlineGuard` は状態 armed → (expired | disarmed) の一方向で、Timer の発火はロックの中で expired にしてから `shutdown(SHUT_RDWR)` を呼ぶ。`register(sock)` で `sock.dup()` を保持し、`disarm` で dup を閉じる。`_new_conn` の上書きは、`socket.socket()` → `guard.register(sock)` → `settimeout` → `connect((pinned_ip, port))` の順。
