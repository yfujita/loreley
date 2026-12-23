# 0008 U1(I-40・I-44 のユーザー判断)の回答と R6b(追加検証)の結果

日付: 2026-12-17
担当: メインエージェント(ユーザー回答の記録)、code-implementer(R6b)

## U1 のユーザー回答(確定済みの回答)

| 質問 | ユーザーの回答 | 扱い |
|---|---|---|
| Q-40-1(I-40) | (a) Connector 内で上限付きリトライ | **確定**。interface の CI-P-5 と architecture 6.1 に、列挙中の HTTP 取得に限る例外を追記する。尽きたら従来どおり列挙の `Failed`。FS・共通処理は変えない。数値と待ちの上限、取り消しとの組み合わせは D2 で決める |
| Q-40-2(429) | この方針でよい | **確定**。`Retry-After` はホストごとの「次の要求を送ってよい時刻」としてペーシングに反映し、上限を置く(値は D2)。列挙中の 429 は (a) のリトライ対象。取得時の 429 は従来どおり `fetch_transient` で Crawler のリトライに任せる。interface は変えない |
| Q-44-1(I-44) | 「Connector 側の責務として、文字コード UTF-8 で Indexer に渡すではどう?」(選択肢の「その他」) | **方向として採用: 案 B**(Connector が UTF-8 に変換して送る)。推奨の A1 ではなく、ユーザーが示した案。問いかけの形だったため、B の欠点(下記)を D2 の設計に織り込み、設計の承認(U2)で、欠点と対処を再確認する |
| Q-44-2(実態) | UTF-8・Shift_JIS が大半 | 事実として記録。EUC-JP・ISO-2022-JP は少数と見る(宣言の有無は未確認) |
| Q-44-3(判定ライブラリ) | ライブラリ不使用 | **確定**。判定ライブラリ(charset-normalizer など)は MVP では使わない(K71 と同じ) |

### I-44 を案 B とした場合の要点(0007 の比較より。D2 で設計に織り込む)

- 変わらないもの: Indexer のコード・設計(K71 は変えない)。Indexer の変更は「Web Connector への対応に必要な変更に限る」範囲に収まり、むしろ変更なしで済む。FS の挙動も変わらない(FS の EUC-JP・ISO-2022-JP の制約は残る。今回のスコープ外)
- 欠点と、D2 で決める対処:
  1. 「原本」の意味が変換後になる: `content_hash` は送るバイト列全体の SHA-256(interface 5.4)なので、変換後のバイト列のハッシュになる。変換が決定的であれば、再クロールで変わらない(同一性は保たれる)。interface 5.4・7章(CI-P-3)に「Web では変換後を原本とする」注記が要る
  2. サイズ上限の測る対象がずれる: Connector の上限は受信バイト数(圧縮後ではなく展開後)、Indexer の上限は変換後。CP932 → UTF-8 で最大約 1.5 倍(推測)。どちらで上限を決めるか、余裕をどう持つかを D2 で決める
  3. 誤った復号のまま UTF-8 にすると元のバイト列が失われる。復号できなかったときの扱い(原本のまま送り Indexer に任せる / 取得失敗として扱う / 文書だけスキップ)を D2 で決める。「復号できなければ原本のまま送る」は D1 の案。Indexer 側で読めなければ `extract_failed` になる
  4. meta の古い宣言(`<meta charset=shift_jis>` など)が変換後の HTML に残る: Indexer が復号済みの `str` で BeautifulSoup に渡す現行の経路では安全(R6 V4 D)。bytes で渡すと本文が空になる。Indexer の経路が `str` であることを前提として設計書に記録する(必要なら Indexer 側に回帰テストを足すかを D2 で判断)
  5. Connector 側にも文字コードの決定順序(BOM → HTTP charset → meta prescan → ESC → 既定値)と、WHATWG ラベルから Python コーデック名への自前表、HTML 仕様どおりの prescan(コメント内の偽 meta を拾わない)が要る(R6 V4 の結果。実装は Crawler 側)
- 社内サイトの文字コードは UTF-8・Shift_JIS が大半なので、B の「復号できないとき」の割合は小さい見込み

## R6b(追加検証)の結果

調査ファイル: `research/feasibility-poc-followup.md`(R6 の続き。実測)。リポジトリは変更していない。

| ID | 判定 | 要点 |
|---|---|---|
| B1 | 可能 | 低水準 `HTTPSConnection` でも V1 と同じ IP 固定と TLS 検証が成立する。`preload_content=False` を必ず渡す(既定は True で本文を全部読む) |
| B2 | 可能 | TLS でも、Timer による `sock.shutdown` で、ヘッダ・本文を 1 バイトずつ送る応答を期限ちょうどで止められた。ヘッダ途中の切断は、TLS では `BrokenPipeError`、HTTP では 200 が成功扱いで返る。例外・戻り値では判定せず、Timer が立てるフラグで判定する |
| B3 | 可能 | TLS でも `read1` + 動的 `settimeout` の超過幅は 0.00 秒。期限切れと read タイムアウトは `monotonic()` で区別する |
| B4 | 条件つき | 速い圧縮爆弾は即時に止まる。圧縮データが遅く届く応答では、`read1` が内部で複数回受信して戻らず、`settimeout` だけでは期限を守れない。Timer が要る |
| B5 | 可能(条件つき) | ロックで直列化した `DeadlineGuard` では、競合による例外・ハングはなかった。ロックなしでは Timer スレッドに `AttributeError` が出た |

検証者の最小の推奨案(すべて案。D2 で決める): 低水準 `HTTPSConnection`/`HTTPConnection` + `read1` + `DeadlineGuard`(Timer + `sock.shutdown`、フラグ判定)。展開後サイズは `read1(amt, decode_content=True)` のループで数える。R5 8 章の `read(amt)`/`stream(amt)` は `read1` + Timer に直す。

D2 が決めること: Timer(Connector 内部の補助スレッド)が module R9(「同じ Connector への呼び出しは Job Runner のスレッドだけ」)に反しないか(Connector のメソッドを呼ばず内部ソケットだけを触る形なら反しない見込み)、接続の再利用(キープアライブ)の方式、ハンドシェイク中・名前解決中の期限(未確認)。

未検証: Linux での `shutdown` の挙動(本番の Crawler コンテナは Linux。実装フェーズの IT で確認する)、実サイトの TLS(中間 CA、TLS 1.2)、HTTP/2、プロキシ、ハンドシェイク中にバイトを 1 つずつ送られる場合、`read1` の早すぎる `b""`。

## 確定した判断の累計(設計書に反映する。D2・D4 の入力)

- I-40: (a)。CI-P-5 と architecture 6.1 に例外を追記する(interface・architecture の変更。ユーザー承認済み)
- 429・`Retry-After`: ペーシング扱い(上限あり)。取得時の再送は Crawler のリトライのまま
- I-44: Connector が UTF-8 に変換して送る(案 B)。判定ライブラリは使わない。欠点への対処は D2 で設計し、U2 で再確認する
- 認証: スコープ外(0001)
- PR: 設計書 PR(マージ=承認)→ 実装は別 PR(0001)
- 改訂する文書: system-design に加え PD と UI デザイン仕様(0001)

## 変更したファイル

- `agent_tasks/20261217_create_web_connector/research/feasibility-poc-followup.md`(メインエージェントが R6b の報告を保存)
- 本作業記録

## 未対応事項・次にやること

- D2: system-designer が Web Connector の詳細設計(新しい版の設計書)を起草する。CW-U-1〜20 の対応方針または見送る理由、判定表、設定項目、モジュール構成、テスト観点、将来拡張の区分、ロールバック手順(0003)を含める。ユーザー判断が要る点は「案」の一覧にする
- D3: document-reviewer でレビュー → U2 で「案」を確認
