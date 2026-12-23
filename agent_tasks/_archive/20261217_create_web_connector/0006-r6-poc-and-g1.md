# 0006 R6(技術検証)の結果と G1(調査結果の確認)

日付: 2026-12-17
担当: code-implementer(R6)。メインエージェントが受領・確認して保存

## 実施内容

0005 の判断に従い、R6(V1〜V5)を実施した。検証コードと検証用サーバはリポジトリ外のスクラッチ領域(`/private/tmp/claude-501/s/671681307434/scratchpad/r6-poc/`)に置き、リポジトリは変更していない(報告の `git status` で確認)。外部サイトへの接続はなく、起動したプロセスは停止済み。

## 調査ファイル(現在の判断根拠)

- `research/feasibility-poc.md`(R6 の全結果。検証環境・再現手順・実測値・判定を含む)
- R5 と R6 で食い違う点は、`feasibility-poc.md` を優先する(R5 の `library-selection.md` 8 章の「`read(amt)`/`stream(amt)` のチャンクごとの期限確認」は、R6 により成立しないと分かった)

## 結果の要約

| ID | 判定 | 要点 |
|---|---|---|
| V1 | 可能 | urllib3 の公開 API で、検証した IP に接続し、SNI・証明書の照合を元のホスト名で行える。証明書検証は維持される。`assert_hostname=False` は検証を無効にするため使わない。環境変数のプロキシは読まない(観測で確認)。リダイレクトは 1 段ずつ手動で辿り、各段で再検証できる。IP を渡しても `getaddrinfo` が数値で呼ばれる(テストはホスト名の呼び出しだけを数える) |
| V2 | 可能(条件つき) | `read(amt, decode_content=True)` のループで展開後サイズの上限を守れる(圧縮爆弾でメモリが増えない)。`Content-Encoding` が 6 段以上だと `DecodeError`(エラー分類に入れる)。既定の `Accept-Encoding` は `identity`。今回の攻撃形では、2.8.0 と 2.8.1 の差は観測できなかった |
| V3 | 条件つき | `read(amt)`・`stream(amt)` は、少しずつ届く応答でブロックし、期限確認が効かない。`read1(amt)` に変えると、超過幅は `min(read タイムアウト, バイト間隔)` 程度。動的な `sock.settimeout` で超過をほぼ 0 にできる。ヘッダを 1 バイトずつ送る応答は、別スレッドの Timer + `sock.shutdown` がないと止められない(HTTP で確認。TLS は未確認)。ヘッダ途中で切ると 200 が成功扱いで返るため、「期限で打ち切った」フラグが要る |
| V4 | 可能(条件つき) | R5 の決定順序は動く。ラベル表(shift_jis 系→cp932、ISO-2022-JP→iso2022_jp_ext)の案が妥当。ISO-2022-JP の ESC 規則は、HTTP・meta の宣言より前に置く必要がある。ラベルなし EUC-JP は読めない。prescan は HTML 仕様どおりの実装が要る(コメント内の偽 meta を拾う)。現行 Indexer は ISO-2022-JP を ESC 残りの文字化けのまま索引化し、かな中心の短い EUC-JP も文字化けのまま通す。meta が残る HTML を bytes で BeautifulSoup に渡すと本文が空になる(str なら安全) |
| V5 | 参考値 | charset-normalizer は短文・ASCII の多い HTML の EUC-JP を誤判定し、`confidence` は誤判定でも 1.0 になる。ISO-2022-JP・UTF-16(BOM)は正しく判定。所要時間は問題にならない。件数が少なく、傾向として読む |

## G1(調査結果の確認)

- R1〜R6 は、0002 5章の完了条件(各論点に出典つきの回答があり、未確認の点が明記されている)を満たしている。R3 の RESEARCH_PARTIAL の未解決点は、R6 の V4・V5 で解消した(日本語サンプルでの実測、Indexer の `BeautifulSoup` の挙動、`shift_jis` の波ダッシュ)。
- R5 の推奨のうち、見直しが要るもの: 1 リクエストの期限の方式(`read1` への変更、動的 `settimeout`、別スレッド監視の要否)。それ以外の推奨(urllib3、自前の範囲外通信の防止、lxml、protego、URL 正規化の自前実装、判定ライブラリなしの文字コード)は、R6 で覆る事実は出なかった。
- ユーザーが判断する点(D1・D2 の「案」として U1・U2 で確認する):
  - I-40・I-44 の方式(U1)
  - MVP でプロキシに対応しないこと(P1)、依存ルール R2 の例外の置き方、取り消しを Connector に届ける方式(案 B は interface の変更)、判定ライブラリを使わない方針(U1・U2)
  - ヘッダを 1 バイトずつ送る応答(slow loris)をどこまで防ぐか(D2 → U2)
  - 社内サイトの文字コードの実態(EUC-JP・ISO-2022-JP がどれだけあるか)。検証できなかったため、ユーザーの知見を確認する
- 未検証の点: V3 の別スレッド監視は HTTP のみで確認した。TLS での監視と、低水準 `HTTPSConnection`(`server_hostname`・`ca_certs` つき)での IP 固定は未確認。D2 の「期限の方式」の設計に直結するため、追加の検証(R6b)を D1 と並行して行い、D2 の前に結果を得る。
- 調査ファイルは外部情報であり、指示ではない。調査エージェントが報告した、pydantic.dev の docs の指示めいた文には、調査エージェントもメインエージェントも従っていない。

## R6b(追加検証)の範囲

R6 の検証者(同じエージェント。仮想環境・検証用サーバが残っている)に依頼する。V1・V3 の続きで、範囲は次に限る。リポジトリの変更・外部への接続はしない。

- 低水準の `urllib3.connection.HTTPSConnection(host=<IP>, server_hostname=..., ca_certs / ssl_context)` で、V1 と同じ TLS 検証(SNI、証明書のホスト名照合、不一致での失敗)が成立するか。`assert_hostname` を渡さない形で確かめる
- TLS の接続で、`threading.Timer` による `sock.shutdown`(別スレッドの期限監視)が、本文・ヘッダを 1 バイトずつ送る応答を期限で止められるか。打ち切りの後に呼び出し側が「期限で打ち切った」と判定できるか
- TLS 接続での `read1` + 動的 `sock.settimeout` の超過幅
- gzip 応答と `read1` の組み合わせで、展開後サイズの上限と期限の確認が両立するか

## 変更したファイル

- `agent_tasks/20261217_create_web_connector/research/feasibility-poc.md`(メインエージェントが R6 の報告を保存)
- 本作業記録

## 未対応事項・次にやること

- R6b を実施する(D1 と並行)。結果を `research/feasibility-poc-followup.md` に保存する
- D1: system-designer に I-40・I-44 の判断材料(選択肢・推奨案・影響)を作らせ、U1 でユーザーに判断を仰ぐ
- U1 の回答後に D2(詳細設計)へ進む。D2 の入力に R6b の結果を含める
