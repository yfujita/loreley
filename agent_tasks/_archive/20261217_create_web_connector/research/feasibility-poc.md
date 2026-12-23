# R6 技術検証の結果(V1〜V5)

日付: 2026-12-17
実施: code-implementer(リポジトリ外のスクラッチ領域。リポジトリは変更していない)。メインエージェントが報告を保存した。
性格: 実測に基づく外部情報。設計の承認済みの仕様ではない。観測した事実と、検証者の推測・解釈は区別して読むこと(「推測」と書かれた箇所は未確認)。

## 検証環境と再現手順

- OS・Python: macOS 15.8.3 (x86_64)、Python 3.12.16、OpenSSL 3.5.9
- 主な版: urllib3 2.8.1、lxml 6.1.3、beautifulsoup4 4.15.0、charset-normalizer 3.5.2(Indexer の lock と同じ版)、cryptography 48.0.1(証明書の生成のみ)。比較用: urllib3 2.8.0(V2 のみ)、charset-normalizer 3.5.3(V5 のみ)
- インストール: `uv venv` の使い捨ての仮想環境(`--only-binary`。付けないと cryptography のビルドが失敗する)
- 置き場所: `/private/tmp/claude-501/s/671681307434/scratchpad/r6-poc/`(`code/` に検証コード、`work/` に実行用ディレクトリと証明書、`venv/`・`venv280/`・`venv353/` が仮想環境)。スクラッチ領域は、再起動や掃除で消えることがある。残したい場合は別途コピーする
- 実行: `cd .../r6-poc/work && ../venv/bin/python -I ../code/v1.py`。`v1.py`〜`v5.py` が各項目、`v3b.py`・`v3c.py`・`v4b.py` が補足。検証用サーバ(`code/server.py`)は各スクリプトが起動・停止する
- 検証用サーバ: 標準ライブラリだけの HTTPS・HTTP サーバ(127.0.0.1)。SNI で証明書を選ぶ HTTPS、常に `other.test.internal` の証明書を出す HTTPS、IP SAN だけの証明書の HTTPS、平文 HTTP の 4 種。自己署名 CA とサーバ証明書は `code/pki.py` で生成。`docs.test.internal` は名前解決できない(`gaierror`)ことを確認済み

## 判定の一覧

| ID | 判定 | 要点 |
|---|---|---|
| V1 | 可能 | R5 の方式のまま、公開 API だけで成立する |
| V2 | 可能(条件つき) | 展開後サイズの上限を守れる。`Content-Encoding` を 6 段積むと urllib3 が `DecodeError` にする |
| V3 | **条件つき(R5 の記述の見直しが必要)** | `read(amt)`・`stream(amt)` は少しずつ届く応答でブロックし、期限確認が効かない。`read1(amt)` に変える必要がある。ヘッダを 1 バイトずつ送る応答は、別スレッドの監視なしでは止められない |
| V4 | 可能(条件つき) | R5 の決定順序は動く。ラベルなしの ISO-2022-JP と EUC-JP に弱点が残る |
| V5 | 参考値 | charset-normalizer は短文の EUC-JP を誤判定する。`confidence` は誤判定でも 1.0 になる |

## V1: IP 固定の接続と TLS 検証 → 可能

観測した事実(`v1.py`):

- 接続と SNI:
  - `HTTPSConnectionPool("127.0.0.1", port, server_hostname="docs.test.internal", ca_certs=<自己署名CA>)` に、`Host: docs.test.internal:<port>` と `assert_same_host=False, retries=False, redirect=False` を渡すと接続できた。サーバ側が受け取った SNI は `docs.test.internal`、Host ヘッダも `docs.test.internal:<port>`
  - `ssl_context=ssl.create_default_context(cafile=...)` でも成立(`verify_mode=CERT_REQUIRED`、`check_hostname=True`)
  - `PoolManager(ca_certs=...).connection_from_host("127.0.0.1", port, scheme="https", pool_kwargs={"server_hostname": host})` でも成立。`server_hostname` が違えば別のプールになる
- 証明書検証は維持される(いずれも `SSLError`):
  - 別名の証明書に `server_hostname=docs` で接続: `Hostname mismatch, certificate is not valid for 'docs.test.internal'`
  - 社内 CA を指定しない: `unable to get local issuer certificate`
  - `server_hostname` を渡さず IP のまま接続: `IP address mismatch`(このとき SNI は送られない)
  - IP SAN だけの証明書に `server_hostname=docs` で接続: 失敗
- **注意**: `assert_hostname=False` を足すと、別名の証明書でも成功した(検証が無効になる)。設計書に「使わない」と書く
- 名前解決: `socket.getaddrinfo` をフックして記録した。ホスト名での呼び出しは 0 回(呼ばれたのは数値の `'127.0.0.1'` のみ)。対照の `HTTPConnectionPool("localhost", ...)` では `'localhost'` が記録された(フックは有効)。**想定外**: IP を渡しても urllib3 は `getaddrinfo(<数値の文字列>)` を呼ぶ。DNS の問い合わせにはならない(推測: libc が数値を直接解釈する)。テストで「名前解決なし」を確かめるときは、ホスト名の呼び出しだけを数える
- プロキシ環境変数: `HTTP_PROXY`・`HTTPS_PROXY`・`ALL_PROXY` と小文字を、ローカルの待ち受けに設定(`NO_PROXY` は未設定)。`HTTPConnectionPool`・`HTTPSConnectionPool`・`PoolManager.request`・`urllib3.request()` のいずれも、待ち受けへの接続は 0 件で、直接接続して 200 を得た。対照として、標準の `urllib.request` と、明示した `urllib3.ProxyManager` は待ち受けに接続した。**R5 が読み取りで判断していた「urllib3 は環境変数のプロキシを読まない」は観測で確認できた**
- 手動リダイレクト: `redirect=False` で 302 を受け取り、`Location` を `urljoin` して 1 段ずつ辿れた。各段で「検証(模擬の名前解決表と範囲判定)→ 新しい IP のプールで接続」をやり直せた。同一ホスト 3 段は 200 で終了。別ホスト(`other.test.internal`)へのリダイレクトは、SNI が `other.test.internal` になり、その証明書で検証されて成功。`Location` が `http://169.254.169.254/...` のとき、検証で拒否して接続しなかった

未確認: OS・イメージの信頼ストアを読むか(`create_default_context()` のみで社内 CA が使えるか。ここでは `cafile` 指定のみ)。IPv6 リテラル、キープアライブの再利用、TLS セッションの再利用。

## V2: 展開後サイズの上限 → 可能(条件つき)

観測した事実(`v2.py`、`v2_case.py`。上限 10 MiB、ケースごとに子プロセスで `ru_maxrss` を測定):

- 共通: `resp.read(65536, decode_content=True)` を繰り返し、合計が上限を超えた時点で `close()` した。1 回の返り値は常に `amt` 以下。中断時の復号後合計は 10,551,296 B(上限を `amt` 以下の幅で超えただけ)。ピーク RSS は基準(約 19.7 MiB)に対して +0.5 MiB(多くのケース)〜+11 MiB(重ね段)。回線から読んだのは 65,536 B で、1 GiB は読み込んでいない
- 1 GiB のゼロで、次のすべてのケースで中断できた: gzip 単一メンバー(`read(64KiB)`・`read(1MiB)`・`stream(64KiB)`・`read1(64KiB)`・chunked)、gzip 複数メンバー(1 MiB × 1024。`read`・`stream`)、deflate(zlib 形式・生の deflate)、`Content-Encoding: gzip, gzip, ...` の 2・3・5 段
- **6 段は失敗する**: `DecodeError: Too many content encodings in the chain: 6 > 5`。復号は 0 バイトでメモリも増えない。urllib3 が段数を 5 に制限している
- 極小メンバー: gzip の 1 バイトのメンバー 600,000 個(回線 12.6 MB)は 1.9 秒で、復号後 600,000 B、全バイトが `A` で正しかった(データの重複なし)
- 対照: 上限なしの全量読み(`preload_content=True`)は、256 MiB の gzip でピーク RSS 532 MiB。上限が必要
- 2.8.0 と 2.8.1 は同じ結果だった。**今回の攻撃形では、2.8.1 の修正(複数メンバーの gzip が繰り返す問題)は再現できなかった**。観測だけでは `>=2.8.1` の必要性を裏づけられないが、CHANGES の Security 項目があるため、下限を上げる推奨は維持してよい
- **R5 の未確認が解けた**: urllib3 2.8.1 の既定の `Accept-Encoding` は `identity`。圧縮を要求しないが、サーバが `Content-Encoding` を返したときは復号される。`make_headers(accept_encoding=True)` は `gzip,deflate`。要求するかは CW-U-13 で決める(どちらでも展開後の上限は守れる)

未確認: `read()`(`amt` なし)の挙動、負の chunk size など他の攻撃形、br・zstd(未導入)。`Content-Length` は圧縮後の長さなので、展開後の大きさの事前判定にそのまま使えない(推測)。展開後を数える方式が必要。

## V3: 総所要時間の期限の超過幅 → 条件つき

観測した事実(`v3.py`・`v3b.py`・`v3c.py`。期限 5 秒、子プロセスごとに SIGALRM で強制中断する上限を付けた):

1. **R5 の記述の見直しが必要: `read(amt)` と `stream(amt)` は、少しずつ届く応答でブロックする**。1 バイト/0.2 秒で届く応答に `resp.read(1024)` を呼ぶと、15〜25 秒の強制中断までブロックし続けた(Content-Length あり、chunked、HTTPS のいずれも同じ。`stream(1024)` の 1 回分も同じ)。原因は推測: `amt` バイトが貯まるまで受信を繰り返し、受信ごとに read タイムアウトが更新されるため、チャンクごとの期限確認に戻れない。R5 8 章の「`read(amt)`・`stream(amt)` のチャンクごとに残り時間を確かめる」は、そのままでは成立しない
2. **`read1(amt)` なら期限確認が効く**: 受信 1 回で返る。超過幅は、バイト間隔が read タイムアウト未満なら間隔の長さ以内。間隔 0.2 秒で +0.08〜0.10 秒、0.9 秒で +0.42〜0.43 秒(read タイムアウト 1・3・10 秒のどれでも同じ)、2.5 秒(read タイムアウト 3・10 秒)で +0.01 秒。間隔が read タイムアウト以上なら、read タイムアウトの時点で `ReadTimeoutError`(期限より早い)。最悪の超過は、おおむね `min(read タイムアウト, バイト間隔)`。R5 の見積り「期限 + read タイムアウト」と整合する
3. **超過を 0 にする方法(条件つき)**: 毎回の `read1` の前に、公開属性の `resp.connection.sock.settimeout(min(read タイムアウト, 残り時間))` を設定すると、超過は +0.00 秒(HTTP・TLS とも)。ただし期限の時点で `ReadTimeoutError` として出るので、期限切れとして扱う必要がある。`Timeout(read=...)` を静的に 10 秒にすると、本文が止まったときに期限 5 秒に対して +5.0 秒(10.01 秒)。ヘッダ前に止まる応答は、`Timeout(read=min(r, 残り))` を `urlopen` に渡せば 5.0 秒で止まった(`r=10` でも)
4. **想定外: 応答ヘッダを 1 バイトずつ送られると、`urlopen` が戻らない**: 1 バイト/0.2 秒でヘッダを送るサーバに `Timeout(read=3)` で `urlopen` すると、25 秒の強制中断まで戻らなかった(受信ごとに read タイムアウトが更新されるためと推測)。チャンクごとの確認では止められず、別スレッドの監視が要る
5. **別スレッドの監視(`threading.Timer` で `sock.shutdown`)は実現できる**: 低水準の `urllib3.connection.HTTPConnection` で接続を自分で持ち、期限に Timer でソケットを `shutdown` した。ヘッダを 1 バイトずつ送る応答は 5.01 秒で止まった(+0.01 秒)。本文を 1 バイトずつ送る応答は、`read(1024)` のブロックも `read1` も 5.01 秒で止まった(後者は `ProtocolError: IncompleteRead`)。注意点:
   - ヘッダの途中で切ると、http.client は 200 の応答を成功扱いで返した(`status=200`、本文 0 バイト、EOF)。Connector は「期限で打ち切った」というフラグを自分で持ち、成功扱いにしてはいけない
   - `HTTPConnectionPool` は応答の前にソケットを公開しない。ソケットを取るには、低水準の `HTTPConnection` / `HTTPSConnection` を使うか、プールの非公開メソッドを使う
   - TLS での監視は未確認(推測では同じ)
   - 別スレッドからの `close()` は、interface の「同じ Connector への呼び出しは Job Runner のスレッドだけ」(module R9)の対象外にできるかが論点。Connector 内部だけの補助スレッドで、Connector のメソッドは呼ばない形なら規則に反しない(推測。D2 で判断)
6. 接続タイムアウト: accept しないローカルのリスナーのバックログを満杯にして接続を保留させた(外部には通信していない)。`Timeout(connect=1)`・`Timeout(connect=2)` で、それぞれ 1.01 秒・2.01 秒に `ConnectTimeoutError`。設定値どおりに止まる

未確認: 名前解決の期限(V8。対象外)。gzip 復号と `read1` の組み合わせでの超過幅。TLS ハンドシェイク中に止まる場合(接続タイムアウトの範囲か)。

## V4: 文字コードの決定順序と Indexer の BeautifulSoup の挙動 → 可能(条件つき)

観測した事実(`v4.py`・`v4b.py`・`v4_lib.py`。サンプル本文は依頼どおり。「～」は U+FF5E として扱い、各符号化で表現できない文字は落とした):

### A. Python コーデックの差

| バイト・文字 | shift_jis | cp932 |
|---|---|---|
| 0x8160 | U+301C(波ダッシュ) | U+FF5E(全角チルダ) |
| 0xB1B2B3(半角カナ ｱｲｳ) | U+FF71 U+FF72 U+FF73 | 同じ |
| 0x8740(① NEC 行 13) | エラー | U+2460 |
| 0xFBFC(髙、IBM 拡張) | エラー | U+9AD9 |
| 0xEDC4(NEC 選定 IBM 拡張) | エラー | U+F929 |
| 0x81CA | U+00AC | U+FFE2 |
| 0x8191 | U+00A2 | U+FFE0 |
| 0xF040(私用領域) | エラー | U+E000 |
| 0x5C・0x7E | ASCII のまま | ASCII のまま |

- 符号化側: U+FF5E は `shift_jis`・`euc_jp` で不可、`cp932` は 0x8160。U+301C はどれも可で、`shift_jis` は 0x8160、`euc_jp` は A1C1。①・髙 は `shift_jis`・`euc_jp`・`iso2022_jp(_ext)` で不可
- 波ダッシュ: R3 で二次資料のみだった「`shift_jis` が U+301C」を実機で確認した
- 半角カナ: `iso2022_jp` は ESC ( I を復号できずエラー。`iso2022_jp_ext` は復号・符号化できる(ｱ → `1b2849311b2842`)。ISO-2022-JP を扱うなら `iso2022_jp_ext` を使う案でよい
- ラベル表の案(`v4_lib.LABEL_TO_CODEC`): Shift_JIS 系のラベルはすべて `cp932`、EUC-JP 系は `euc_jp`、ISO-2022-JP は `iso2022_jp_ext`。案のコーデック名はすべて `codecs.lookup` で解決できた。Python に生で渡すと `LookupError` になるラベル: `windows-31j`・`x-sjis`・`x-euc-jp`・`cseucpkdfmtjapanese`・`unicode-1-1-utf-8`・`ucs-2`(自前の表が必要)。生で渡すと別のコーデックになるラベル: `shift_jis`・`sjis`・`csshiftjis` は `shift_jis` に、`iso-2022-jp` は `iso2022_jp` に解決される(①・髙・半角カナで問題が出る)

### B. R5 の決定順序の検証用実装

凡例: OK=期待どおり、OK*=波ダッシュが U+FF5E になっただけ、ERR=復号失敗、ESC=ESC シーケンス残り。V-a は規格どおり(候補が決まったらその厳密復号を行い、失敗は失敗とする)。

| 符号化 | (i) HTTP charset | (ii) metaのみ | (iii) 宣言なし | (iv) HTTPが誤り | (iv') HTTP誤り+meta正 |
|---|---|---|---|---|---|
| utf-8 | OK | OK | OK | ERR | OK |
| utf-8(BOM) | OK | OK | OK | OK | OK |
| shift_jis | OK* | OK* | OK* | ERR | OK* |
| cp932 | OK | OK | OK | ERR | OK |
| euc-jp | OK | OK | **ERR** | ERR | **ERR** |
| iso-2022-jp | OK | OK | **ESC** | ESC | **ESC** |
| utf-16(BOM) | OK | OK | OK | OK | OK |

- (iv) の ERR は、HTTP charset が誤っていて厳密復号が失敗した結果。(iv') の OK は、誤ったラベルが候補から外れて meta または既定値に落ちたため
- (iii) のラベルなし EUC-JP は、cp932 の厳密復号が失敗して ERR
- V-b(V-a に 2 つの規則を足したもの。規則 1: 厳密復号に失敗したら次の候補へ進む。規則 2: 既定値の前に、ESC を含む 7 ビット列を ISO-2022-JP として試す)の結果: (iv) の誤ラベルは ERR が OK に変わった(utf-8・shift_jis・cp932)。ラベルなしの ISO-2022-JP は OK になった
- **残る問題**: HTTP が `utf-8` と誤っていて実体が ISO-2022-JP のときは ESC が残る(ISO-2022-JP のバイト列は UTF-8 として有効で、復号に失敗しない)。ラベルなしのときの ESC 規則は、HTTP・meta の宣言より前に適用する必要がある。ラベルなし EUC-JP は ERR のまま
- BOM は、HTTP が誤っていても優先された

### C. 現行 Indexer の `decode_text`(`decoding.py` の手順を再現。宣言は見ない)

| 符号化 | 結果 |
|---|---|
| utf-8 / utf-8(BOM) | OK |
| cp932 | OK |
| shift_jis | OK*(①・髙 はサンプルから落ちている) |
| euc-jp | None(読めない扱い) |
| utf-16(BOM) | None |
| iso-2022-jp | **ESC 残りの文字化け** |

- ISO-2022-JP は 7 ビットのため `utf-8-sig` の厳密復号で通ってしまい、本文が `\x1b$B8!:w...\x1b(I123\x1b(B...` のまま返った(R3 の解釈が実測で確認できた)
- EUC-JP: 数百字・短文の 10 件はすべて None(索引化されず、文字化けにはならない)。**ただし、かなだけの短文は文字化けのまま通る**: かな中心の EUC-JP の 6 件のうち 4 件が文字化けのまま通った(例: 'ひらがなとカタカナ'、'ありがとうございます'、'データベース'、'ユーザーの登録')。残り 2 件は None。cp932 では半角カナの列として読めてしまうためと推測する
- CP932 の本文は 11/11 件 OK(V5 のコーパス)

### D. Indexer の `BeautifulSoup(html_str, "lxml")`

- 復号済みの `str` なら、次のいずれでも本文は正しく抽出され、meta は悪さをしなかった: `<meta charset=shift_jis>`・`<meta charset=euc-jp>`・`<meta charset=iso-2022-jp>`、`<meta http-equiv=Content-Type content="...charset=EUC-JP">`、`<?xml ... encoding="Shift_JIS"?>`(`ParserRejectedMarkup` にもならなかった)
- **`bytes` を渡すと壊れる**: `<meta charset=shift_jis>` を含む bytes を `BeautifulSoup(bytes, "lxml")` に渡すと `original_encoding=shift_jis` になり、`get_text()` が**空文字列**になった(①・髙 を含む cp932 の bytes、嘘の宣言の UTF-8 bytes でも同じ)。meta なしなら、cp932 の bytes はコードポイントが U+301C に化ける(U+FF5E ではない)が読める
- したがって、**「Connector で UTF-8 に変換して送る」方式でも、meta が元の宣言のまま残る HTML を bytes で渡すと、本文が空になる危険がある**。現行の Indexer は `str` で渡すので安全。変換方式を採るなら、Indexer が `str` で受ける形を保つか、meta を除くことが要る。I-44 の判断(D1)に効く

### E. meta の書き方と prescan(簡易な正規表現による実装)

- 引用符なし、大文字、単引用符、`http-equiv` の 2 通りの属性順、HTTP の引用符つき charset は OK。未知のラベル(`x-unknown`)の HTTP charset は無視され meta に進んだ。先頭 1024 バイトの外の meta は見つからず既定値に進んだ
- **コメント内の偽の meta**(`<!-- <meta charset=utf-8> -->`)を拾って誤判定した。正規表現の簡易実装では不十分で、実装時は HTML 仕様の prescan(コメントを飛ばす)に従う

## V5: charset-normalizer の実測(I-44 の判断材料) → 参考値

charset-normalizer 3.5.2(比較: 3.5.3)。判定の基準は、検出された名前で復号して原文が一致すること。コーパス(`corpus.py`)は短文 6 件(1 件はサンプル文)、数百字 5 件、ASCII の多い HTML 3 件。符号化は UTF-8、CP932、EUC-JP、ISO-2022-JP(ext で符号化)、UTF-16(BOM)。**件数が少ないので、精度ではなく傾向として読む**。

| 本文の種類 | 符号化 | 件数 | CN: 正解 | CN: 誤判定 | 現行Indexer: OK | Indexer: None | Indexer: ESC |
|---|---|---|---|---|---|---|---|
| サンプル1文 | cp932 | 1 | 1 | 0 | 1 | 0 | 0 |
| サンプル1文 | euc-jp | 1 | 1 | 0 | 0 | 1 | 0 |
| 短文(20-40字) | euc-jp | 5 | **3** | **2** | 0 | 5 | 0 |
| 短文 | cp932 / iso-2022-jp / utf-8 / utf-16 | 各5 | 各5 | 0 | cp932・utf-8 は5 | iso-2022-jp は0 | iso-2022-jp は5 |
| 数百字 | 全符号化 | 各5 | 各5 | 0 | cp932・utf-8 は5 | euc-jp・utf-16 は5 | iso-2022-jp は5 |
| ASCII の多い HTML | cp932 | 3 | **2** | **1** | 3 | 0 | 0 |
| ASCII の多い HTML | euc-jp | 3 | **2** | **1** | 0 | 3 | 0 |

- 誤判定の傾向: 短い EUC-JP が cp949(韓国語)・shift_jis_2004・cp874(3.5.3 のみ)に誤判定。ASCII の多い HTML は CP932 を cp1252、EUC-JP を cp949 に誤判定。かな中心の短文の EUC-JP は big5・cp949 に誤判定(6 件中 3 件が正解)。3.5.3 では短文の EUC-JP が 3.5.2 より 1 件多く誤判定(正解 2/5)
- 半角カナの多い CP932 は正しく判定された。同じ半角カナ列を EUC-JP にすると cp949 に誤判定され、現行 Indexer はそれを文字化けのまま通す
- **信頼度は当てにならない**: 旧 API `detect()` の `confidence` は、誤判定でも 1.0 になることが多かった(cp949 に誤判定されたケースも 1.0)。chaos は 0.0〜0.05 でほぼ一定、coherence はほぼ 0。言語判定も誤りがあった。誤判定を避ける閾値の根拠にならない
- 所要時間: 通常の本文で 1 回あたり 0.07〜0.9 ms(中央値)、ASCII の多い 1.3KB の HTML で約 5 ms。コストは問題にならない
- ISO-2022-JP と UTF-16(BOM)はすべて正しく判定された
- I-44 への示唆(検証者の解釈): 現行 Indexer は、UTF-8・CP932・BOM なしの ISO-2022-JP 以外では、「読めない扱い」になる場合と、「文字化けのまま索引化」になる場合がある(後者はかな中心の短い EUC-JP)。ISO-2022-JP の ESC 規則は、判定ライブラリなしで解決できる。ラベルなしの EUC-JP は、charset-normalizer でも短文で誤判定する(ライブラリを入れても完全には解決しない)。判定ライブラリなし + ESC 規則で大半は足りるが、ラベルなしの EUC-JP の扱いは、実サイトの実態(未確認)を見て決める

## R5 の推奨を見直す箇所

1. **R5 8 章「1 リクエストの期限」**: 「`read(amt)`・`stream(amt)` のチャンクごとに残り時間を確かめる」を、`read1(amt)` に直す。超過幅を小さくするなら、毎回 `resp.connection.sock.settimeout(min(r, 残り))` を足す。ヘッダを 1 バイトずつ送る応答まで防ぐなら、別スレッドの Timer + `sock.shutdown` が要り、低水準の `HTTPConnection` / `HTTPSConnection` を使う設計になる。V1 の `HTTPSConnectionPool` の方式との整合は未検証(低水準の `HTTPSConnection(host=ip, server_hostname=..., ca_certs=...)` で同じ TLS 検証ができるかは確かめていない)
2. **R5 6 章の文字コード**: 決定順序と自前のラベル表は動く。ISO-2022-JP の ESC 規則を、HTTP・meta の宣言より前に置くことを検討する。prescan は HTML 仕様の実装が必要(正規表現の簡易実装は、コメント内の偽 meta を拾った)。ラベル表は `shift_jis` 系を `cp932` に、ISO-2022-JP を `iso2022_jp_ext` にする案でよい
3. **R5 1 章の `Accept-Encoding`**: 既定値は `identity` だった
4. **展開後サイズの上限**: `read` のループで十分。Content-Encoding の段数は urllib3 が 5 に制限するので、6 段は `DecodeError`(エラー分類に入れる)

## D2 に効く判断事項(検証者の指摘)

- 期限の方式(`read1` のみ / 動的 `settimeout` / Timer による別スレッド監視)と、取り消しの方式 A・B・C の組み合わせ(CW-U-16、CI-U-9)
- ヘッダが 1 バイトずつ来る応答(slow loris)をどこまで防ぐか。防ぐなら、Timer 方式と「期限で打ち切った」フラグが要る
- `assert_hostname=False` を使わない(設計書への明記)
- テストの「名前解決なし」の判定は、ホスト名での `getaddrinfo` 呼び出しの数で行う(IP の数値の呼び出しは起こる)
- 変換方式(I-44)では、meta が元の宣言のまま残る HTML を bytes で BeautifulSoup に渡すと本文が空になる。`str` で渡すことを前提にする

## 設計に効く想定外の事実(まとめ)

- `read(amt)`・`stream(amt)` は、少しずつ届く応答でブロックする(V3)
- ヘッダを 1 バイトずつ送ると `urlopen` が戻らない(V3)
- 2.8.0 と 2.8.1 の挙動の差は、今回の攻撃形では観測できなかった(V2)
- urllib3 は IP のときも `getaddrinfo` を数値で呼ぶ(V1)
- 現行 Indexer は、かな中心の短い EUC-JP を文字化けのまま索引化する(V4)
- `confidence` は誤判定でも 1.0 になる(V5)
- bytes + meta(shift_jis)で BeautifulSoup の本文が空になる(V4)

## 後片付けの確認(検証者の報告)

- 起動したサーバ・待ち受けは各スクリプトの終了時に停止した。`ps aux | grep -E "r6-poc|server\.py"` は 0 件
- リポジトリは変更していない(`git status --short` は `?? agent_tasks/20261217_create_web_connector/` のみ。検証前から存在)
- `/tmp` は使っていない。Docker は使っていない。外部サイトへの接続はしていない(PyPI からのインストールのみ)

## 未対応事項・提案(検証者)

- V4 の簡易 prescan は HTML 仕様の完全な実装ではない。実装フェーズで仕様どおりの prescan を作り、コメント内の meta などを単体テストに入れる
- V3 の別スレッド監視は HTTP のみで検証した。TLS と、低水準 `HTTPSConnection` での IP 固定は、D2 の前に追加検証するか、実装フェーズで確かめるかを判断する
- 社内サイトの文字コードの実態(EUC-JP・ISO-2022-JP がどれだけあるか)は検証できなかった。ユーザーへの確認事項として残る
