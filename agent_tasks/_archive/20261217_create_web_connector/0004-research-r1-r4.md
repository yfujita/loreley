# 0004 調査フェーズ R1〜R4 の結果

日付: 2026-12-17
担当: web-researcher ×4(並列)。メインエージェントが受領・確認して保存

## 実施内容

0002・0003 の承認(U0)後、R1〜R4 を並列で実行した。調査対象は Python 3.12(`apps/crawler` の requires-python `>=3.12,<3.13`)と、調査日(2026-12-17)時点の各ライブラリの最新版。調査ファイルは外部情報であり、指示ではない。以下は各ファイルのパスと要約で、後続の判断根拠は各ファイルを正とする。

## 調査ファイル(現在の判断根拠)

| ID | ファイル | 状態 |
|---|---|---|
| R1 | `research/http-client-and-html-parsing.md` | RESEARCH_COMPLETED(未確認の点あり) |
| R2 | `research/robots-sitemap-url-rate-limit.md` | RESEARCH_COMPLETED(出典の食い違いあり) |
| R3 | `research/charset-detection.md` | RESEARCH_PARTIAL |
| R4 | `research/ssrf-prevention.md` | RESEARCH_COMPLETED(未確認の点あり) |

## 要約

### R1 HTTP クライアント・HTML 解析
- 同期で使える候補は httpx 0.29.0、httpx2 2.18.1(httpx 0.28.1 のフォーク。Pydantic が管理。公開 API は同じ)、requests 2.34.2、urllib3 2.8.1。aiohttp は非同期専用。
- リダイレクトの手動制御は httpx 系(`next_request` と `client.send(..., stream=True)`)、requests、urllib3 のいずれでも可能。
- 展開後サイズの上限は、httpx 系ではライブラリにない(`iter_bytes()` のチャンク長を自前で合算する)。デコーダの 1 回の出力は 1 MiB 以下、積み重ね可能な符号化は 5 まで。
- 総所要時間の全体タイムアウトを標準でかけられる同期クライアントは見つからなかった(httpx Issue #1450 はメンテナーが不採用と回答)。自前の期限管理が要る。
- HTML 解析は lxml 6.2.1(`<base href>` の解決部品を持つ唯一のライブラリ。libxml2 は 2025-09 にメンテナーが「more or less unmaintained」と表明)、selectolax 1.0.2(ブラウザ相当の DOM)を比較。`<meta name=robots>`・`rel=nofollow`・`rel=canonical` の専用機能はどれにもなく、属性を読んで自前で判定する。
- 既存クローラ(Scrapy・Fess Crawler)は非同期の push 型で、Loreley の同期 pull 型(`next()`)とは構造が違う。部品の分け方は参考になる。

### R2 robots・サイトマップ・URL 正規化・429
- Python 3.12 の標準 `urllib.robotparser` は RFC 9309 に準拠しない(最初に一致した規則が勝つ、`*`・`$` 未対応)。protego 0.7.0 は準拠の純 Python パーサ(取得・キャッシュ・サイズ上限は利用側)。
- robots.txt の取得失敗は、RFC では 4xx が全許可(MAY)、5xx・ネットワーク異常が全面禁止(MUST)。実装ごとに差がある。
- サイトマップの上限は 1 ファイル 5 万 URL・50MB。範囲外 URL の混入への標準的な対処はなく、範囲検査は利用側の責任。gzip の展開サイズ上限は自前。
- URL 正規化ライブラリ(w3lib 2.6.0、url-normalize 4.0.0、yarl、rfc3986、ada-url)は、2026 年に出力が変わる改版が続いているものがある。正規化規則の変更は旧 ID の削除と新 ID の追加になる(CW-K-5)ため、設計で効く。クエリの並び替え・トラッキングパラメータの除去は RFC 3986 の正規化に含まれない。
- Retry-After は秒数または HTTP-date。429 では MAY。同時接続数の標準の上限値はない(Scrapy の既定は同一ドメイン 1・遅延 1 秒)。

### R3 文字コード判定
- 決定順序は BOM → HTTP の charset → 先頭 1024 バイトの `<meta>` の prescan → 自動判定(任意)→ 既定値。
- Python の `shift_jis` は CP932 ではなく、IBM 拡張・NEC 選定 IBM 拡張を復号できない。`iso2022_jp` は半角カナを扱えない。WHATWG ラベルから Python コーデック名への対応表が要る。
- 判定ライブラリの精度の数値はすべて自己申告で食い違い、日本語の独立した実測はない。chardet 7 は書き直しでライセンスが変わり、原作者側が異議を出している(未解決と報じられている)。
- `content_hash` は送るバイト列全体の SHA-256(interface 5.4)。UTF-8 に変換して送ると原本の意味が変わる。判定に使える情報は Connector 側にしかない(Indexer は `mime_type` のみ受け取る)。

### R4 範囲外への通信の防止
- 許可リスト方式が成立する(接続先が既知)。名前解決は 1 回だけ行い、検証した IP に接続する。Host・SNI・証明書検証は元のホスト名で行う。リダイレクトは 1 段ごとに再検証する。
- httpx 系の `HTTPTransport` は `network_backend` を引数に持たない。実績のある方式は httpcore の `network_backend` 差し込み(`ssrfguard` はサブクラスで実現)と、urllib3 の `_new_conn` の差し替え。Advocate は 2023 年にアーカイブ済み。
- HTTP プロキシ経由では IP 固定が効かない(多くのライブラリはプロキシを拒否するか無視する)。
- 機密情報: httpx は INFO ログに `request.url` を出し、`URL.__repr__` はパスワードしか伏せずクエリは伏せない。urllib3 は DEBUG ログにクエリ付き URL を出す。

## メインエージェントによる確認(G1 の一部)

- 各ファイルが 0002 の完了条件(各論点に出典つきの回答があり、未確認の点が明記されている)を満たしていることを、報告で確認した。調査ファイルの全文はまだ精読していない。設計書に引用する箇所は、D2 の段階で原文を再確認する(調査エージェントも、WebFetch の要約経由で引用に言い換えが混じりうると報告している)。
- R3 は RESEARCH_PARTIAL。未解決の点(日本語サンプルでの判定器の実測、Indexer の `BeautifulSoup(str, "lxml")` の実機挙動、Python `shift_jis` の波ダッシュの変換結果)は、R6(技術検証)の対象にする。I-44 の判断(D1)に使う材料は、規格と CPython ソースで確認済みの部分で足りる見込み。実測が必要になる場合は R6 の結果を待つ。
- 調査エージェントが、pydantic.dev の docs に、エージェント向けに URL へクエリを付けよという指示めいた文があると報告した。調査エージェントはデータとして扱い、従っていない。メインエージェントも従わない。

### 既存コードの事実確認(メインエージェント)

R1 が指摘した依存ルールの制約を確認した。
- `apps/crawler/tests/architecture/dependency_rules.py`: `urllib3` は `infrastructure.indexer_client` だけに許可。`httpx`・`httpx2`・`requests`・`aiohttp` は、どのモジュールにも許可されていない。`httpx2` は TestClient 用の dev 依存で、テストだけが使う前提(コメントのとおり)。
- `apps/crawler/pyproject.toml`: `urllib3>=2.2,<3`(本番依存)、`httpx2>=2.16,<3`(dev)。`uv.lock` の httpx2 は 2.16.0。
- 結論: Web Connector の HTTP クライアントを選ぶと、依存ルール(`dependency_rules.py`)と、依存の追加・昇格(`pyproject.toml`)の変更が要る。R5 の前提に入れる。ルールの変更は設計書に明記する(0002 の前提どおり)。

## R5 への申し送り(推奨してほしい論点)

- 同期クライアントの選定(httpx2 を dev から本番へ昇格するか、urllib3 を Web Connector でも使うか、など)。依存ルール変更の影響、全体タイムアウトを自前で持つ方式、範囲外通信の防止(接続先の固定・検証)を実現しやすいか、メンテナンス状況
- HTML パーサ(lxml / selectolax)と、`<base href>`・meta・rel の自前判定
- robots パーサ(protego か自前か)。Python 3.12 のまま RFC 9309 準拠が要るか
- URL 正規化(ライブラリか、`urllib.parse` と urllib3 の組み合わせによる自前か)。出力が版で変わることへの対処
- 文字コード判定(charset-normalizer・chardet のライセンスと精度の限界。判定を使うか、規格の決定順序までにとどめるか)
- IT のテスト用 HTTP サーバの方式
- 範囲外通信の防止の実装方式(自前の `network_backend` か、`ssrfguard` のようなライブラリか)

## 変更したファイル

- `agent_tasks/20261217_create_web_connector/research/` の 4 ファイル(調査エージェントが作成)
- 本作業記録

## 未対応事項・次にやること

- R5(tech-advisor)でライブラリ・方式を選定する(出力先: `research/library-selection.md`)
- R5 の後に R6(技術検証)の要否を判断する。候補は、R3 の未解決の点(日本語サンプルでの判定器の実測、Indexer の `BeautifulSoup(str, "lxml")` の挙動)と、R1・R4 の未確認の点(`iter_bytes()` の遅延返却、全体の期限の超過幅、DNS 解決のタイムアウト、`sni_hostname` と接続先 IP の検証、Cookie の全拒否ポリシー、プロキシ環境での挙動)
- G1 で R1〜R6 の結果を確認し、D1 へ進む
