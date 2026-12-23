# 0005 R5(ライブラリ・方式の選定)の結果と R6 実施の判断

日付: 2026-12-17
担当: tech-advisor(R5)。メインエージェントが受領・確認して保存

## 実施内容

R1〜R4(0004)と、プロジェクトの現状(コード・依存・依存ルール)を踏まえて、tech-advisor が Web Connector のライブラリ・方式の推奨案を作成した。

## 調査ファイル(現在の判断根拠)

- `research/library-selection.md`(RESEARCH_COMPLETED)。外部情報・推奨であり、承認済みの仕様ではない。以下は報告の要約で、後続の判断根拠は同ファイルを正とする。なお、メインエージェントは同ファイルの全文をまだ精読していない(D1・D2 の入力にする前に、該当節を読む)。

## 推奨の要約(項目ごと。すべて「案」。設計書で確定するまで承認済みとして扱わない)

1. HTTP クライアント: urllib3(既に本番依存。下限を `>=2.8.1,<3` に上げる)。`retries=False`・`redirect=False` で、既存の Indexer クライアントと同じ使い方。IP に接続して SNI・証明書の照合を元のホスト名で行う方法が公式文書にある。httpx2 は 2 番手(IP を固定する口が公開されていない、`trust_env`・Cookie・INFO ログの無効化が要る)。
2. 範囲外通信の防止: 自前実装。名前解決は 1 回だけ行い、全アドレスを `ipaddress` で検証し、`HTTPSConnectionPool(<IP>, server_hostname=host)` で接続する。リダイレクトは 1 段ごとに再検証する。プロキシは MVP では使わない(P1)。将来の拡張は P2(ホスト名の許可リストだけ守り、IP の検証はプロキシの ACL に委ねる)。P3 は推奨しない。
3. HTML パーサ: lxml(`>=6.2.1,<7`)を Crawler に追加する。`<base>`(最初の href つきだけ)・meta robots・rel・canonical は自前で判定する。代替案は標準の html.parser。
4. robots.txt: protego(`>=0.7,<0.8`)。取得・キャッシュ・失敗時の扱いは Connector が実装する。
5. URL 正規化: `urllib.parse` で自前実装(RFC 3986 の構文ベース・スキームベースの規則だけ。クエリの並び替え・パラメータ除去はしない)。規則に版の定数を持たせ、ゴールデンテストで出力を固定する(CW-K-5)。w3lib・url-normalize は推奨しない。
6. 文字コード: MVP は判定ライブラリを使わない。BOM → HTTP charset → meta prescan(1024 バイト)→ 既定値(現行 Indexer と同じ UTF-8 → CP932 の厳密な復号)。WHATWG ラベルから Python コーデック名への対応表は自前。判定ライブラリが必要になった場合の候補は charset-normalizer(MIT、すでに推移的な依存)のみ。
7. IT のテスト用サーバ: 標準ライブラリだけの小さな Python サーバを Crawler と同じベースイメージで動かし、`compose.test.yaml` に追加する。状態を持つ障害注入ができる。単体テストは既存の `tests/fakes/local_http_server.py` を使う。
8. 全体タイムアウトと取り消し: 実現できる。期限をチャンクごとに確認し、最悪の超過を「期限 + read タイムアウト」に抑える。名前解決はワーカースレッドで期限付きに待つ。取り消しを `next()` の中に届ける方式は 3 案(A: `next()` のブロック時間の上限、B: `create` で取り消しの合図を渡す=interface の変更、C: 別スレッドからの `close()`=module R9 に反するため非推奨)。決定は D2・CI-U-9。

## 追加・変更が要る依存と規則(案)

- urllib3 の下限を `>=2.8.1` に上げる(本番、MIT、既存)。protego `>=0.7,<0.8` を追加(本番、BSD-3)。lxml `>=6.2.1,<7` を追加(本番、BSD-3。Indexer と同系統)。charset-normalizer・httpx2 の本番昇格・URL/SSRF のライブラリは追加しない。
- `apps/crawler/tests/architecture/dependency_rules.py`: `_SUB_MODULES` に connectors の web を追加し、`ALLOWED` に `connectors.web` → `{connectors.interface}` を追加(connectors のレジストリと main にも足す)。`EXTERNAL_LIBRARY_OWNERS["urllib3"]` に `connectors.web` を追加する。module-structure の R2(外部システムへのアクセスは infrastructure に限る)の例外を書き足す必要がある。推奨は FS と同じく Connector が直接アクセスする形。infrastructure に分ける案は R5 の変更になる。

## ユーザー判断が要る点(R5 の指摘。D1・D2 の「案」としてユーザーに確認する)

- MVP でプロキシに対応しないこと(P1)の可否(CW-U-19)
- 依存ルール R2 の例外として `connectors.web` に urllib3 を許すか、infrastructure に分けるか
- 取り消しを Connector の中に届ける方式。B を選ぶと interface の変更になる(CI-U-9)
- 判定ライブラリを使わない方針の可否(D1 の I-44 の判断と一緒に決める)

## R6(技術検証)の要否の判断: 実施する

判断: **実施する**(0003 の定義に従い、設計判断に必要な実現可能性の確認に限る)。

理由: R5 が必要とした V1〜V4 は、設計書の承認後に「実現できない」と分かると、設計書の再改訂になる。特に V1(urllib3 で IP に接続し、SNI・証明書の照合を元のホスト名で行えるか)は、範囲外通信の防止の設計の前提である。V4(文字コード)は、D1 の I-44 の判断材料になる。V5 は、I-44 の判断で判定ライブラリを検討する可能性があるため、一緒に含める。

| ID | 確認する内容 |
|---|---|
| V1 | urllib3 で IP に接続し、`server_hostname` と社内 CA の context を指定したとき、SNI・証明書の照合・名前解決なしが成り立つか。環境変数のプロキシを読まないこと(公式文書に明言がなく、読み取りによる判断)も確かめる |
| V2 | urllib3 2.8.1 の `read(amt)` で、gzip の爆弾(複数メンバー)と deflate の展開後サイズを抑えられるか |
| V3 | 少しずつ返す応答に対して、期限の超過幅がどれだけになるか |
| V4 | 日本語サンプル(UTF-8・Shift_JIS・CP932・EUC-JP・ISO-2022-JP、meta のみ指定、charset の誤指定)で、決定順序とラベル対応表が期待どおりに動くか。Indexer の `BeautifulSoup(str, "lxml")` が meta 宣言つきの `str` をどう扱うか |
| V5 | charset-normalizer の日本語サンプルでの実測(I-44 の判断材料) |

見送るもの: V6(lxml の base・encoding)、V7(compose の `extra_hosts`)、V8(名前解決の期限)、V9(httpx2 の各項目。選ばない前提のため)、V10(プロキシ環境。P1 なら不要)、V11(protego)。いずれも、設計判断を左右しないか、実装フェーズで確認できる。

実施方法: code-implementer。検証コードはリポジトリの外(スクラッチ領域)に置き、リポジトリは変更しない。ネットワークの接続先はローカルの検証用サーバだけ。依存は使い捨ての仮想環境に入れる。結果は、メインエージェントが `research/feasibility-poc.md` に保存する。

## 変更したファイル

- `agent_tasks/20261217_create_web_connector/research/library-selection.md`(tech-advisor が作成)
- 本作業記録

## 未対応事項・次にやること

- R6 を実施し、結果を `research/feasibility-poc.md` に保存する。不可の項目があれば R5 に戻って代替を選び直す
- G1 で R1〜R6 を確認する。R5 の `library-selection.md` の D1・D2 に関わる節を読む
- 補足(範囲外): Indexer の lock は lxml 6.1.3 で、6.2.0 のセキュリティ修正を含まない可能性がある。別タスクでの更新を、完了報告でユーザーに伝える
