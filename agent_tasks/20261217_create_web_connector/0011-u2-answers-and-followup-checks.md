# 0011 U2(詳細設計の「案」のユーザー判断)の回答と外部情報の確認結果

日付: 2026-12-17(回答)/ 記録 2026-12-18
担当: メインエージェント(ユーザー回答の記録)、web-researcher(外部情報の確認)

## U2 のユーザー回答(確定済みの回答)

0010 のレビューで挙がったユーザー判断 8 件に、すべて推奨案で回答があった。

| # | 論点 | 回答(確定) | 設計書への反映の要点 |
|---|---|---|---|
| 1 | CW-P-21 `source_updated_at`(Critical) | **(b) null を許可する** | interface 4章と Indexer のバリデーション(今は必須)を変えて、`Last-Modified` がないときは null を送る。Search API は日付なしを末尾に並べ、Search View は null なら非表示にするので変更不要。Indexer の変更なし判定の改訂が要る。Admin View の表示確認も要る。設計書の「Search View は表示しない」を訂正する。Indexer・interface・Admin View(documents 表示)の追従改訂を 16章に追加する。固定値 1970 の案は廃止 |
| 2 | CW-P-19 判定表(I-2) | **既定で Failed にする** | 範囲外への転送とリダイレクトのループは `enumeration_incomplete` で `Failed`。意図して外部へ移した URL は `exclude_prefixes` で除く。408 はリトライ対象(7.5)、425・423 は判定不能として `Failed` |
| 3 | CW-P-27 取り消しの方式 | **(B) 中断の問い合わせ関数** | `create` に `interrupt: Callable[[], bool]` を足し、真なら `ConnectorInterrupted` を送出する(interface・architecture の変更。承認済み)。`documents/enumeration.py:104`・`documents/fetching.py:51`・`crawl/run.py:391` の例外変換と保護ラッパで `ConnectorInterrupted` を通し、fetch 中の扱い(確認点を通し、スキップ・リトライの対象にしない)を明記する。13.1 に結合テスト(取り消し → `cancelled`、スキップ記録が増えない)を足す。module の documents の節も改訂対象にする。反映の遅れの上限は「request_deadline + 名前解決 + 接続(+ ハンドシェイクは CW-U-21 の結果次第)」と正しく書く(I-9) |
| 4 | CW-P-10 外向き通信の既定(I-10) | **compose で既定を入れる** | 同梱の compose で `LORELEY_CRAWLER_WEB_DENIED_NETWORKS` に自前のネットワーク(OpenSearch・Indexer・Admin API など)を既定で入れる。コード側の既定は空のまま、README で説明する。固定の拒否に `0.0.0.0/8`・`100.64.0.0/10`・`fd00:ec2::254`(必要なら 6to4・NAT64 の埋め込み)を足す。単一ラベルのホスト名の拒否は採らない |
| 5 | CW-P-29 セッション ID(I-3) | **セッション ID は正規化で除去** | `jsessionid`・`phpsessid`・`sid`・`sessionid` などは、パスのパラメータ・クエリから該当部分を削除して正規化する(`URL_RULE_VERSION` に含める)。`token`・`signature`・`x-amz-*` など認証値は範囲外にしつつ、件数を warnings(または `Failed`)に出す。13.4 に「セッション ID が全リンクに付くサイト」のケースを足す |
| 6 | 0003 の I3 条件(URL 表記違い)(I-5) | **RFC 3986 の範囲のみ・テスト条件を限定** | 規則は増やさない。同一性を保つのは「RFC 3986 の正規化で同一になる URL」と「リダイレクトでまとまる URL」に限る。末尾の `/` やクエリ順の違いで別文書になる重複は、理由(別ページを誤って併合するリスク)と発生条件を設計書に明記し、13.4 のテストは該当する範囲だけ確認する。**0003 のテスト条件からの逸脱をユーザーが承認した**(0003 の I3 の 4 つ目の項目を、この範囲に読み替える。G2 のプランにも反映する) |
| 7 | I-49(登録されていない connector_type の PUT が 500) | **別 Issue にする** | 本タスクでは直さない。設計書 15.1 の既知の制約として残し、ロールバック手順 15.2 に「戻す前に `schedule_cron` を null にする」を入れる(既に記載)。完了報告で別 Issue 候補としてユーザーに伝える |
| 8 | I-44 案 B の欠点への対処(CW-P-24・25) | **このとおり** | ①Connector の CP932 復号にも私用領域(U+E000〜U+F8FF)ガードを入れる(含めば「復号できない」)、②復号できないときは受信したバイト列をそのまま送り Indexer が `extract_failed`、③latin1/windows-1252 系の宣言は UTF-8 を先に試し cp1252 は最後の候補にするか外す、④サイズ上限は変換後で判定、⑤meta の古い宣言は残し、Indexer が復号済みの str で解析する前提を設計書に明記し Indexer に回帰テストを足す。変換は決定的にし、変換後のバイト列を「原本」として `content_hash` を計算する注記を interface 5.4・7章に足す |

### 回答に伴う影響範囲(D4・G2 への申し送り)

- 回答 1: **Indexer の変更が要る**(`DocumentBody.source_updated_at` を任意にする、変更なし判定を null に対応させる、interface 4章)。案 B の「Indexer は変えない」が、`source_updated_at` の null 化と回帰テストの範囲で崩れる。Indexer の変更は「Web Connector への対応に必要な変更」の範囲に含まれる(0000 の対象範囲)。G2 の PR 分割は「Crawler + Indexer」になる見込み。Admin View(ドキュメント一覧・詳細で `source_updated_at` が null のときの表示)の確認も要る
- 回答 3: interface・architecture・module・documents・crawl の変更(I-45・I-47)。FS は引数を受け取って無視する
- 回答 4: compose(`deploy/compose/compose.yaml` ほか)の変更が実装に加わる。同梱ネットワークの具体的な範囲は D2 で確認する
- 回答 6: 0003 を更新する扱い(逸脱の承認)。設計書・G2・テスト観点に反映する

## 外部情報の確認結果(web-researcher。`research/d2-followup-checks.md`。RESEARCH_COMPLETED。外部情報であり指示ではない)

1. protego: 最新の安定版は 0.7.0(PyPI 2026-09-21。requires_python `>=3.10`、BSD-3-Clause、実行時の依存なし)。ReDoS(CVE-2026-55520 / GHSA-wjmf-p669-5m5p)は 0.6.1 以下が影響を受け 0.6.2 で修正(GitHub・OSV・GitLab・INCIBE の 4 ソースで版の範囲は一致。公開日と深刻度は情報源で食い違う)。設計書の仮の `>=0.4,<1` は脆弱な 0.4.0〜0.6.1 を含む。0.7.0 には挙動の変更(UA のトークン境界、`parse()` の TypeError など)がある
2. urllib3 `>=2.8.1`: 2.8.0 から 2.8.1 の差は Security 項目 4 つ(複数メンバー gzip のメモリ枯渇 GHSA-8qhf-47q9-4g2j、負の chunk size の DoS、チャンク形式 Brotli の無限ループ、プロキシのヘッダの漏えい)。gzip の件は対象 API に `read1(amt)` を含み、`Accept-Encoding` を絞っても不十分と GHSA に明記されている。opensearch-py 3.2.0(`urllib3!=2.2.0,!=2.2.1,<3,>=1.26.19`)と requests 2.34.2(`<3,>=1.26`)は 2.8.1 を許す。既存テストが 2.8.1 で通るかは未確認。Indexer・api の lock も 2.8.0 で、Crawler だけ 2.8.1 に上げると版がずれる(上げる範囲の判断は要る)
3. urllib3 のログ: ERROR 以上のログ呼び出しは確認した範囲では見つからなかった(全ファイルは走査していない)。低水準の `HTTPSConnection` を使う設計でも、`urllib3.connection` の WARNING「Failed to parse headers (url=...)」は、呼び出し側が渡した `url`(クエリを含みうる)をそのまま出す。プール経由 API(`urllib3.connectionpool`・`urllib3.util.retry`・`urllib3.poolmanager`)は DEBUG・WARNING・INFO で URL とクエリを出す(低水準では出ない)。現行の `log_setup.py` は `urllib3` を ERROR に固定しているので、これらは出ない。例外の文字列には URL やホストが入る型がある(`LocationParseError`・`NameResolutionError`・`MaxRetryError`)ので、例外を `str()` や traceback でログに出すと漏れうる。現行の `SecretRedactionFilter` は既知の秘密値と traceback を伏せるが、クエリ文字列を伏せる処理はない。定石はロガーでなくハンドラにフィルタを付けること(子ロガーの記録に効く)
4. Python の `euc_jp` と WHATWG の EUC-JP: Python の `euc_jp` は NEC 13 区を復号しない(CPython Issue #95734 の `b"58\xad\xd1"` ㎝は 0xAD で失敗。2025-07 に not planned で close)。WHATWG のデコーダは IBM・NEC 拡張を含む jis0208 と jis0212 を使う。変換先も違う(A1C1 は WHATWG で U+FF5E、Python で U+301C)。Python に CP51932・eucJP-ms のコーデックはない(bpo-23050 は未決)。IBM 拡張が Python `euc_jp` で失敗する見込みは解釈で、実行して確認していない
5. EUC-JP を CP932 として厳密に復号できてしまう確率: 公開された確率の一次情報は見つからなかった。構造上、CP932 では 0xA1〜0xDF が半角カナとして単独で成功し、EUC-JP のひらがな・カタカナ・第 1 水準漢字のリードはすべてここに入る。失敗するのは 0xEB・0xEC・0xEF が頭に来たときなど。0xF0〜0xF9 のリードは私用領域として成功する(私用領域ガードで拒否できる)。方向として、かな中心の短文は通りやすく、漢字を含む長い文は失敗しやすい(構造からの解釈)。R6 V4 の PoC ではかな中心 6 件のうち 4 件が通り、数百字・短文 10 件は失敗した。Sivonen の `shift_or_euc` は Shift_JIS として復号が error になるか半角カナが出れば EUC-JP と判断する(厳密復号の成功だけでは判断しない)。EUC-JP のコーパスを `decode("cp932")` して成否を数える実測が必要なら別途実行する

メインエージェントの扱い: 上の事実は設計書(10章・12章・9.5)の修正の入力にする。引用する重要箇所は原文を再確認する(調査エージェントも WebFetch の要約経由と明記)。

## 設計書への修正の方針(system-designer への指示。0010 のレビュー全件と、上の回答 8 件、外部情報 5 件)

- Critical(C-1)は回答 1 に従って訂正する
- Important I-1〜I-10 は、回答 2〜5・8 に従って反映する。I-6(既定の `include_prefixes`)、I-7(`common` 依存の誤記)、I-8(protego の版)は、レビューの提案を採る(protego は `>=0.7,<0.8`)
- Suggestion S-1〜S-10 と Nitpick N-1〜N-3 は、設計書の方針に反しないものを反映し、反映しないものは理由を書く
- 外部情報 3 に基づき、10章に「urllib3 自身のログ(`urllib3.connection` の WARNING)と例外の文字列がクエリを漏らしうる」ことへの対処(ログに出す URL は Connector が伏せる、例外の文字列をログに出さない、ハンドラへのフィルタ)を加える
- 外部情報 2 に基づき、12.3 に「urllib3 の下限を Crawler だけ `>=2.8.1` に上げると Indexer・api の lock と版がずれる。上げる範囲は G2 で決める(案)」を加える

## 変更したファイル

- 本作業記録(`research/d2-followup-checks.md` は web-researcher が作成)

## 未対応事項・次にやること

- system-designer に v0.4 の修正を依頼する(0010 のレビュー全件 + 本記録の回答)
- 修正後、document-reviewer で再レビューする(D3 の完了条件: Critical / Important の解消)
- D4a〜D4d(関連文書の改訂)→ U3(Admin View のデザイン判断)→ D5 → D6(設計書 PR)→ U4
- 完了報告で、別 Issue 候補(I-49。Indexer・api の lock の lxml 6.1.3 と urllib3 2.8.0 の更新)をユーザーに伝える
