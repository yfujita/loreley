# 0009 D2: Web Connector 詳細設計書の起草

日付: 2026-12-17
担当: system-designer(報告をメインエージェントが保存)

## 実施内容

system-designer が `docs/v0.x/system-design/crawler/connector/connector-web-v0.4.md`(新規、v0.4、前版 v0.3、18章、947行)を起草した。変更したのはこのファイルだけ(`git status` で確認: 未追跡は本ファイルとタスクディレクトリのみ)。他の設計書・コード・agent_tasks 配下は書き換えていない。

## 設計書の構成

冒頭(版・改訂の要点・凡例・ID 体系・関連文書)/ 1 位置づけと範囲 / 2 CW-U 一覧と I-40〜44・CI-U への回答 / 3 設定(`connector_config` の項目表、検証と固定文の表、`WebSettings`、認証の将来の互換)/ 4 範囲の定義と外向き通信の防御 / 5 URL 正規化(版 1)と同一性 / 6 列挙(幅優先、対象外の拡張子、robots、サイトマップ、上限とトラップ、内容の再利用、規模の見積もり)/ 7 HTTP 通信(urllib3 の低水準 API、ペーシング、タイムアウトと DeadlineGuard、リトライ (a) の数値、リダイレクト、TLS)/ 8 判定表 / 9 メタデータと原本(`source_updated_at`、MIME、文字コード変換 B、サイトの上限)/ 10 秘密情報 / 11 取り消しとスレッド(A/B/C の比較、R9 との整合)/ 12 モジュール構成・dependency_rules・ライブラリ・レジストリ / 13 テスト / 14 MVP と将来拡張 / 15 ロールバック / 16 他文書への追従改訂の一覧と I-45〜49 / 17 案の一覧(優先度順)/ 18 確認状況(CW-K・CW-P・CW-U-21〜25)

## CW-U-1〜20 の状態(設計書 2.1)

- 案(方針あり): 1, 2, 3, 5, 9, 10, 11, 13, 14, 15, 16, 17, 18, 19, 20
- 案(方式は確定済み、数値などが案): 7(CW-K-8)、8(CW-K-7)、12(CW-K-9・10)
- 確定済み(対象外): 6(認証)
- 将来拡張(案): 4(サイトマップ)
- 実装時に確かめる未決を新規採番: CW-U-21(TLS ハンドシェイク中の期限)、22(Linux での shutdown)、23(名前解決スレッドの上限)、24(Indexer の title の上限)、25(protego の版、urllib3 の ERROR ログ、read1 の早すぎる b"")

確定済みの判断(認証なし、I-40 (a)、429 のペーシング扱い、I-44 案 B、判定ライブラリ不使用)は CW-K-6〜13 として引用された。新しく置かれた判断 CW-P-7〜37 はすべてユーザー未確認の「案」で、U2 で確認が要る。

## 高優先度の案(設計書 17章。推奨は system-designer の案)

1. CW-P-27 取り消しの方式: 推奨 (B) `create` にキーワード専用の `interrupt: Callable[[], bool]` を足し、例外 `ConnectorInterrupted` を追加(**interface・architecture・module の変更。I-45**)。(A) 待ちの上限だけ、(C) 別スレッドから `close()`(R9 違反で不採用)。反映の遅れを 1 要求の期限(120 秒)+ 1 秒以内に抑えられる。FS は引数を受け取って無視する
2. CW-P-19 判定表: 範囲内の 401・403 は `Failed`、500 はリトライせず `Failed`、範囲外への転送とリダイレクトのループは文書にしない、HTML が上限を超えたら `Failed`。403 が続くページがあると毎回失敗し、管理者が `exclude_prefixes` で除く必要がある
3. CW-P-21 `Last-Modified` がないときの `source_updated_at`: 推奨 固定値 1970-01-01T00:00:00Z(取得時刻だと毎回 `updated` になる。interface を変えて None を許す案もある)。Admin View に 1970 と表示される
4. CW-P-24 文字コード変換 B の欠点への対処(U2 で再確認): 復号できないときは受信したバイト列をそのまま送る(Indexer が `extract_failed`)。latin1/windows-1252 系の宣言は UTF-8 を先に試す(WHATWG との差)。meta の古い宣言は残す。Indexer が str で解析する前提を明記し、Indexer に回帰テストを足す
5. CW-P-25 サイズの上限: 推奨 変換後で判定する(CP932 の本文は最大約 1.5 倍になり `oversize` が増えうる)
6. CW-P-16 robots: 推奨 既定で従い、`obey_robots` で無効化できる。取得できない robots.txt は「範囲外」でなく `Failed`
7. CW-P-29 秘密情報: 固定の名前リストと接尾辞に一致するクエリを持つ URL は範囲外にする。ログと failure_detail ではクエリを `?…` に伏せる
8. CW-P-10 外向き通信の防御: ループバック・リンクローカル(169.254/16 を含む)は固定で拒否し、プライベート IP は許す。推奨 `denied_networks` は既定で空にし README で推奨設定を示す(既定のままだと同じ Docker ネットワークの OpenSearch・Indexer に届く)
9. CW-P-11・12 URL: 正規化は RFC 3986 の範囲だけ(版 1)、2,048 バイト超の URL は辿らない、`external_id` はリダイレクト後の最終 URL、canonical は使わない、リダイレクトは 5 回まで
10. CW-P-20 上限: `max_pages`(既定 10,000)に達したら `Failed`。深さと時間の上限は置かない
11. CW-P-18 リトライ (a) の数値: 3 回、`Retry-After` の上限 120 秒(超えたら尽きたものとする)、500 は対象外、1 回の列挙全体で 100 回まで

中優先度: CW-P-8(設定項目と固定文)、35(`login_url_prefixes`)、26(内容の保持 32 MiB)、17(ペーシング 1 秒)、28(タイムアウト 10/30/120 秒、接続は再利用しない)、31(通信を `connectors/web/` に持つ=R2 の例外。urllib3・lxml・protego)、32(`WebSettings` と社内 CA)、33(プロキシなし)、7(create は通信しない)、15(サイトマップなし)、9(範囲の定義、`include_prefixes` は置き換えの形)、37(ロールバック)。低優先度: 13, 14, 22, 23, 30, 34, 36。

## 他文書への追従改訂の一覧(設計書 16章。D4 の入力)

- interface: 3.1・CI-P-5 の I-40 (a) の例外(確定)、3.2 の `interrupt` と `ConnectorInterrupted`(I-45。案)、5.4・7章の「変換後を原本とする」注記(I-46)、9・11章の CI-U 回答
- architecture: 6.1・6.2 の (a) の例外(I-48)、4.6・4.7 の `ConnectorInterrupted` の扱い、11章、13.8
- module-structure: `connectors/web/` 追加、R2 の例外、R5、CM-U-8 の回答、CM-P-7 の改訂、2.2・R9 の補助スレッドの注記(I-47)
- decisions v0.5: 要約。Indexer: コードは変えない(str で解析する前提の明記と回帰テストの追加)
- admin-api: `"web"` の記述。Admin View: `web.ts`、`serverErrors.ts` の固定文の照合(設計書 3.2 の表)、`fromSettings.test.ts` の `'web'` を未対応とするテストの更新、置き換えの形の説明、1970 の表示。UI デザイン仕様: sources-v0.3 とモック
- PD v0.22: 4.1・8.4 で Web を MVP に入れる(D4c。ユーザー判断)。README: `LORELEY_CRAWLER_WEB_*`、社内 CA、`denied_networks`、定期起動と TTL の目安、ロールバック、起点を変えたときの注意。CI: `ci_changes.py`
- **既存コードの問題(I-49。推測、未確認)**: 登録されていない connector_type のソースを PUT で更新すると、`validate_connector_config` の ValueError(`sources/validation.py:139-141`)が 500 になる見込み。本タスクの範囲で直すかはユーザー判断(スコープ外の既存機能の改善にあたる可能性がある。要件定義の「Web Connector の実装に直接関係しない既存機能の改善」はスコープ外)

## 設計者が挙げた、レビューで見てほしい点(D3 の重点)

- 8.2 の判定表が CW-P-2(判定できなければ Failed)と矛盾しないか。特に「範囲外への転送を文書にしない」「ループを文書にしない」が誤削除の危険に当たらないか
- 6.3: robots.txt が取得できないとき Failed にすることと、RFC 9309 からの意図的な逸脱(範囲外への転送を辿らない)
- 9.5・9.6: 案 B の欠点 1〜5 への対処が十分か。interface 5.4・7章との整合
- 11章: 案 (B) が interface・architecture・R9 と矛盾しないか(`ConnectorInterrupted` は ConnectorError ではない。保護ラッパが connector_internal_error に変換しないこと)
- 4.1: 対象 MIME の固定集合が CI-P-16 に反しないという導出(FS の CFS-K-3 との類推)
- 6.6 の保持領域は architecture 4.6 のチャンクの順序を前提にしている
- 3.2 の固定文の表が Admin View の照合の契約として使えるか。FS の固定文との重複
- 区分: 確定(CW-K-6〜13)が 0001・0008 の範囲を超えていないか。特に CW-K-9 は「方向として採用」で、U2 での再確認が前提

## 設計者の置いた仮定・注意

- 0001 の「前提として置く事項」(数千ページ)と制約をユーザー確定扱いにし、CW-K-12・13 として引用した
- CA-U-19 (a) と CI-U-4 は「承認済みの案」として扱い、CW-K には入れていない
- `http-client-and-html-parsing.md`(R1)は読まず、R5 の要約に依拠した。6.7 と 3.1 の見積もりは推測で、実測していない

## 外部情報の確認が要る論点(web-researcher へ)

- protego の現行版と、pyproject に書く版の範囲(CW-U-25)
- urllib3 >=2.8.1 を下限にする根拠の再確認(R5・R6 の記載に依存)
- urllib3 が ERROR レベルのログに URL(クエリを含む)を出すか(CW-U-25)
- Python の `euc_jp` と WHATWG の EUC-JP デコーダの差(CP51932 / eucJP-ms の拡張文字)
- 宣言なしの EUC-JP が cp932 として厳密に復号「できてしまう」割合(I-44 の残るリスクの見積もり)

## 変更したファイル

- `docs/v0.x/system-design/crawler/connector/connector-web-v0.4.md`(新規)
- 本作業記録

## 未対応事項・次にやること

- D3: document-reviewer で設計書をレビューする(上の重点を指定)。並行して、web-researcher で外部情報の論点を確認する
- レビューの Critical / Important を system-designer が修正し、再レビューする(D3 の完了条件)
- U2: 17章の高優先度の案(特に CW-P-27 の interface 変更、CW-P-19、21、24、25、16、10、I-49 の扱い)をユーザーに確認する
- D4: 16章の一覧に沿って関連文書を改訂する
