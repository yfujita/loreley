# R6b 追加検証の結果(B1〜B5)

日付: 2026-12-17
実施: code-implementer(R6 と同じ検証者。リポジトリ外のスクラッチ領域。リポジトリは変更していない)。メインエージェントが報告を保存した。
性格: 実測に基づく外部情報。設計の承認済みの仕様ではない。観測した事実と、検証者の推測は区別して読む。R6(`feasibility-poc.md`)の続きで、V1・V3 の未確認点(TLS での別スレッド監視、低水準 `HTTPSConnection` での IP 固定)を確かめた。

## 判定の一覧

| ID | 判定 | 要点 |
|---|---|---|
| B1 | 可能 | 低水準 `HTTPSConnection` でも、V1 と同じ IP 固定と TLS 検証が成立する。条件は `preload_content=False` を渡すことと、`read1` と `decode_content` が使えること |
| B2 | 可能 | TLS でも、Timer による `sock.shutdown` で、3 種類の停止を期限(5 秒)ちょうどで止められた。戻り値と例外は一定しないため、Timer が立てるフラグで判定する |
| B3 | 可能 | TLS でも、`read1` + 動的 `settimeout` の超過幅は 0.00 秒。ただし期限の時点で出る `ReadTimeoutError` は、期限切れと read タイムアウトを例外の型だけでは区別できない |
| B4 | 条件つき | 速い圧縮爆弾は、展開後 10 MiB の上限で即時に止まった。一方、圧縮データが遅く届く応答では、`read1` が 1 回の呼び出しの中で複数回受信するため、動的 `settimeout` だけでは期限を守れない。Timer が要る |
| B5 | 可能(条件つき) | ロックで直列化した設計(`DeadlineGuard`)では、競合による例外・ハングはなかった。ロックなしの素朴な設計では、Timer スレッドに例外が出た |

## 検証環境と再現手順

- macOS 15.8.3 (x86_64)、Python 3.12.16、OpenSSL 3.5.9、urllib3 2.8.1。R6 と同じ仮想環境と検証用サーバを使った
- 置き場所: `/private/tmp/claude-501/s/671681307434/scratchpad/r6-poc/`。`code/guard.py` は `DeadlineGuard`(期限の監視クラス)、`code/v6.py` は B1・B2・B3(`b1 b2 b3` を引数で選ぶ)、`code/v6_b4.py` は B4(1 ケースずつ `code/v6_b4_case.py` の子プロセスで実行)、`code/v6_b5.py` は B5。`code/server.py` には `/burst` と `/trickle-gzip` のルートを追加した
- 実行: `cd .../r6-poc/work && ../venv/bin/python -I ../code/v6.py b1 b2 b3`。同様に `v6_b4.py`、`v6_b5.py`
- スクラッチ領域は、再起動や掃除で消えることがある。残したい場合は別途コピーする

## B1: 低水準 `urllib3.connection.HTTPSConnection` → 可能

- 接続と検証: `HTTPSConnection("127.0.0.1", port, timeout=3, server_hostname="docs.test.internal", ca_certs=<CA>)` で `connect()` し、`request("GET", "/ok", headers={"Host": "docs.test.internal:<port>"})` と `getresponse()` で 200 を得た。サーバ側が受け取った SNI は `docs.test.internal`、Host ヘッダも `docs.test.internal:<port>`。`ssl_context=ssl.create_default_context(cafile=...)` でも成立。別ホスト(`other.test.internal`)への接続は、SNI が `other.test.internal` になり、その証明書で検証されて成功。同じ接続で複数のリクエストを送れた(ソケットは同一)
- 失敗すべきケースはすべて失敗した: 別名の証明書に `server_hostname=docs` で接続すると `Hostname mismatch`、CA 未指定は `unable to get local issuer certificate`、`server_hostname` なしは `IP address mismatch`、IP SAN のみの証明書に `server_hostname=docs` で接続すると `Hostname mismatch`。`assert_hostname` は渡していない。低水準では、プール経由の `urllib3.exceptions.SSLError` ではなく、`ssl.SSLCertVerificationError` がそのまま出る
- 名前解決: ホスト名での `getaddrinfo` 呼び出しは 0 回(数値の `'127.0.0.1'` のみ。V1 と同じ)
- 応答の型: `urllib3.response.HTTPResponse`(`BaseHTTPResponse` の子クラス。標準の `http.client.HTTPResponse` ではない)。`read1`・`stream`・`tell`・`drain_conn`・`decode_content` がすべて使える。gzip の小さい応答を `read1(65536, decode_content=True)` で読むと、復号された本文(1200 バイト)が得られた
- **注意(条件)**: `request()` の `preload_content` の既定は True で、`getresponse()` の中で本文を全部読む。64 MiB の gzip で、`getresponse()` が 0.38 秒かけて 64 MiB を全量メモリに載せた。**`conn.request(..., preload_content=False)` を必ず渡す**

## B2: TLS での Timer + `sock.shutdown(SHUT_RDWR)` → 可能

条件: 期限 5 秒、read タイムアウト 10 秒。Timer はハンドシェイク完了後に開始。

| ケース | 観測 |
|---|---|
| (a) ヘッダを 1B/0.2s で送る | Timer なしだと、12 秒の強制中断まで戻らない(対照)。Timer ありだと、5.00 秒で `BrokenPipeError`(`getresponse` 内) |
| (b1) 本文を 1B/0.2s で送る(`read1`) | 5.01 秒(+0.01)。`urllib3.exceptions.ProtocolError`(中身は `BrokenPipeError`)。25 バイト読んだ後 |
| (b2) 同上(ブロックする `read(1024)`) | 5.00 秒。`ProtocolError`(中身は `BrokenPipeError`)。読んだのは 0 バイト |
| (b3) chunked 転送 | 5.00 秒。同じ結果 |
| (c) ハンドシェイク後、ヘッダ前で停止 | 5.00 秒で `BrokenPipeError` |
| (c2) ヘッダ後、本文で停止 | 5.00 秒で `ProtocolError` |
| (d) 期限内に正常終了 | 200、EOF、74 バイト。`expired=False` |

- 超過幅は +0.00〜+0.01 秒。Timer が止めたケースはすべて `expired=True`
- **HTTP(V3)ではヘッダ途中の切断で 200 が成功扱いで返ったが、TLS では `BrokenPipeError` になった**。同じ `shutdown` でも挙動が違うので、「例外の種類や戻り値で期限切れを判定する」のは危険。呼び出し側はフラグだけで判定する
- 判定方法(`code/guard.py` の `DeadlineGuard`): 状態は `armed` から `expired` か `disarmed` の一方向だけ。Timer の発火は、ロックの中で `expired` にしてから `conn.sock.shutdown(SHUT_RDWR)` を呼ぶ(`OSError` と、`conn.sock` が `None` のときの `AttributeError` は握りつぶす)。呼び出し側は、読み取りの後(`finally`)に `disarm()` を呼び、そのあと `conn.close()` する。`disarm()` は同じロックを取り、発火中なら shutdown の完了を待つので、`disarm()` が返った後に Timer がソケットへ触れることはない。呼び出し側は `guard.expired` だけで「期限で打ち切った」と判定する。利用の骨子:
  ```
  guard = DeadlineGuard(conn, deadline_secs); guard.start()
  try:   conn.request(..., preload_content=False); resp = conn.getresponse(); ...read1 ループ...
  except Exception: ...
  finally: guard.disarm(); conn.close()
  if guard.expired: <期限切れとして扱う(結果は捨てる)>
  ```
- Timer の解除: 正常終了後に `disarm()` し、期限(1 秒)を過ぎるまで待っても、同じ接続でさらに 200 が返った。`expired=False` で、生きている Timer スレッドは 0
- ハンドシェイクで無応答のサーバ: accept するが何も返さないサーバに `timeout=2` で `connect()` すると 2.00 秒で `TimeoutError`。ハンドシェイク中にバイトを 1 つずつ送る場合は未確認(推測: 受信ごとにタイムアウトが更新されるため、ヘッダの場合と同じく Timer が要る)

## B3: TLS での `read1` + 動的 `sock.settimeout` → 可能

条件: 期限 5 秒、read タイムアウト 3 秒、Timer なし。

| バイト間隔 | 静的(期限確認のみ) | 動的 `settimeout(min(3, 残り))` |
|---|---|---|
| 0.2 秒 | 超過 +0.08 秒 | **+0.00 秒**(5.0 秒で `ReadTimeoutError`) |
| 0.9 秒 | 超過 +0.42 秒 | **+0.00 秒**(5.0 秒で `ReadTimeoutError`) |

- 超過幅は HTTP のとき(V3)と同じ
- 注意: 動的にしたときは、期限の時点で `ReadTimeoutError` が出る。read タイムアウトによるものと区別できないので、呼び出し側は `time.monotonic() >= deadline` で期限切れと判定する
- `read1` の返り値(TLS): 100 バイトの書き込みを 5 回連続で送ると、`read1(65536)` は [100, 100, 100, 100, 100] と TLS レコード単位で返った(平文 HTTP では [100, 400] とまとめて返る)。20000 バイトの書き込みは [16384, 3616, ...] と 16 KiB のレコード単位。`read1(30)` は 30、30、30、10 と、小さい `amt` でもレコードの残りを待たずに返る。内部バッファによるブロックは観測しなかった。TLS の `sock` が `SSLSocket` であることによる違いは、「返り値がレコード単位になる」だけ

## B4: gzip 応答 + `read1` + 動的 `settimeout` + 展開後 10 MiB の上限 → 条件つき

`resp.read1(65536, decode_content=True)`(`preload_content=False`)を使用。期限 5 秒、read タイムアウト 3 秒。

- **速い圧縮爆弾(1 GiB のゼロ)は、すべて即時に止まった**: gzip の単一メンバー・複数メンバー・chunked 転送・deflate(zlib)で `ABORTED(limit)`。展開後の合計は 10,506,664〜10,551,296 B。回線から読んだバイト数は 16,377〜16,384 B(TLS レコード 1 つ)。経過時間は 0.01 秒。ピーク RSS は 22.0〜22.4 MiB(基準 19.8〜20.2 MiB)。gzip の 5 段も止まった(ピーク RSS 33.3 MiB、基準 20.2 MiB)。6 段は `DecodeError: Too many content encodings in the chain: 6 > 5`(V2 と同じ)。小さい gzip は正常に EOF(1200 バイト)
- **想定外(条件つきの理由): 遅く届く圧縮データでは、`read1` が 1 回の呼び出しの中で複数回受信する**。圧縮データを 1B/0.5s で送り、Timer なし・動的 `settimeout` ありで試すと、20 秒の強制中断までブロックし、復号後の出力は 0 バイトだった(復号器が出力を出すまで `read1` が内部で受信を繰り返すためと推測。毎回の受信は 0.5 秒以内に終わるので read タイムアウトに達しない)。したがって、**gzip 応答では、動的 `settimeout` だけでは期限を守れない**。同じ条件で Timer ありだと 5.01 秒で止まった(`ProtocolError`、`expired=True`)。1B/0.02s なら出力が出るので止まる(5.0 秒で `ReadTimeoutError`)
- `read1` は、復号器が出力を出さないだけでは `b""` を返さなかった。EOF との誤認(早すぎる `b""`)は観測しなかったが、遅い圧縮データのケースは `read1` が戻らなかったので、十分には確認できていない(未確認)

## B5: Timer の `shutdown` と主スレッドの `close` の競合 → 可能(条件つき)

TLS で、発火のタイミングを完了時刻の前後に振って繰り返した。`/ok` は 300 回、`/burst`(約 0.3 秒)は 60 回。各ケースを `DeadlineGuard`(`locked`)と、ロックなしの素朴な設計(`naive`)で比べた。

- locked: `/ok` は正常完了 260 回、期限で打ち切り 37 回、完了の直後に発火 3 回。`/burst` は正常完了 8 回、期限で打ち切り 52 回。Timer スレッド内の未処理例外は 0 件、ハングは 0 件、「期限フラグなしの失敗」(原因不明の失敗)は 0 件。fd 数とスレッド数は実行の前後で増えなかった
- naive(ロックなしで Timer が `conn.sock.shutdown`、主スレッドが先に `close` してから `timer.cancel()`): `/ok` で、Timer スレッドに `AttributeError: 'NoneType' object has no attribute 'shutdown'` が 5 回出た(`close` 後に `conn.sock` が `None` になるため)。ハングと fd のリークはなかった
- 完了の直後に発火したケース: `DeadlineGuard` は、ソケットを `shutdown` した以上、結果を信頼しない。データが揃っていても期限切れ(`expired=True`)として扱う。300 回中 3 回(約 1%)

## 検証者の推奨(最小の案。すべて案。D2 で決める)

1. 接続は低水準の `HTTPSConnection`(HTTP は `HTTPConnection`)で行う。`server_hostname` と `ca_certs` または `ssl_context` を渡す(B1)。`request(..., preload_content=False)`、`getresponse()`、`read1(amt, decode_content=True)` で読む。`HTTPConnectionPool` はこの用途では使わない(接続の再利用が要るなら、ホストごとに接続を 1 本持つ形)
2. 期限は `DeadlineGuard`(Timer + `sock.shutdown`)を主とする。ヘッダを 1 バイトずつ送る応答は Timer でしか止められない(V3・B2)。判定は `guard.expired` だけで行い、例外の種類や戻り値は見ない
3. 本文の読み取りは `read1`(`read(amt)` と `stream` は使わない)。動的 `settimeout(min(read タイムアウト, 残り))` は併用してもよいが必須ではない(Timer が主なら、`settimeout` は read タイムアウトの固定値でよい)。併用するなら、`ReadTimeoutError` と期限切れの区別は `monotonic()` で行う(B3)
4. 展開後サイズの上限は、`read1(amt, decode_content=True)` のループで数える(B4)。上限を超えたらそこで打ち切る。圧縮データが遅く届く応答は Timer が止める
5. R5 8 章の「`read(amt)` / `stream(amt)` のチャンクごとに残り時間を確かめる」は、`read1` + Timer の記述に直す

## D2 が決めること(検証者の指摘)

- 別スレッド(Timer)の使用が、interface の「同じ Connector への呼び出しは Job Runner のスレッドだけ」(module R9)に反しないか。ここでの Timer は Connector 内部のソケットだけを触り、Connector のメソッドは呼ばない
- 接続の再利用(キープアライブ)の方式。Timer はリクエストごとに作って `disarm()` する。キープアライブで接続を再利用する場合でも、`disarm()` 後は Timer がソケットに触れないことは確認した(B2 の d2)
- ハンドシェイク中や名前解決中の期限(未確認)

## 検証した範囲と、していない範囲

- 検証した範囲: ローカルの TLS サーバ(自己署名 CA、SNI で証明書を選ぶ)、IP 固定の `HTTPSConnection`、期限 5 秒、1 GiB の圧縮爆弾
- 検証していない範囲: 実サイトの TLS(中間 CA、TLS 1.2 など)。Linux(macOS では `shutdown` で待機中の受信が起こされる。Linux でも動くかは未確認で、POSIX では同様に動く見込みだが推測。本番の Crawler コンテナは Linux のため、実装フェーズの IT で確認する)。HTTP/2 や再利用中の接続での挙動。プロキシ。ハンドシェイク中にバイトを 1 つずつ送られる場合。`read1` が圧縮データの遅い応答で早すぎる `b""` を返すか

## 設計に効く想定外の事実

- TLS では、ヘッダ途中で `shutdown` すると `BrokenPipeError` になる(HTTP では 200 が成功扱いで返った)。同じ処理でも結果が違うので、フラグ方式が必要
- `request()` の `preload_content` の既定は True で、本文を `getresponse()` の中で全部読む
- gzip の応答で、圧縮データが遅いと、`read1` が戻らず、`settimeout` が効かない

## 後片付けの確認(検証者の報告)

- 起動したサーバ・待ち受けは各スクリプトの終了時に停止した(`ps aux | grep -E "r6-poc|server\.py|v6"` は 0 件)
- `git status --short` は `?? agent_tasks/20261217_create_web_connector/` のみ(検証前から存在)。リポジトリは変更していない
- Docker、外部サイトへの接続、`agent_tasks` 配下への書き込みはしていない
