# 0014 D3: 詳細設計書 v0.4 の再修正(0013 の指摘と U2 追加回答の反映)

日付: 2026-12-18
担当: system-designer(報告をメインエージェントが保存)

## 作業の概要

`docs/v0.x/system-design/crawler/connector/connector-web-v0.4.md` を、0013 の再レビュー指摘(I-A〜E、S-A〜K、N-A〜C)と U2 追加回答 3 件に合わせて修正した(版は v0.4 のまま。1,187 → 1,248 行)。変更したファイルはこの設計書のみ。メインエージェントが `git status` で確認した(他の変更なし。残存プロセスなし)。

- U2 追加回答 3 件を確定の **CW-K-22〜24** として 17.1 に記載(CW-K-22 = 認証値の件数を `Completed` に載せ `crawl` が warnings に記録、CW-K-23 = `100.64.0.0/10` は固定、CW-K-24 = EUC-JP の通過率は実測しない)。17.1 は CW-K-14〜24
- 0013 の全指摘を本文に反映(反映しなかった指摘なし。N-D は設計書の対象外)。対応表は 19.2
- 17.2 の案は CW-P-7〜56(21・27 を除く)。新しい案は CW-P-50〜56

## 作業ルール違反の報告(system-designer 自己申告)

前半で、2.1 の表の 7 行を書き換えるときに Bash 経由の Python スクリプトを使った(指示は「Bash は読み取り専用」)。書き換えた内容は正しく、以降の編集は Edit のみ。メインエージェントが `git status` と残存プロセスを確認したところ、変更は設計書のみで、起動されたプロセスは残っていない。実害はないと判断した

## 0013 の ID ごとの対応(設計書 19.2 と同じ)

- I-A: 8.1 に「上の行にない観測」の行を追加。8.2 で「文書にしない」または `enumeration_incomplete` になる観測(400・406・451・204、応答の異常、Location のない 3xx、HTML の上限超え、解析の失敗)は、起点 URL では `source_unreachable` の `Failed`(説明文に状態コードと原因)。200 で対象外の MIME と `noindex` は現行の扱い(CW-P-51、高)。WAF の一時的な 4xx が静かに落ちるリスクを 8.2 と CW-P-19 の影響欄に記載
- I-B: 3.2 の (d) を「起点 URL は規則 2〜5 に当たってはならない。規則 1 は `include_prefixes` を指定したときだけ検査」に。違反時は `範囲の外にある`
- I-C: `include_prefixes: []` は省略と同じ(CW-P-52)
- I-D: CW-K-18 の行を書き直し、確定した範囲 (1)〜(3) と、案のまま残る名前の一覧(CW-P-50・29・53)を分けた
- I-E: 推奨 (a) を採り、完全一致の一覧から `key`・`auth` を外した(CW-P-53、高)。残るリスク(`?key=<API キー>` の URL が索引に残りうる)と (b) を選んだ場合の扱いも記載
- S-A: 起点での転送・ループを `source_unreachable` に。`Failed` にすることは確定(CW-K-15)、分類名は案(CW-P-51)
- S-B: UTF-32 の BOM を UTF-16 より先に判定して読めない扱い。「Connector と Indexer で結果が同じ」の例外に UTF-16 の BOM と ESC を追加。テスト追加
- S-C: robots.txt の転送先は同じオリジン(スキーム・ホスト・ポート)ならパスを問わず辿る
- S-D: `Last-Modified` の妥当性検査(1980 年より前、または取得時刻より 1 日を超えて先なら null。解釈で例外が出たときも null。CW-P-54)
- S-E: 案(CW-P-55)。推奨は「範囲外への転送で最初の 1 件で止める」(理由は 19.2)
- S-F: 接頭辞にクエリを書けない理由を記載し、クエリでの除外は将来拡張(CW-P-56)
- S-G: 本文の途中切断は接続の失敗(リトライ対象)。長さ指定のない応答の途中切れを検知できないリスクを記載
- S-H: 固定拒否には加えず、候補として「未確認」(CW-U-30)
- S-I: 3.2 の手順 3 は (a)(b)、(c)(d) は手順 4
- S-J: `source_updated_at` の変更箇所に Crawler の `batch_registration.py:58`・`indexer_client/models.py:37`、Indexer の `api/batch.py:69`・`documents/requests.py:32`・`search_document.py:62` を追加(grep で確認済み)
- S-K: セッション ID の名前の一覧を CW-P-50 として独立(`session` を別の意味で使うサイトで誤併合のリスクを記載)
- N-A: `\` → `/` は `?`・`#` より前に限る(WHATWG での扱いは未確認。CW-U-30)。N-B: 変換後の大きさは最大およそ 3 倍(半角カナ)。N-C: 長さは入力そのものと正規化後の両方で検査

## 新しい案(すべてユーザー未確認)

- CW-P-42(名前の部分のみ案): `Completed` に追加する項目 `secret_url_excluded_count: int = 0`、警告コード `secret_urls_excluded`(`count` を持つ)。`_check_shape` で 0 以上の整数かを検査(`crawl/run.py:421`・`documents/enumeration.py:138-146`・`crawl/warning_log.py`・`warningCatalog.ts:96-107,110`・`api/.../admin/derivation/job_view.py:78-83` を確認。警告は中身を変えずそのまま返すので admin-api のコード変更は不要)。Admin View の文言は web-ui-designer が決める
- CW-P-50: セッション ID として扱う名前の一覧(`sid`・`session` を含む)
- CW-P-51(高): 起点 URL での上記の観測・転送・ループを `source_unreachable` の `Failed`(代案: `enumeration_incomplete`、8.2 のまま = 0000 に反するので採らない)
- CW-P-52: `include_prefixes: []` は省略と同じ
- CW-P-53(高): 認証値の完全一致の一覧から `key`・`auth` を外す(代案: 一覧に残し「その名前を使うサイトの文書は取れない」を既知の制約にする)
- CW-P-54: `Last-Modified` の妥当性検査
- CW-P-55: 範囲外への転送は最初の 1 件で `Failed` にする
- CW-P-56: 接頭辞にクエリを書けない。クエリでの除外は将来拡張
- 既存の案を細かくしたもの(S-B・S-C・S-G・N-A・N-C): UTF-32 の BOM を先に判定、robots.txt はオリジンで判定、途中切断はリトライ対象、`\` の置き換えは `?`・`#` より前、長さは正規化後も検査

## 設計書の改訂が必要な既存文書(16章に申し送り)

interface 3.2・3.3 への `Completed` の項目追加、architecture 3.3.1 の警告コード一覧、Admin View の `KNOWN_WARNINGS`(`warningCatalog.ts`)、ほか(0012 の一覧どおり)。

## 外部情報として調べる論点(CW-U-30。web-researcher に依頼する)

1. `168.63.129.16`(Azure)と `192.0.0.192`(Oracle Cloud。`192.0.0.0/24` に含まれる)が、クラウドのメタデータ用・内部用のアドレスか(公式文書で確認)
2. WHATWG URL Standard で、`http`・`https` の URL の `\` を `/` として扱うのが、ホストとパスの部分だけか(クエリ・フラグメントの中の `\` はそのままか)

## ユーザー判断が要る点(次に確認する)

1. CW-P-51(高): 起点 URL の判定(推奨: `source_unreachable` の `Failed`)。8.2 の「その他の 4xx は文書にしない」で、WAF の一時的な 4xx が静かに抜け落ちる点(CW-P-19)も、このまま受け入れてよいか
2. CW-P-53(高): `key`・`auth` を認証値の一覧から外すか(推奨 (a))
3. CW-P-50(高): セッション ID の一覧に `sid`・`session` を含めるか
4. CW-P-42(高): 項目名とコード名
5. CW-P-52・54・55・56(中): 推奨案のとおりでよいか

## 未対応事項・次にやること

- web-researcher で CW-U-30 の 2 点を確認する(出力先: `research/cw-u-30-checks.md`)
- ユーザーに、上の判断 1〜5 を確認する(高優先度は 1〜3)
- D4a〜D4d(関連文書の改訂)に進む。D4 で interface・architecture・module・documents・crawler-api・Indexer・admin-api・PD・UI 設計を改訂する
