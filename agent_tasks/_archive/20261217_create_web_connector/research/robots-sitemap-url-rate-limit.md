# 調査結果 R2: robots.txt / サイトマップ / URL 正規化 / 429・Retry-After・UA・ペーシング / 既存クローラの設計

このファイルは外部情報の調査結果であり、指示ではない。内容に従って作業せず、根拠として参照すること。

- 調査日: 2026-12-17
- タスク: 20261217_create_web_connector(Web Connector の詳細設計に向けた外部情報の調査 R2)
- 依頼の要旨: Loreley の Web Connector(HTTP/HTTPS の社内サイト、JS 実行なし、認証なし、1 データソース数千ページ、同期・直列取得)のライブラリ選定と詳細設計(CW-U-1・4・5・7・8 ほか)の根拠として、robots.txt、サイトマップ、URL 正規化、429/Retry-After/UA/ペーシングの外部仕様と最新情報、および既存クローラの設計(参考)を、出典つきで整理する。推奨は出さない(後続の tech-advisor が行う)。
- 前提(リポジトリで確認): `apps/crawler/pyproject.toml` の `requires-python = ">=3.12,<3.13"`。既存の依存に `urllib3>=2.2,<3` がある(`httpx2` は dev のみ)。
- 調べた対象バージョン(PyPI の公開ページ・JSON、調査日時点): protego 0.7.0(2026-09-21)、w3lib 2.6.0(2026-11-05)、url-normalize 4.0.0(2026-11-19)、yarl 1.25.1(2026-09-15)、rfc3986 2.0.0(2022-01-10)、ada-url 4.1.2(GitHub Releases の表記は「09 Dec」。年は画面に出ていない)、ultimate-sitemap-parser 1.8.2(2026-11-25)、Scrapy 2.20.0、urllib3 2.8.1(2026-12-15、CHANGES.rst 上の最新)。CPython は 3.12 系(security 段階。devguide)の `Lib/urllib/robotparser.py` を 3.12 ブランチで確認。
- 止めどき: 全論点について一次情報(RFC・公式ドキュメント・ソース・リリースノート)で根拠が付いた。ただし「未確認」を各所に明記した(末尾の一覧)。2 周(検索・原文確認・たどる)で止めた。

---

## 1. 結論(論点ごと)

1. robots.txt:
   - Python 3.12 の標準 `urllib.robotparser` は RFC 9309 に準拠していない。3.12 のソースは「最初に一致した規則が勝つ」「`*`・`$` は未対応(`startswith` の前方一致のみ)」「User-Agent は部分文字列一致」。RFC 9309 対応(最長一致・ワイルドカード・`$`・グループの結合)は CPython の main と 3.14 に入った(2026-05-04 マージ。gh-138907)。3.13 への backport PR は存在するが、マージの有無は未確認。3.12 には入っていない(3.12 ブランチのソースが旧実装のまま。devguide では 3.12 は security 段階)。
   - protego 0.7.0 は RFC 9309 の解析と照合を実装する純 Python のパーサ(BSD-3-Clause)。取得・ステータス処理・キャッシュ・サイズ上限は含まない(利用者が実装する)。0.6.2 で ReDoS(CVE-2026-55520)が修正されている。
   - 取得失敗時の RFC 9309 の規定は、4xx は「何にでもアクセスしてよい(MAY)」、5xx・ネットワーク異常は「全面禁止とみなす(MUST)」。実装・サービスごとに異なる(第 2.3 節の表)。
2. サイトマップ: sitemaps.org の上限は 1 ファイル 5 万 URL・50MB(非圧縮)、索引は 5 万サイトマップまで。gzip は許容されるが上限は展開後に適用。`<lastmod>` は「リンク先ページの最終更新日」であり、サイトマップの生成日ではない。サイトマップの位置が含められる URL の範囲を決め、範囲外は破棄される(プロトコル上の規定)。ただし Scrapy の SitemapSpider はスキームしか検査しない(ソース)ので、範囲検査は利用側の責任になる。標準ライブラリの `xml.etree.ElementTree` で足りるが、公式ドキュメントは信頼できない入力には defusedxml を推奨し、gzip の展開は自前でサイズ上限を付ける必要がある。
3. URL 正規化: RFC 3986 第 6 章の「構文ベース」(大小文字、パーセントエンコード、ドット・セグメント)と「スキームベース」(空パス → `/`、既定ポート除去)は定義されている。WHATWG URL Standard はブラウザ互換のパーサ(`\` を `/` 扱い、タブ・改行除去、IPv4 の 16 進表記、UTS #46 による IDNA 等)で、RFC 3986 と挙動が異なる。ライブラリごとに実装する正規化の範囲が違い(第 4.4 節の表)、w3lib・url-normalize は 2026 年に挙動が変わる改版が続いている。`urllib.parse.urljoin` は 3.5 から RFC 3986 の解決だが、制御文字の除去などの癖がある。
4. 429・Retry-After・UA・ペーシング: Retry-After は「秒数または HTTP-date」(RFC 9110 10.2.3)。429 は RFC 6585 で定義され、Retry-After は任意(MAY)。Google・Common Crawl・Scrapy はいずれも 429/5xx を速度低下のシグナルとして扱う。UA は RFC 9110 が送信を推奨(SHOULD)し、Wikimedia は連絡先の記載を求める。標準の同時接続数の上限値はなく、RFC 9112 9.4 は「控えめに」とだけ書く。Scrapy のテンプレート既定は同一ドメイン同時 1・遅延 1 秒。
5. 既存クローラ(参考): Scrapy は非同期スケジューラ+フィンガープリント(正規化 URL のハッシュ)による重複排除+ミドルウェア方式。Fess Crawler は README の範囲で RFC 9309 準拠の robots 処理、URL フィルタ(正規表現)、最大深さ・最大アクセス数、ホストごとの間隔制御、キューは既定でメモリ。どちらも「リクエストを投入して非同期に処理する」push 型で、Loreley の `next()` で 1 件ずつ返す列挙モデルとは形が違う(解釈。第 5 節)。

---

## 2. robots.txt(CW-U-5、CW-U-7)

### 2.1 RFC 9309 の規定(公式。https://www.rfc-editor.org/rfc/rfc9309.html を開いて確認)

| 項目 | 規定(原文の引用は短く) | 節 |
|---|---|---|
| UA の照合 | "Crawlers MUST use case-insensitive matching to find the group that matches the product token"。製品トークンは英字・`_`・`-` のみ | 2.2.1 |
| 規則の優先 | "The most specific match found MUST be used."(オクテット数で比較)。同等なら "the "allow" rule SHOULD be used" | 2.2.2 |
| `*` と `$` | `*` は 0 個以上の任意の文字、`$` は照合パターンの終端 | 2.2.3 |
| 大小文字 | "The matching SHOULD be case sensitive."(パス) | 2.2.2 |
| パーセントエンコード | 比較前に RFC 3986 でエンコード。エンコード済みの ASCII は比較前にデコード("MUST be percent-encoded ... prior to comparison") | 2.2.2 |
| `/robots.txt` 自体 | "The /robots.txt URI is implicitly allowed." | 2.2.2 |
| リダイレクト | "SHOULD follow at least five consecutive redirects, even across authorities"。5 回超なら unavailable とみなしてよい(MAY) | 2.3.1.2 |
| 4xx(unavailable) | "the crawler MAY access any resources on the server" | 2.3.1.3 |
| 5xx・ネットワーク異常(unreachable) | "the crawler MUST assume complete disallow"。長期間(例: 30 日)未定義の場合は unavailable とみなしてよい(MAY)、またはキャッシュを使ってよい | 2.3.1.4 |
| 解析エラー | 各行の解析を試み、解析できた規則を使う(MUST) | 2.3.1.5 |
| キャッシュ | "SHOULD NOT use the cached version for more than 24 hours, unless the robots.txt file is unreachable" | 2.4 |
| 解析サイズ | "The parsing limit MUST be at least 500 kibibytes" | 2.5 |
| 文字コード | ファイルは UTF-8 | 2.3 |
| `Sitemap` 行 | その他のレコードの例として "Sitemaps"。グループを終了させない("MUST NOT terminate a group") | 2.2.4 |
| `Crawl-delay` | RFC 9309 には記載がない(取得した本文で言及なし) | - |

注: WebFetch は要約を返す。上の引用は取得結果に含まれていたもの。2.3.1.4 の「30 日」は取得結果の要約("undefined for a reasonably long period of time (for example, 30 days)")に基づく。

### 2.2 実装ごとの挙動の差

#### (a) 標準 `urllib.robotparser`(CPython 3.12 ブランチのソースを確認。https://raw.githubusercontent.com/python/cpython/3.12/Lib/urllib/robotparser.py)

- 規則の評価: 最初に一致した規則を返す(`Entry.allowance` が `for line in self.rulelines: if line.applies_to(filename): return line.allowance`)。最長一致ではない。
- パス照合: `RuleLine.applies_to` は `return self.path == "*" or filename.startswith(self.path)`。`*` のワイルドカードも `$` も実装されていない(ファイルに `re` の import なし)。パスは `urllib.parse.quote()` を通すため、`*`・`$` はパターンとして働かない。
- UA 照合: `useragent.split("/")[0].lower()` で版を落とし、`agent in useragent` の部分文字列一致(`*` は default entry として最後に使う)。
- 取得(`read()`): `urllib.request.urlopen(self.url)` を引数 timeout なしで呼ぶ。401・403 は `disallow_all`、その他の 4xx は `allow_all`。5xx は分岐がなく `last_checked` が 0 のまま、`can_fetch()` が False を返す(`if not self.last_checked`)。つまり 5xx は全面禁止になる。`read()` が扱うのは `HTTPError` のみで、接続失敗(URLError)の扱いは今回のソース確認の範囲では未確認。
- Crawl-delay: `isdigit()` の整数のみ(小数は無視)。Request-rate は `requests/seconds`。Sitemap 行は位置に関わらず収集し、`site_maps()`(3.8 で追加)は空なら `None`。`crawl_delay()`・`request_rate()` は 3.6 で追加(docs.python.org 3.12)。
- 解析の入口: `parse(lines)` を直接呼べるので、自前の HTTP クライアントで取得した本文を渡す使い方ができる(公式ドキュメント)。
- 挙動の旧さの経緯: 空行がグループ区切りになる、同一 UA のグループが結合されない、最初の一致が勝つ、Allow が Disallow に優先しない、`$`・`*` 未対応(Serhiy Storchaka の整理。https://discuss.python.org/t/about-robotparser/103683)。
- 修正: gh-138907「Support RFC 9309 in robotparser」(2025-09-15 起票、2026-05-04 クローズ)。main(3.15)に PR #138908(commit bc285e5)、3.14 に PR #149374(commit 3b0a3c4、2026-05-04 マージ)、3.13 に PR #149376(commit 561d1b9。マージは未確認)。3.14 の PR の変更点: 「空行は常に無視」「最長一致が勝つ」「同長なら Allow が優先」「`$`・`*` を対応」「同一 UA のグループを結合」「UA は完全一致を優先」。main のソースでは 401/403 は `disallow_all`、その他 4xx は `allow_all`、5xx は `disallow_all`(`elif 500 <= err.code < 600`)。
- 3.12 への backport: 3.12 ブランチのソースは旧実装のままだった(2026-12-17 の取得時点)。devguide では 3.12 は security 段階(EOL 2028-10 予定)。issue のラベルは 3.13 が「only security fixes」、3.14・3.15 が「bugs and security fixes」。したがって `requires-python = ">=3.12,<3.13"` の間は、標準の `robotparser` は旧挙動のまま(解釈。3.12 に今後入る可能性は否定できないが、取得時点では入っていない)。
- 議論: stdlib からの削除・非推奨化と PyPI への移行も議論された(Gregory P. Smith、Guido van Rossum ら)。結論は記録されていない。

#### (b) protego 0.7.0(https://github.com/scrapy/protego、README.rst、CHANGELOG.rst、PyPI)

- 位置づけ: README は "implements the parsing and URL matching rules of RFC 9309"。Crawl-delay・Request-rate・Visit-time・Host の拡張も対応。ステータス処理・リダイレクト・キャッシュ・解析サイズ上限は利用者側("fetching robots.txt ... left to the user")。
- API: `Protego.parse(body)`、`can_fetch(url, user_agent)`(URL が先)、`crawl_delay(ua)`(float または None)、`sitemaps`(プロパティ)。`user_agent` は製品トークンでも完全な UA ヘッダでもよい。
- 照合: 0.7.0 で「製品トークンがトークン境界で一致したときだけそのグループが適用される」(`bot` は `mybot` に一致しない)、`/robots.txt` は常に許可(RFC 9309 準拠)、Sitemap・Host は行の位置に関わらず読む、クエリ・パラメータのパーセントエンコードを正規化、フラグメントを照合で無視。
- セキュリティ: 0.6.2(2026-06-25)で ReDoS(CVE-2026-55520、GHSA-wjmf-p669-5m5p)を修正。「ワイルドカードの照合を正規表現なしで行う」ように変更。0.6.2 未満は細工した robots.txt で `can_fetch` が長時間ブロックされうる(GitLab Advisory 等の検索結果。CVSS は情報源で食い違う。advisory 原文は未取得)。
- 保守: リリース履歴 0.4.0(2024-11-15、PyPI の表では 2025-01-17 と日付が食い違う。CHANGELOG と PyPI の差は未解決)、0.5.0(2025-06-24)、0.6.0(2026-01-29)、0.6.1(2026-06-11)、0.6.2(2026-06-25)、0.7.0(2026-09-21)。メンテナは Scrapy プロジェクト。ライセンス BSD-3-Clause。ランタイム依存なし(master の pyproject)。
- Python: PyPI 0.7.0 は `requires_python >=3.10`(分類子 3.10〜3.15)。master の pyproject は `>=3.11`(0.7.0 より新しい可能性)。いずれも 3.12 を含む。
- 性能(README の比較表、Python 3.14.7 の `RobotFileParser` との比較): `RobotFileParser` は照合 -75%、解析 -71%(Protego 比)。
- 比較表の注意: README の表は `RobotFileParser` の「ワイルドカード対応 ✓」「最長一致 ✓」を示すが、これは Python 3.14.7 での確認結果で、README 自身が「インタプリタの版に依存する」と注記している。3.12 では上記のとおり未対応であり、表をそのまま 3.12 に当てはめてはいけない。

#### (c) 各サービス・クローラの取得失敗時の扱い(比較)

| 状況 | RFC 9309 | CPython 3.12 `robotparser.read()` | CPython main / 3.14 | Google(公式) | Scrapy RobotsTxtMiddleware | Fess Crawler(README) |
|---|---|---|---|---|---|---|
| 2xx | 規則に従う(MUST) | 解析 | 解析 | 解析 | 解析 | 解析、RFC 9309 準拠、最長一致、`*`・`$` |
| 3xx | 5 回以上追う(SHOULD) | `urlopen` に依存(回数は未確認) | 同左 | 5 hop まで、その後 404 扱い | 最終応答を解析 | 5 hop まで |
| 401・403 | 4xx に含まれる(MAY 制限なし) | 全面禁止 | 全面禁止 | 4xx は制限なし(401・403 も含む) | ステータスを見ずに本文を解析 | 「その他の 4xx は全許可」 |
| その他 4xx | MAY 制限なし | 全許可 | 全許可 | 制限なし(429 を除く) | 同上 | 全許可 |
| 429 | 規定なし(4xx 扱いなら MAY 制限なし) | 4xx 扱いで全許可 | 4xx 扱い | 5xx と同じ(12 時間停止、最大 30 日はキャッシュ) | ステータスを見ない | 延期し、そのオリジンをバックオフ |
| 5xx | 全面禁止(MUST) | `can_fetch` が False | 全面禁止 | 最初の 12 時間は停止、最大 30 日はキャッシュ、その後は制限なし(サイトが全般に到達可能なら) | ステータスを見ない | 延期しバックオフ |
| 取得例外(ネットワーク等) | 全面禁止(MUST) | 未確認 | 未確認 | 同 5xx | 例外を記録して許可(パーサは None) | `robotsTxtAllowOnUnavailable`(既定 false)で制御 |
| キャッシュ | 24 時間以内(SHOULD) | `mtime()`/`modified()`で利用者が管理 | 同左 | 通常 24 時間まで | メモリ内の dict(`(scheme, netloc)` キー)。期限なし | オリジンごとに 1 回取得(README) |

出典: RFC 9309(上記)、CPython ソース(3.12 と main)、https://developers.google.com/search/docs/crawling-indexing/robots/robots_txt、https://raw.githubusercontent.com/scrapy/scrapy/master/scrapy/downloadermiddlewares/robotstxt.py、https://github.com/codelibs/fess-crawler(README のみ)。Fess の行は README の記述で、ソースでは確認していない。

注目点: 401・403 の扱いが分かれる。RFC 9309 と Google は 4xx として制限なし。CPython は全面禁止。Scrapy はステータスを見ずに本文を渡す(404 のエラーページ本文が robots.txt として解析される可能性。パーサの解釈次第。これは Scrapy ソースの記述からの読みで、実挙動は未確認)。

### 2.3 その他の慣行

- ファイルサイズ: RFC 9309 は 500 KiB 以上を解析する(MUST)。Google は 500 KiB で打ち切り。protego は上限を実装しない(利用者側)。
- Crawl-delay: RFC 9309 に記載がない。Google は非対応(「`crawl-delay` など他のフィールドは非対応」)。Common Crawl は "obeys the Crawl-delay parameter"。Fess Crawler の `HostIntervalController` は Crawl-delay・Request-rate に従う(README)。標準 `robotparser` は整数のみ、protego は float。
- Sitemap 行: 標準 `robotparser` は 3.8 から `site_maps()`、protego は `sitemaps`。sitemaps.org は「この指示はユーザーエージェント行から独立」と記す。
- 3.12 で標準を使う場合に不足する規定(解釈): ワイルドカード・`$`、最長一致、グループ結合。

---

## 3. サイトマップ(CW-U-4)

### 3.1 プロトコルの規定(公式。https://www.sitemaps.org/protocol.html を開いて確認)

- 限界: 1 ファイル "no more than 50,000 URLs and must be no larger than 50MB (52,428,800 bytes)"。gzip は許容、ただし非圧縮サイズで上限を適用。`<loc>` は 2,048 文字未満。
- 索引: 5 万サイトマップまで、50MB 以内、圧縮可。"A Sitemap index file can only specify Sitemaps that are found on the same site as the Sitemap index file." 索引が別の索引を含めてよいかは sitemaps.org では明記なし(取得結果の読み)。Google は「索引ファイルは個々のサイトマップのみ列挙でき、入れ子は非対応」と明記(https://developers.google.com/search/docs/crawling-indexing/sitemaps/large-sitemaps)。
- エンコード: UTF-8。URL のエンティティエスケープが必要(`&` など)。名前空間 `http://www.sitemaps.org/schemas/sitemap/0.9`。
- `<lastmod>`: W3C Datetime(`YYYY-MM-DD` 可)。"the date must be set to the date the linked page was last modified"(リンク先ページの最終更新日)。生成日ではない。`<loc>` 以外は任意。
- Google: "Google uses the <lastmod> value if it's consistently and verifiably" 正確なとき。`<priority>`・`<changefreq>` は無視("Google ignores")。https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap
- 位置と範囲: "The location of a Sitemap file determines the set of URLs that can be included in that Sitemap." サイトマップが `/catalog/` にあれば `/images/` の URL は含められない。同一のプロトコルとホストのみ。範囲外は "dropped from further consideration"。他ホストの URL は、そのホストの robots.txt に `Sitemap:` 行で当該サイトマップを載せたときに限り許される("Sitemaps & Cross Submits")。Google は「親ディレクトリの配下にのみ効く(Search Console 経由の送信を除く)」と記す。
- robots.txt の `Sitemap:`: どこにあってもよく、UA 行から独立。

### 3.2 サイトマップ内 URL を「クロール範囲」として信頼してよいか

- プロトコル上は、サイトマップの配置場所が含められる URL を制限する(上記)。ただし、これはサイトマップを受け取る側(検索エンジン)の検査の規定であり、サイトマップを書く側が守る保証はない(解釈)。
- 実装の慣行の例: Scrapy の SitemapSpider のソース(https://raw.githubusercontent.com/scrapy/scrapy/master/scrapy/spiders/sitemap.py)は URL の検査をスキーム(`http`・`https`・元のサイトマップのスキーム)のみで行い、ドメイン・パスは検査しない。範囲外の遮断は `allowed_domains`(OffsiteMiddleware。サブドメインを許可、既定では `allowed_domains` が空なら全許可)など別の仕組みに任せる。つまり、Scrapy は「サイトマップ内 URL を無条件に範囲内とみなす」のではなく、範囲検査を別の層に委ねている。
- ultimate-sitemap-parser(https://ultimate-sitemap-parser.readthedocs.io/en/stable/)のドキュメントにも、範囲外 URL の扱いの記述は見つからなかった。
- 結論(事実): 範囲外 URL の混入への対処の標準的な手順はプロトコルにも調べた実装にも規定がなく、各クローラが自前の範囲検査を適用する。

### 3.3 パースに使えるライブラリ

| 手段 | 版・日付 | ライセンス | 要点 | 出典 |
|---|---|---|---|---|
| 標準 `xml.etree.ElementTree` | Python 3.12 | PSF | 公式は「悪意ある入力には安全でない」とし defusedxml を推奨。表では billion laughs・quadratic blowup は Expat 2.4.1 以上なら影響なし(システムの Expat 依存のため "Vulnerable" 表記)、外部実体は安全、大きなトークンは Expat 2.6.0 以上で緩和。`pyexpat.EXPAT_VERSION` で確認可。gzip の展開サイズ上限は含まれない(自前で付ける) | https://docs.python.org/3.12/library/xml.html |
| defusedxml | - | - | 標準の XML パーサの安全版。公式ドキュメントが推奨。版・保守状況は今回未確認 | 同上 |
| ultimate-sitemap-parser(usp) | 1.8.2(2026-11-25) | GPL-3.0-or-later | `requires_python >=3.10`、依存は `requests`・`python-dateutil`。robots.txt と一般的な名前から発見、サイトマップ XML・Google News・テキスト・RSS 2.0・Atom に対応。HTTP クライアントは差し替え可(`AbstractWebClient`)。gzip・再帰の上限・サイズ上限の記述はドキュメントのトップに見つからなかった(未確認) | https://pypi.org/pypi/ultimate-sitemap-parser/json、https://ultimate-sitemap-parser.readthedocs.io/en/stable/ |
| Scrapy の `scrapy.spiders.SitemapSpider` | Scrapy 2.20.0(BSD-3-Clause、`requires_python >=3.11`) | BSD-3 | 索引を再帰的に辿る。gzip は `DOWNLOAD_MAXSIZE`(または `download_maxsize`)を上限に展開し、超えたらそのサイトマップを無視。`sitemap_follow`・`sitemap_rules`・`sitemap_filter`。同ファイル内に訪問済みサイトマップの集合は見当たらない(重複排除は Scrapy のリクエスト重複排除に依存すると読める。確認は未実施) | 上記ソース、https://docs.scrapy.org/en/latest/topics/spiders.html |

ライセンス注意(事実): usp は GPL-3.0-or-later。

### 3.4 補足(事実)

- 1 データソース数千ページの規模は、1 ファイルの上限(5 万 URL)に収まる。
- サイトマップに載っていてもリンク探索では到達できない URL があり、逆もある(connector-web-v0.3 の記述。本調査の範囲外)。
- sitemaps.org の索引の `<loc>` は「サイトマップ、Atom、RSS、単純なテキストファイル」を指しうる(取得結果の引用)。

---

## 4. URL 正規化(CW-U-1、CW-U-2、CW-U-17、CW-U-20)

### 4.1 RFC 3986 第 6 章(公式。https://www.rfc-editor.org/rfc/rfc3986.html を開いて確認)

| 種類 | 規定 | 節 |
|---|---|---|
| 文字列比較 | 同一の文字列なら等価とみなして安全 | 6.2.1 |
| 構文ベース(大小文字) | スキームとホストは大文字小文字を区別しないので小文字化する(should)。パーセントエンコードの 16 進は大文字・小文字が等価(2.1)。ホストは大小文字を区別しない(3.2.2) | 6.2.2.1 |
| 構文ベース(パーセントエンコード) | 非予約文字に当たるエンコードはデコードする("should be normalized by decoding"。2.3) | 6.2.2.2 |
| 構文ベース(パス) | `remove_dot_segments` でドット・セグメントを除去 | 6.2.2.3、5.2.4 |
| スキームベース | 汎用構文で空パスなら `/` に("should be normalized to a path of "/""。`http://example.com`・`http://example.com/`・`http://example.com:/`・`http://example.com:80/` が等価)。既定ポートは省略("URI producers and normalizers should omit the port component"。3.2.3) | 6.2.3 |
| プロトコルベース | 等価が明示されている場合にのみ適当 | 6.2.4 |
| フラグメント | サーバーへ送られない。ユーザーエージェントが解釈する | 3.5 |
| 設計の原則 | 偽陰性を減らし、偽陽性を厳格に避ける。URI の比較は同じリソースを識別するかどうかの判定には足りない | 6.1 |
| 予約文字 | 正規化から保護される | 2.2 |

注: 6.2.3 の末尾スラッシュ(`/a` と `/a/`)の扱い、クエリの並び替えは、今回取得した抜粋には出てこなかった(未確認)。クエリの並び替え・トラッキングパラメータ除去は RFC 3986 第 6 章の正規化の種類に含まれない(取得した 6.2.2 の記述に該当なし)。これは実装(w3lib、url-normalize)が独自に提供する機能。

### 4.2 WHATWG URL Standard との違い(公式。https://url.spec.whatwg.org/ を開いて確認。全文の約 100,000〜190,000 字範囲を確認。取得は 2 回に分割)

- 目的: "Align RFC 3986 and RFC 3987 with contemporary implementations and obsolete the RFCs in the process."
- `\`: 特殊スキームでは `\` を `/` とみなす(検証エラーだが失敗しない)。
- タブ・改行: 入力から除去。先頭・末尾の C0 制御と空白も除去。
- ホスト: パーセントデコードしてから処理し、ドメインは UTS #46 で処理(IDNA2008 ではない)、ASCII は小文字化。IPv4 は 16 進・8 進の部分を許容して受理(例: `0x7f.1`)。
- 既定ポート: http 80、https 443、ws 80、wss 443 は null にする(`ftp` 21 も)。
- パス: 非ドットのセグメントはパーセントデコードしない(エンコードするだけ)。`%2e` は単一ドットセグメントとして扱う。
- 等価性: 4.6「URL equivalence」はシリアライズ後の文字列の比較で、フラグメントを除外するオプションがある。
- 末尾ドットのホスト(`example.com.`)は等価とは扱われない。
- RFC 3986 との差の実害(解釈): ブラウザが辿る URL とクローラが正規化した URL がずれることがある。

### 4.3 Python 3.12 標準ライブラリの癖(公式。https://docs.python.org/3.12/library/urllib.parse.html を開いて確認)

- `urlsplit`/`urlparse` は検証をしない("do not perform validation")。呼び出し側が防御的に確認する(スキーム、パス、ホスト)。
- `urlsplit` は先頭・末尾の C0 制御文字と空白を除去(3.12)し、`\n`・`\r`・`\t` を位置を問わず除去(3.10)。3.6 から範囲外のポートは `ValueError`。3.8 から NFKC で `/ ? # @ :` に分解されるホスト文字は `ValueError`。
- `urljoin` は 3.5 から RFC 3986 のセマンティクス。絶対 URL(`//` や `scheme://` で始まる)を渡すとそのホスト・スキームが結果に出る("not secure" の警告)。
- `quote` の既定の安全文字は `/`、`~` は 3.7 から非予約。`unquote` の既定は `errors='replace'`。
- `urljoin` の追加の癖(検索結果の記述。一次の確認は一部のみ): 制御文字・空白の除去が相対参照を絶対 URL に変えうるという WebOb の指摘を引く議論(https://discuss.python.org/t/is-urllib-parse-urljoin-harmful/109165、2026-09-21 の投稿。返信なし。WebOb は独自の RFC 3986 実装に置き換えた)。ベースの最終セグメントが置き換わる挙動(`urljoin('https://example.com/thing', 'v1')` が `https://example.com/v1`)は RFC 3986 に沿った通常の挙動。bpo-40594「urljoin since 3.5 incorrectly filters out double slashes」は検索結果のタイトルのみで、原文は取得できず(503)、未確認。
- IDN: 標準の `idna` コーデックは RFC 3490(IDNA2003)。IDNA2008 は第三者の `idna` パッケージが必要(公式。https://docs.python.org/3.12/library/codecs.html)。`idna` パッケージの README も "supersedes the standard library's `encodings.idna`, which only implements the 2003 specification" と記す。UTS #46 の大文字小文字などの前処理は `uts46=True`。

### 4.4 ライブラリの比較(PyPI の JSON/ページ、変更履歴、公式ドキュメントで確認)

| ライブラリ | 最新版(日付) | Python | ライセンス | 依存 | 正規化として提供する内容 | 保守・変更の状況 |
|---|---|---|---|---|---|---|
| `urllib.parse`(標準) | 3.12 | - | PSF | - | 正規化関数なし。`urljoin` は RFC 3986 の解決 | 上記の癖 |
| urllib3 `util.parse_url`(既存の依存) | 2.8.1(2026-12-15) | `>=3.9` 前後(未確認) | MIT(未確認) | IDNA は第三者 `idna`(なければエラー) | http(s) またはスキームなしのときだけ正規化。スキーム・ホストを小文字化、ホストの IDNA、パーセントエンコードの 16 進を大文字化、ホスト内の非予約文字のエスケープのデコード、ドット・セグメント除去(5.2.4)。パスのエスケープはデコードしない。**既定ポートは除去しない**。空パスは `/` にしない(`request_uri` のみ `/`)。フラグメントは保持 | 既存の依存(`urllib3>=2.2,<3`)。ソース https://raw.githubusercontent.com/urllib3/urllib3/main/src/urllib3/util/url.py |
| w3lib | 2.6.0(2026-11-05) | `>=3.11` | BSD-3-Clause | **`frostwork>=0.2.2`(2.6.0 から。PyPI JSON と NEWS が一致)** | `canonicalize_url`: ホスト小文字化、クエリの引数をキー・値でソート、16 進の大文字化、ドット・セグメント解決、IPv6 の正規化、フラグメント除去(`keep_fragments=False`)。`safe_url_string`: ブラウザ流の構文修正(比較・重複排除には使わない)。`url_query_cleaner`: 引数の絞り込み | 2.4.0(2026-01-29)、2.4.1(2026-03-20)、2.5.0(2026-09-30)、2.6.0(2026-11-05)。2.6.0 の NEWS は「`canonicalize_url`・`safe_url_string` が WHATWG 寄りに変わった。新しいフィンガープリントは以前の版と異なりうる」と警告 |
| frostwork(w3lib の依存) | 0.2.2(2026-11-05) | `>=3.10` | Apache-2.0 | - | 「ツリーなしのストリーミング HTML 抽出」。Python と Rust の混在で、PyPI の wheel に Rust 拡張を含む(ソースからのビルドには Rust が必要)。メンテナは Scrapy(Zyte) | 新しい(版 0.2.x) |
| url-normalize | 4.0.0(2026-11-19) | `>=3.11`(3.1.0 で 3.10 を削除) | MIT | `idna>=3.20` | クエリの並び替え、トラッキングパラメータ除去(`remove_tracking_params`)、末尾スラッシュ除去、スラッシュの連結、フラグメント除去、IDNA、既定ポート除去など(CHANGELOG の追加機能一覧) | 2026 年に 3.0.0(2026-04-25)、3.0.1(2026-09-22)、3.1.0(2026-10-29)、4.0.0(2026-11-19)。4.0.0 は多数の破壊的変更。CHANGELOG は「正規化 URL が変わりうる。キャッシュキーや重複排除 ID を元の URL から作り直すこと」と警告 |
| yarl | 1.25.1(2026-09-15) | 3.10 以上(1.23.0 で 3.9 を削除) | Apache-2.0 | multidict、propcache | `URL` クラス。構築時にエンコード、ホストの小文字化・IDNA・検証。既定ポートは文字列表現から除去(1.9.5 以降)。`with_fragment(None)` でフラグメント除去。ドット・セグメント除去は取得したドキュメントに記述なし(未確認)。クエリの順序保証は明記なし | C 拡張の wheel あり(cp312 の具体名は未確認) |
| rfc3986 | 2.0.0(2022-01-10) | `>=3.7` | Apache-2.0 | `idna`(任意) | `URIReference.normalize()`: ホスト小文字化、パーセントエンコードの 16 進大文字化、ドット・セグメント除去。**非予約文字のデコード・既定ポート除去・IDNA はしない**(ソース確認) | 最終リリースは 2022-01(約 5 年)。保守の動きは未確認 |
| ada-url | 4.1.2(GitHub Releases に「09 Dec」。年の表示なし) | `>=3.10` | README は MIT、PyPI JSON の `license_expression` は Apache-2.0(食い違い。未解決) | `cffi` | WHATWG URL Standard 準拠の `URL`・`parse_url`・`replace_url`、`idna.encode`。IDN のエンコードとドット・セグメント解決(README の例)。README は C++ 版の `can_ada`(pybind11)の方が速いと記す | 4.1.1 で Python 3.15 の wheel、4.1.2 で riscv64 の wheel の CI。cp312 の wheel 一覧は取得できず(未確認) |

### 4.5 慣行と危険性(事実と解釈の区別)

- 事実(w3lib): `canonicalize_url` の説明は "the canonical form can point to a different resource than the input, so use `safe_url_string()` before sending a request"(正規形は入力と別のリソースを指しうるので、リクエストには使わない)。Scrapy の重複排除のフィンガープリントは、w3lib の `canonicalize_url` の結果と method・body のハッシュ(SHA1)で作り、ヘッダは含まず、フラグメントは既定で除外する(https://docs.scrapy.org/en/latest/topics/request-response.html)。
- 事実: `url-normalize` はトラッキングパラメータ除去・クエリのソートをオプションとして提供する(4.0.0 の追加機能)。バージョン間で出力が変わるため、永続化する ID に使うなら版固定と再生成の手順が要る(CHANGELOG の警告)。
- 解釈(原文に直接の記述なし): クエリの並び替えやパラメータ除去は、サイト側がそれに依存した結果を返すと別ページを同一視する(偽陽性)。逆に何もしないと同じページが複数の URL になる(偽陰性)。RFC 3986 6.1 の原則(偽陰性を許容し偽陽性を避ける)は前者の危険を避ける方向。
- 事実(Loreley の設計文書): `external_id` は正規化 URL で、4096 バイト以内。正規化規則の変更は旧 ID の削除と新 ID の追加になる(connector-web-v0.3 の CW-K-5、2.2 の規則 5)。ライブラリの正規化出力が版で変わることは、この性質と関係する(解釈)。

---

## 5. 429・Retry-After・User-Agent・ペーシング(CW-U-7、CW-U-8、I-40・D1 の入力)

### 5.1 仕様

- Retry-After(RFC 9110 10.2.3。https://www.rfc-editor.org/rfc/rfc9110.html を開いて確認): "Retry-After = HTTP-date / delay-seconds"。"A delay-seconds value is a non-negative decimal integer, representing time in seconds."(`1*DIGIT`、例 `Retry-After: 120`)。503 では "how long the service is expected to be unavailable to the client"。3xx では "the minimum time that the user agent is asked to wait before issuing the redirected request"。
- 503(RFC 9110 15.6.4): "temporary overload or scheduled maintenance"。サーバーは Retry-After を送ってよい(MAY)。
- 429(RFC 6585 4。https://www.rfc-editor.org/rfc/rfc6585.html を開いて確認): サーバーは Retry-After を含めてよい(MAY)。"this specification does not define how the origin server identifies the user, nor how it counts requests."
- User-Agent(RFC 9110 10.1.5): "A user agent SHOULD send a User-Agent header field in each request unless specifically configured not to do so."、"A sender SHOULD limit generated product identifiers to what is necessary to identify the product."
- 同時接続(RFC 9112 9.4。https://www.rfc-editor.org/rfc/rfc9112.html を開いて確認): "A client ought to limit the number of simultaneous open connections that it maintains to a given server."。最大数の規定はなく "encourages clients to be conservative"。サーバーは濫用とみなす通信を拒否してよい。
- robots.txt の製品トークン(RFC 9309 2.2.1): UA の中に含める名前。照合は大小文字を区別しない。

### 5.2 慣行(出典つき)

| 項目 | 内容 | 出典 |
|---|---|---|
| UA に連絡先 | Wikimedia の方針: `<client name>/<version> (<contact information>) <library>/<version>`。運用者への連絡手段(メール・Web サイト等)を含める。汎用の UA(curl、Python-urllib)は 403 にされうる。ブラウザの UA の流用は不審とみなされる | https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy |
| UA に情報 URL | CCBot は `CCBot/2.0 (https://commoncrawl.org/faq/)`。Scrapy は `Scrapy/VERSION (+https://scrapy.org)` が既定で、ドキュメントは識別と連絡先 URL・メールの記載を勧める | https://commoncrawl.org/faq、https://docs.scrapy.org/en/latest/topics/settings.html |
| 429・5xx で負荷を下げる | Google は、クロール速度を下げたいときに 500・503・429 を返すとし、`Retry-After`(秒または絶対日時)を付けられる。一時的な措置で、1〜2 日を超えると URL が索引から落ちうると警告 | https://developers.google.com/search/docs/crawling-indexing/reduce-crawl-rate |
| 適応的な間隔 | Common Crawl は 429・5xx で後退するアダプティブなバックオフと、同一サイトへの次の要求までの数秒の待機を記す。Scrapy の AutoThrottle は `latency / TARGET_CONCURRENCY` を目標の間隔とし、非 200 の応答は遅延を「増やすのみで減らさない」。`DOWNLOAD_DELAY` が下限 | https://commoncrawl.org/faq、https://docs.scrapy.org/en/latest/topics/autothrottle.html |
| Scrapy の既定 | `DOWNLOAD_DELAY` は 1(ライブラリのフォールバックは 0)、`CONCURRENT_REQUESTS_PER_DOMAIN` は 1(フォールバック 8)、`ROBOTSTXT_OBEY` は True(フォールバック False)。前者は `startproject` のテンプレートの値。`DOWNLOAD_DELAY_JITTER` の既定 0.5(2.19.0 で追加) | https://docs.scrapy.org/en/latest/topics/settings.html |
| Scrapy の再試行 | `RETRY_HTTP_CODES` の既定は `[408, 429, 500, 502, 503, 504, 522, 524]`、`RETRY_TIMES` は 2。ドキュメントに Retry-After の尊重の記述なし | https://docs.scrapy.org/en/latest/topics/downloader-middleware.html |
| Fess | 設定項目に「スレッド数」「間隔(各スレッドが URL 間で待つ時間)」。fess-crawler の README は `HostIntervalController` が Crawl-delay・Request-rate・バックオフに従うと記す | https://fess.codelibs.org/ja/15.3/admin/webconfig-guide.html、https://github.com/codelibs/fess-crawler |
| urllib3(既存の依存)の `Retry` | 429・503・413 で `Retry-After` を尊重(`respect_retry_after_header` の既定 True)。秒数または HTTP-date をパースし、過去の日付は 0。上限 `retry_after_max` の既定は 21600 秒(6 時間)。`backoff_factor` の既定 0、`backoff_max` の既定 120、`backoff_jitter`(2.0.0 で追加)。`allowed_methods` の既定は冪等メソッド。**Retry-After の上限(6 時間)の導入は 2.6.3(2026-01-07)。Loreley の `urllib3>=2.2` の下限だと、この上限は保証されない**(解釈) | https://urllib3.readthedocs.io/en/stable/reference/urllib3.util.html、retry.py、CHANGES.rst |

### 5.3 注意(解釈)

- 429 の Retry-After の尊重は、RFC 6585 が任意(MAY)としており、サーバーが付けないこともある。付けない場合の待機時間は仕様に規定がなく、実装ごとの方針になる。
- Retry-After の値が極端に大きい場合の上限は、urllib3 が 6 時間としている以外は、今回確認した範囲では規定が見つからなかった。

---

## 6. 既存クローラの設計(参考。各項目は概要のみ)

位置づけ: Loreley の列挙・取得モデルに合うかを判断するための参考であり、採用の推奨ではない。

### 6.1 Scrapy 2.20.0(BSD-3-Clause、`requires_python >=3.11`。公式ドキュメントとソースで確認)

| 項目 | 設計の概要 | 出典 |
|---|---|---|
| URL の管理・重複排除 | スケジューラがリクエストを保持し、`RFPDupeFilter` がフィンガープリント(正規化 URL・method・body の SHA1。ヘッダは含めない。フラグメントは既定で除外)で重複を除く。`DiskDupeFilter`(SQLite で保存。2.20.0 で追加)を選べる。スケジューラのメモリキューは LIFO が既定(`PickleLifoDiskQueue` のディスクキューも)。`DEPTH_PRIORITY` で幅優先・深さ優先を切り替え | settings、request-response |
| 探索の範囲 | `OffsiteMiddleware`(`allowed_domains` とそのサブドメイン。空なら全許可)。`DEPTH_LIMIT`(既定 0 = 無制限) | downloader-middleware、settings |
| リダイレクト | `RedirectMiddleware`: 3xx(301・302・303・307・308)を自動で追い、`REDIRECT_MAX_TIMES` の既定は 20。`redirect_urls`・`redirect_reasons` を記録 | downloader-middleware |
| 取得の制限 | `DOWNLOAD_MAXSIZE` 1 GiB(超えると中断)、`DOWNLOAD_WARNSIZE` 32 MiB、`DOWNLOAD_TIMEOUT` 180 秒、`COMPRESSION_MAX_ENCODINGS`(連鎖するエンコーディングの上限、既定 1)。圧縮・展開後サイズと `DOWNLOAD_MAXSIZE` の関係はドキュメントに明記なし(未確認) | settings、downloader-middleware |
| robots | `RobotsTxtMiddleware`、既定のパーサは Protego。オリジンごとにメモリ上にキャッシュし期限なし。取得に例外があれば許可(パーサ None)。ステータスコードは見ない(本文を解析) | robotstxt.py |
| サイトマップ | `SitemapSpider`(索引の再帰、robots.txt の `Sitemap` 行、gzip は上限つきで展開) | spiders、sitemap.py |
| モデル | リクエストを投入してコールバックで結果を処理する非同期の push 型 | 全体 |

### 6.2 Fess Crawler(codelibs/fess-crawler。README と Fess 15.3 の管理ガイドのみ。ソースは未確認)

| 項目 | 概要 | 出典 |
|---|---|---|
| 構成 | Crawler → CrawlerThread → CrawlerClient → ResponseData → RuleManager → ResponseProcessor → Transformer → Extractor。子 URL は UrlQueueService へ。`UrlFilter` が URL のキューへの投入を制御 | README |
| URL の管理 | キューは既定でメモリ。OpenSearch モジュールでキューと結果を OpenSearch に置換できる | README |
| 範囲・上限 | 包含・除外の URL パターンは Java 形式の正規表現。深さ(`maxDepth` 既定 -1 = 無制限)、最大アクセス数(`maxAccessCount` 既定 0 = 無制限)。管理画面の設定: 深さ、最大アクセス数、UA、スレッド数、間隔 | README、Fess 15.3 の管理ガイド |
| robots | オリジンごとに 1 回取得。RFC 9309 準拠(最長一致、`*`・`$`)、リダイレクト 5 hop、4xx は全許可、429・5xx・到達不能は URL を延期してオリジンをバックオフ。`robotsTxtAllowOnUnavailable`(既定 false)。サイトマップは機能として挙げられるが詳細の記述なし | README |
| 間隔 | `HostIntervalController` が Crawl-delay・Request-rate・バックオフを待つ。`DefaultIntervalController` はどれも待たない | README |
| 重複排除 | README に記述なし | README |

### 6.3 Loreley のモデルとの関係(解釈。確認した事実からの読み)

- connector-web-v0.3 の記述: 列挙と取得が交互になり、`next()` の中で HTTP 取得が起きる(3.3 の 7、論点 B)。訪問済み集合と frontier(未処理の待ち行列)を Connector が持つ必要がある。
- Scrapy・Fess はどちらもスケジューラ+フィルタ(重複排除)+範囲・深さの制御+ホストごとの間隔制御を別々の部品にしている。この部品分割と、フィンガープリントによる重複排除、`DEPTH_PRIORITY` のような探索順の制御の考え方は参考になる。
- 一方、リクエスト投入とコールバックの非同期 push 型(Scrapy)、スレッド+キュー(Fess)は、同期の pull 型(`next()` が `DocumentRef` を 1 つずつ返す)とは形が違うため、フレームワークごとの採用は前提にしない。

---

## 7. 設計判断(CW-U)への入力の対応表(事実の整理。推奨ではない)

| CW-U | 関係する事実(節) |
|---|---|
| CW-U-1(URL 正規化) | 4.1(RFC 3986 の種類)、4.2(WHATWG との差)、4.3(urllib.parse の癖)、4.4(ライブラリ)、4.5(クエリの並び替え・トラッキング除去は RFC の正規化外)。4096 バイトの `external_id` 上限、サイトマップの `<loc>` は 2,048 文字未満 |
| CW-U-2(リダイレクト・同一内容の複数 URL) | RFC 9309 の robots.txt 用のリダイレクト(5 回以上追う)、Scrapy の `REDIRECT_MAX_TIMES`=20。一般のページのリダイレクトの仕様の整理は R1 の範囲 |
| CW-U-4(サイトマップ) | 3 章(上限、lastmod の意味、範囲の規定と Scrapy の検査範囲、パース手段) |
| CW-U-5(robots.txt) | 2 章(RFC の規定、実装ごとの差、3.12 の標準パーサの制約、キャッシュ 24 時間) |
| CW-U-7(レート制限・ペーシング・User-Agent) | 5 章(Retry-After の形式、429 は MAY、UA の連絡先、Scrapy の既定、urllib3 の Retry)、2.3(Crawl-delay) |
| CW-U-8・I-40(一時失敗の吸収) | 5.2 の urllib3 `Retry`(冪等メソッド、上限つきバックオフ、Retry-After)と Scrapy のリトライ(`RETRY_TIMES`=2)。Loreley の契約との整合は D1 の判断 |
| CW-U-17(URL 内の秘密情報) | 本調査では扱わない(URL に含まれるクエリ・ユーザー情報の正規化規則は 4 章) |

---

## 出典(開いて確認したもの)

| 情報 | URL | 公開/更新日 | 種別 | 状態 |
|---|---|---|---|---|
| RFC 9309(Robots Exclusion Protocol) | https://www.rfc-editor.org/rfc/rfc9309.html | 2022-09 | 公式 | 開いて確認(2 回) |
| RFC 9110(Retry-After、503、UA) | https://www.rfc-editor.org/rfc/rfc9110.html | 2022-06 | 公式 | 開いて確認(オフセット指定で該当節) |
| RFC 6585(429) | https://www.rfc-editor.org/rfc/rfc6585.html | 2012-04 | 公式 | 開いて確認 |
| RFC 9112(同時接続) | https://www.rfc-editor.org/rfc/rfc9112.html | 2022-06 | 公式 | 開いて確認 |
| RFC 3986 第 6 章ほか | https://www.rfc-editor.org/rfc/rfc3986.html | 2005-01 | 公式 | 開いて確認(6.2.1〜6.2.4 は 2 回目の取得で確認) |
| WHATWG URL Standard | https://url.spec.whatwg.org/ | Living Standard | 公式 | 開いて確認(全文の一部。目的・差分の主要点) |
| CPython `robotparser.py`(3.12) | https://raw.githubusercontent.com/python/cpython/3.12/Lib/urllib/robotparser.py | 取得日 2026-12-17 | 公式(ソース) | 開いて確認 |
| CPython `robotparser.py`(main) | https://raw.githubusercontent.com/python/cpython/main/Lib/urllib/robotparser.py | 取得日 2026-12-17 | 公式(ソース) | 開いて確認 |
| `urllib.robotparser` ドキュメント(3.12) | https://docs.python.org/3.12/library/urllib.robotparser.html | - | 公式 | 開いて確認 |
| gh-138907 | https://github.com/python/cpython/issues/138907 | 2025-09-15 起票、2026-05-04 クローズ | 一次 | 開いて確認 |
| PR #149374(3.14 backport) | https://github.com/python/cpython/pull/149374 | 2026-05-04 | 一次 | 開いて確認 |
| robotparser の議論 | https://discuss.python.org/t/about-robotparser/103683 | 2025 年 | 一次 | 開いて確認 |
| Python の版の状態 | https://devguide.python.org/versions/ | - | 公式 | 開いて確認 |
| protego README・CHANGELOG・pyproject | https://github.com/scrapy/protego(raw の README.rst、CHANGELOG.rst、pyproject.toml) | 0.7.0 = 2026-09-21 | 公式 | 開いて確認 |
| protego PyPI | https://pypi.org/pypi/protego/json | 2026-09-21 | 公式 | 開いて確認 |
| CVE-2026-55520(protego) | https://advisories.gitlab.com/pypi/protego/CVE-2026-55520/ ほか | 2026-06/08 | 記事・データベース | 検索結果のみ(未確認。ページ本文は取得していない) |
| Google robots.txt | https://developers.google.com/search/docs/crawling-indexing/robots/robots_txt | - | 公式 | 開いて確認 |
| sitemaps.org Protocol | https://www.sitemaps.org/protocol.html | - | 公式 | 開いて確認(2 回) |
| Google サイトマップ | https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap ほか large-sitemaps | - | 公式 | 開いて確認 |
| Python XML の脆弱性 | https://docs.python.org/3.12/library/xml.html | - | 公式 | 開いて確認 |
| usp(PyPI・docs) | https://pypi.org/pypi/ultimate-sitemap-parser/json、https://ultimate-sitemap-parser.readthedocs.io/en/stable/ | 2026-11-25 | 公式 | 開いて確認 |
| `urllib.parse`・`codecs` ドキュメント(3.12) | https://docs.python.org/3.12/library/urllib.parse.html、https://docs.python.org/3.12/library/codecs.html | - | 公式 | 開いて確認 |
| `idna` パッケージ | https://github.com/kjd/idna | - | 公式 | 開いて確認 |
| w3lib(PyPI・NEWS・docs) | https://pypi.org/pypi/w3lib/json、https://raw.githubusercontent.com/scrapy/w3lib/master/NEWS、https://w3lib.readthedocs.io/en/latest/w3lib.html | 2026-11-05 | 公式 | 開いて確認 |
| frostwork | https://pypi.org/project/frostwork/ | 2026-11-05 | 公式 | 開いて確認 |
| url-normalize(PyPI・CHANGELOG) | https://pypi.org/pypi/url-normalize/json、https://raw.githubusercontent.com/niksite/url-normalize/master/CHANGELOG.md | 2026-11-19 | 公式 | 開いて確認 |
| yarl | https://pypi.org/project/yarl/、https://yarl.aio-libs.org/en/stable/api/ | 2026-09-15 | 公式 | 開いて確認(JSON は大きく途中まで) |
| rfc3986 | https://pypi.org/pypi/rfc3986/json、https://raw.githubusercontent.com/python-hyper/rfc3986/main/src/rfc3986/normalizers.py | 2022-01-10 | 公式 | 開いて確認 |
| ada-url | https://github.com/ada-url/ada-python、…/releases、https://pypi.org/pypi/ada-url/json | 4.1.2 | 公式 | 開いて確認(wheel 一覧・年は取得できず) |
| urllib3(`util/url.py`、`retry.py`、`CHANGES.rst`、ドキュメント) | https://raw.githubusercontent.com/urllib3/urllib3/main/src/urllib3/util/url.py ほか | 2.8.1 = 2026-12-15 | 公式 | 開いて確認 |
| Google クロール速度 | https://developers.google.com/search/docs/crawling-indexing/reduce-crawl-rate | - | 公式 | 開いて確認 |
| Wikimedia UA policy | https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy | - | 一次(運用者の方針) | 開いて確認 |
| Common Crawl FAQ | https://commoncrawl.org/faq | - | 一次(運用者) | 開いて確認 |
| Scrapy ドキュメント(settings、downloader-middleware、spiders、request-response、autothrottle) | https://docs.scrapy.org/en/latest/topics/…(各ページ) | 2.20.0 系 | 公式 | 開いて確認 |
| Scrapy ソース(robotstxt.py、spiders/sitemap.py) | https://raw.githubusercontent.com/scrapy/scrapy/master/… | 取得日 2026-12-17 | 公式(ソース) | 開いて確認 |
| Scrapy PyPI | https://pypi.org/pypi/scrapy/json | - | 公式 | 開いて確認(2.20.0・`>=3.11`。アップロード日は取得できず) |
| fess-crawler README | https://github.com/codelibs/fess-crawler | - | 公式(README) | 開いて確認(README のみ) |
| Fess 15.3 Web クロール設定 | https://fess.codelibs.org/ja/15.3/admin/webconfig-guide.html | - | 公式 | 開いて確認 |
| urljoin の議論 | https://discuss.python.org/t/is-urllib-parse-urljoin-harmful/109165 | 2026-09-21 | 一次(議論の起点のみ) | 開いて確認 |
| bpo-40594(urljoin の二重スラッシュ) | https://bugs.python.org/issue40594 | - | 一次 | 未確認(503 で取得失敗。タイトルのみ検索結果) |

## 見つからなかったもの・取れなかったもの

- bpo-40594 の本文(503)。
- ada-url の cp312 wheel のプラットフォーム一覧、4.1.2 の年(release 画面に年がない)。ライセンスは README が MIT、PyPI JSON が Apache-2.0 で食い違い、未解決。
- yarl のドット・セグメント除去の記述(取得したドキュメントになし)と cp312 wheel 名。
- CPython 3.13 への backport(PR #149376)がマージされたかどうか。標準の `urllib.request` が robots.txt 取得時にたどるリダイレクトの最大回数と、接続失敗時の `read()` の挙動。
- Fess Crawler のソースレベルの確認(robots・サイトマップ・重複排除)。README の記述のみ。サイトマップと重複排除の詳細は README にもなし。
- RFC 3986 6.2.3 の末尾スラッシュの扱いの原文(今回の抜粋になし)。
- CVE-2026-55520 の advisory 原文(検索結果の要約のみ)。CVSS は情報源間で食い違う。
- サイトマップの範囲外 URL の混入への対処について、Scrapy 以外の実装・慣行を示す一次情報(探した切り口: usp のドキュメント、sitemaps.org、Google のドキュメント)。
- 探していない切り口: Crawl-delay の各検索エンジンの意味の差(Bing・Yandex)、同一ホストの同時接続数に関する各クローラの既定値、defusedxml の保守状況、sitemap の gzip の展開上限に関する他実装、`urllib.request` 以外のクライアントの robots 取得。

## 確度と不確かな点

- 確認済み(単一の公式一次情報で確定してよいもの): RFC 9309・9110・6585・9112・3986 の規定、CPython 3.12 のソースの挙動、sitemaps.org の上限・範囲規定、PyPI の各版・日付、Scrapy・urllib3 のドキュメント・ソースの記述。
- 複数ソースで裏取りできたもの: 標準 `robotparser` が旧仕様(最初の一致、ワイルドカード未対応)であること(3.12 のソースと discuss.python.org の整理と PR の変更点)。w3lib 2.6.0 の `frostwork` 依存(PyPI JSON と NEWS)。Google と RFC の 5 回リダイレクト・4xx の扱い。
- 単一ソース・未確認・食い違い: 第 2.2(c)の Fess の列、第 6.2、protego の CVE の重大度、ada-url のライセンス、protego の `requires-python`(PyPI 0.7.0 は `>=3.10`、master の pyproject は `>=3.11`)、protego の 0.4.0 の日付(CHANGELOG 2024-11-15、PyPI 表 2025-01-17)。
- WebFetch は要約を返すため、引用は取得結果に含まれていたものに限った。細部(数値・版)は、再確認が必要になったら原文を開き直すこと。
- 古くなりうる情報: 各ライブラリの最新版(2026-12-17 時点)。w3lib・url-normalize は直近 1 年で挙動が変わる改版が続いている。
- 依頼者が追加で判断・確認すべきこと: ライセンス(usp は GPL-3.0-or-later)、w3lib の新依存(Rust 拡張を含む frostwork)の許容、Python 3.12 のままで RFC 9309 準拠の robots 処理が必要かどうか(標準 `robotparser` は 3.12 では未対応)。推奨は後続の tech-advisor に委ねる。
