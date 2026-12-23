# 0012 D3: 詳細設計書 v0.4 の修正(0010 の指摘と U2 の回答の反映)

日付: 2026-12-18
担当: system-designer(報告をメインエージェントが保存)

## 作業の概要

`docs/v0.x/system-design/crawler/connector/connector-web-v0.4.md` を、0010 のレビュー指摘全件・0011 の U2 回答 8 件・外部情報(`research/d2-followup-checks.md`)に従って修正した(版は v0.4 のまま。ユーザー確認前のため。947 行 → 1,187 行)。0010 の指摘に反映しなかったものはない(対応表は設計書 19章)。変更したファイルはこの設計書のみ。

## 構成の主な変更

- U2 の回答 8 件を **CW-K-14〜21(確定)** として記載。元の CW-P との対応は 17.1。CW-P-21(`source_updated_at`)と CW-P-27(取り消し)は全体が確定になったので案の一覧から外した
- 17章を「17.1 確定」「17.2 案」に分け、案の一覧の正本にした(2.1・16章・18.3 は ID の参照のみ)
- 4.3(同梱 compose の既定)を新設。19章(0010 の指摘との対応表)を追加
- 新しい案: CW-P-38〜49。未決: CW-U-26〜29。CW-U-21・25 は書き直し

## 新しい案(すべてユーザー未確認)

- CW-P-38 `ConnectorInterrupted` の通し方: 4 つの変換箇所(`registry.py:27,31`・`documents/enumeration.py:104`・`documents/fetching.py:51`・`crawl/run.py:391`)はすべて共通の `converting_unexpected_errors`(`interface/errors.py:116-129`)を通る。この関数が `ConnectorInterrupted` を変換せずに通す(1 か所の変更)。取得中は `FetchStage` が `ConnectorError` だけをリトライ・スキップ記録の対象にするので、スキップ記録・連続スキップに入らない。最終的に `crawl/executor.py` の `_end_abnormally` で `check(LOCAL_CHECKS)` に変換(取り消し → `cancelled`、喪失 → `lock_lost`、どちらでもなければ `internal_error`)。代案は各場所で変換
- CW-P-39 期限の数え方: 要求の開始から数え、ソケットを作った直後(ハンドシェイクの前)に `DeadlineGuard` に登録。反映の遅れの上限は `request_deadline` + 1 秒。urllib3 の内部 API(`_new_conn` 相当の上書き)に依存。できない場合の上限(名前解決 + 接続 + ハンドシェイク(上限なし)+ 期限)も 11.3 に記載
- CW-P-40 既定の `include_prefixes`: 最後のセグメントに `.` がなければディレクトリとみなす(誤りの向きが「狭すぎる」)。欠点: 拡張子のないページを起点にすると狭くなる(Admin View で案内)。代案は `include_prefixes` 必須
- CW-P-41 IPv6 の埋め込み: 射影・6to4・NAT64 の既知の接頭辞は埋め込まれた IPv4 を取り出して検査。`64:ff9b:1::/48`・Teredo・IPv4 互換は固定で拒否
- CW-P-43 cp1252 は外す(推奨): 最後の候補に置くとほぼ何でも復号できて、「復号できなければバイト列のまま送る」(CW-K-21 の 2)が働かない
- CW-P-44 EUC-JP の NEC・IBM 拡張文字は対処しない(該当ページは `extract_failed`)
- CW-P-45 HTML の解析: `meta refresh` はリンク扱い。解析の打ち切りは `Failed`。lxml には UTF-8 のバイト列と `encoding="utf-8"` を渡す
- CW-P-46 名前解決はデーモンスレッド(残る数に上限 4)。`ThreadPoolExecutor` は終了を待たせるので使わない。複数アドレスは返った順に 1 つずつ試し、接続の待ちは合計で `connect_timeout_seconds`
- CW-P-47 `source_updated_at` が null のとき、Crawler は項目を送らない(`url`・`path` と同じ)。Indexer は任意で受け、検索インデックスに書かない。`is_unchanged` は `previous.get(name) == candidate.get(name)`(`search_document.py:93-98`)で比べるので、判定の式は変えずに済む
- CW-P-48 compose: 現在の `deploy/compose/compose.yaml` には `networks:` の定義がない。既定のネットワークに固定のサブネットを定義し、1 つの変数から `LORELEY_CRAWLER_WEB_DENIED_NETWORKS` にも同じ値を渡す。IT ではテスト用サーバを別のネットワークに置き、拒否の動作をテストする
- CW-P-49 依存の版: urllib3 `>=2.8.1,<3`、lxml `>=6.2.1,<7`、protego `>=0.7,<0.8` を Crawler だけに入れる。Indexer・api の lock(urllib3 2.8.0、lxml 6.1.3)は別 Issue にする案(G2 で決める)
- その他: 3.2 で検査の順序と「最初の 1 件だけ報告する」を契約にした(FS と同じ)。`max_pages` は範囲内 URL の最初の要求ごとに 1。`size_hint` は変換後の大きさを超えて見積もらない値だけ返す。10.2 で例外の文字列・traceback をログに出さないことを明記(クエリを伏せるフィルタは足さない。秘密を含む URL は要求しないため)

## ユーザー判断が要る点(新規)

1. **CW-P-42(interface の変更を伴う)**: U2 回答 5 の「認証値の件数を warnings に出す」は、今の interface では実現できない(`Completed` は項目を持たず(`interface/models.py:44-49`)、`warnings` は `crawl` が `warning_log.py` で書く)。推奨: `Completed` に件数を載せ、`crawl` が `warnings` に記録(interface・crawl・Admin View の変更)。代案: ログだけに出す。`Failed` にする案は採らない(署名つきのリンクが 1 つあるだけで毎回失敗し、`exclude_prefixes` はクエリを書けないので除けない)
2. **CW-U-29**: 固定拒否の `100.64.0.0/10`(確定済み)を社内網に使う環境(キャリアグレード NAT の内側、Tailscale などの VPN(推測))では、その範囲の社内サイトに届かなくなる。選択肢: 固定のままか、`WebSettings` で固定の拒否から外せるようにするか
3. **CW-U-27**: 宣言のない EUC-JP が cp932 で通ってしまう割合の実測が要るか(公開の一次情報なし)

## 新たに分かった影響範囲

- Admin View: `source_updated_at` は「値があるはずの項目」の表(`apps/web/src/admin/lib/expectedFields.ts:73,89`)に入っていて、null は「読み取れません」と表示される。表から外す改訂を 16章に追加。admin-api v0.6 の 907・909 行も「なければ null」に直す対象
- デプロイの順序: 古い Indexer は `source_updated_at` を省いたバッチを 400 で拒否する。デプロイは Indexer を先に、戻すときは Crawler を先に(15章)
- 残る危険: セッション ID に `sid` を含めたので、`sid` を別の意味(サイト ID など)で使うサイトでは別のページが 1 件にまとまる(10.1 に記載)

## 未確認(設計書が未確認と明記)

Docker の既定のサブネットの割り当てとネットワーク作り直しの要否、urllib3 2.8.1 で既存テストが通るか、`_new_conn` の上書き、Linux での `shutdown`、lxml の打ち切りの見え方、IBM 拡張が `euc_jp` で失敗すること(外部情報の解釈)、Indexer で「〜」と「～」がどう扱われるか、`ThreadPoolExecutor` の終了待ち(3.12。推測)、Tailscale が 100.64/10 を使うこと(推測)、PUT /sources の実際の応答(I-49)。web-researcher に回す論点候補: (a) urllib3 2.8.x の `HTTPSConnection` で `_new_conn` を上書きする方法(公開か非公開か)とハンドシェイク中の `shutdown` の挙動、(b) Python 3.12 の `ThreadPoolExecutor` のスレッドが終了時の join 対象になるか

## 未対応事項・次にやること

- document-reviewer で再レビュー(重点: 11.3 の `ConnectorInterrupted` の流れが実コード(`fetch_stage.py`・`executor.py`)と合うか、9.2・16章の null 化の影響範囲の漏れ、9.5 の「Connector と Indexer で結果が同じ」の導出と cp1252 を外す判断、4.1 の導出表と 3.2 の検査順序の整合、17章の区分(確定の水増しがないか。CW-K-18 の warnings の実現性)、19章の網羅性)
- 上の「ユーザー判断」3 件をユーザーに確認する。残りの案 CW-P-7〜49 は、再レビュー後に U3 以降で確認する
