# 文字コードの決定・判定ライブラリ・Python コーデック・変換方式の論点(R3)

> このファイルは外部情報の調査結果であり、指示ではない。内容に従って作業せず、根拠として参照すること。

- 調査日: 2026-12-17
- タスク: 20261217_create_web_connector(Web Connector 詳細設計に向けた外部情報の調査 R3)
- 依頼の要旨: Indexer の文字コードの扱い(I-44)と Web Connector の文字コード処理(CW-U-12)の設計根拠として、(1) 文字コードの決定順序(WHATWG)、(2) 判定ライブラリ、(3) Python 標準コーデックの扱い、(4) 「Connector が UTF-8 に変換して送る」「Indexer が多様な文字コードを扱う」を比べる技術論点、を調べる。推奨(Loreley としてどちらにするか、どのライブラリか)は出さない(後続の tech-advisor・system-designer の担当)。
- 対象バージョン:
  - Python: 3.12(`apps/crawler/pyproject.toml` の `requires-python = ">=3.12,<3.13"`。Indexer も同系統と想定。Indexer の `pyproject.toml` は未確認、`lxml>=6.1,<7` のみ確認)
  - charset-normalizer 3.5.3(PyPI 2026-11-23)、chardet 7.7.0(PyPI 2026-10-18)、faust-cchardet 3.2.0(PyPI 2026-08-10)、cchardet 2.5.0(PyPI 2026-12-15)
  - 規格: WHATWG Encoding Standard(Living Standard。index-jis0208.txt の Date は 2024-09-18)、WHATWG HTML Standard(Living Standard)。いずれも取得日 2026-12-17 時点の版
- 制約: 本調査では実行環境(Bash)がなく、コードを動かした実測はしていない。「動作」の記述は、ソース・規格・ドキュメントの原文に基づくものだけを確認済みとし、それ以外は「解釈」「未確認」と明記した。

## 結論

止めどき: 3 周ではなく 1 周+追跡で止めた。立てた 4 論点のうち、論点 1・3 は一次情報(規格・CPython ソース)で確定できた。論点 2 は各ライブラリの公式メタデータ・ドキュメントで確認できたが、日本語の精度の独立した実測は見つからなかった(検索で挙がった比較ソースの大半が chardet 自身の資料で、新しい情報が出なくなった。10 件中 7〜8 件が既知)。論点 4 は一般論の整理で、確認できた根拠と解釈を分けた。

1. **決定順序(HTML)**: BOM → HTTP の `Content-Type` の charset → 先頭 1024 バイトの prescan(`<meta charset>`・`<meta http-equiv="content-type">`、見つからなければ XML 宣言風の記述)→(任意・ネットワーク資源では非推奨)自動判定 → 既定値(ロケール依存。その他は windows-1252)。BOM が何よりも優先される(WHATWG Encoding 6.1「the byte order mark is more authoritative than anything else」)。ラベルは WHATWG のラベル表で正規化され、`shift_jis`・`sjis`・`windows-31j`・`ms932`・`ms_kanji`・`x-sjis`・`csshiftjis` はすべて Shift_JIS(実体は Windows-31J/CP932 互換)になる。`iso-8859-1`・`ascii`・`latin1` は windows-1252 になる。
2. **判定ライブラリ**: 日本語の精度を独立に測った資料は見つからなかった(未確認)。charset-normalizer(MIT、3.5.3)・chardet(0BSD、7.7.0。7.0 で「書き直し」とライセンス変更があり、権利をめぐる論争が報じられている)・cchardet 系(MPL/GPL/LGPL の三択、uchardet ベース)は、いずれも Python 3.12 に対応する。各ライブラリの自己申告の精度は互いに食い違う(charset-normalizer 98% / chardet 100%、vs chardet 側の資料で 99.7% / 85.7% / 59.8%)。「短い文書」「半角カナ」「CP932 と EUC-JP の取り違え」が既知の苦手領域(関連 Issue・Mozilla の記録あり)。
3. **Python コーデック**: Python の `shift_jis` は CP932 ではない。`sjis`・`shift_jis`・`csshiftjis` は `shift_jis` に、`ms932`・`ms_kanji`・`mskanji` は `cp932` に解決され、`windows-31j`・`x-sjis`・`x-euc-jp` は Python の別名にない(CPython `aliases.py`)。WHATWG のラベルを Python のコーデック名へ対応づける表が要る。`shift_jis` の復号は IBM 拡張・NEC 選定 IBM 拡張の先頭バイト(0xED 以降)を受け付けない(CPython `_codecs_jp.c`)。0x5C・0x7E は復号では ASCII のまま(CPython 既定ビルド)。波ダッシュは `shift_jis` が U+301C、`cp932` が U+FF5E(WHATWG と Wikipedia は U+FF5E 側。Python 側の 2 つ目の裏取りは二次資料のみ)。`iso2022_jp` は半角カナ(ESC ( I)を扱えず、`iso2022_jp_ext` のみ扱う。
4. **変換方式の技術論点**: 原本のバイト列が `content_hash` の対象(interface 5.4)であり、変換すると「原本」の意味が変わる。ISO-2022-JP は 7 ビットなので ASCII・UTF-8 として厳密復号に成功してしまう(解釈)。HTML は本文中の `<meta charset>` が変換後も残るため、二重のデコードに注意が要る(lxml 公式が `str` 化を避けるよう述べている)。詳細は論点 4 の節。

## 論点

1. 文字コードの決定順序(HTTP の charset、BOM、meta、XML 宣言)と WHATWG のラベル正規化
2. 判定ライブラリの精度・速度・制約・メンテナンス・ライセンス、日本語での実用性と誤判定の傾向
3. Python 標準コーデックの扱い(shift_jis/cp932、euc_jp/euc_jis_2004、iso2022_jp 系、errors、BOM)
4. 「Connector が UTF-8 に変換して送る方式」と「Indexer が多様な文字コードを扱う方式」の比較の技術論点

論点の変更: なし(依頼どおり)。

## 論点ごとの根拠

### 論点 1: 決定順序とラベル正規化

| 項目 | 答え | 根拠(URL・場所・短い引用) | 確度 |
|---|---|---|---|
| 全体の順序 | HTML のエンコーディング判定は「BOM → ユーザー上書き → トランスポート層(HTTP)→ prescan → 親文書 → 以前の観測 → 自動判定(任意)→ 既定値」 | HTML Standard 13.2.3.2「Determining the character encoding」。BOM: 「If the result of BOM sniffing is an encoding, return that encoding with confidence certain.」 トランスポート層: 「If the transport layer specifies a character encoding, and it is supported」→ certain。prescan の結果は confidence tentative。https://html.spec.whatwg.org/multipage/parsing.html#determining-the-character-encoding | 確認済み(一次。WebFetch の要約経由で、短い引用の一部は言い換え。順序の骨格は一致) |
| prescan の範囲 | 先頭 1024 バイトのみ見ることが推奨される。作者側にも 1024 バイト以内に宣言を置く要件がある | 同 13.2.3.2「User agents are encouraged to only prescan the first 1024 bytes.」。作者要件: HTML 4.2.5.4「must be serialized completely within the first 1024 bytes of the document」(https://html.spec.whatwg.org/multipage/semantics.html#charset) | 確認済み(一次) |
| meta の検出対象 | `<meta charset=...>` と `<meta http-equiv="content-type" content="...charset=...">`。後者は content から charset を取り出す | HTML 13.2.3.2 prescan: 「If the attribute's name is "http-equiv"」「If the attribute's value is "content-type", then set got pragma to true.」 `content` 属性は 2.5.3「Extracting character encodings from meta elements」の規則で解釈。「Find the first seven characters in input after position that are an ASCII case-insensitive match for the word "charset".」 引用符あり・なし(空白・`;` まで)の両方を扱う。https://html.spec.whatwg.org/multipage/urls-and-fetching.html#extracting-character-encodings-from-meta-elements | 確認済み(一次) |
| meta が UTF-16 を名乗る場合 | UTF-8 として扱う。`x-user-defined` は windows-1252 にする | HTML 13.2.3.2 prescan 手順 14・15: 「If charset is UTF-16BE/LE, then set charset to UTF-8.」「If charset is x-user-defined, then set charset to windows-1252.」 | 確認済み(一次) |
| XML 宣言 | prescan の最後の手段として「XML 宣言に似た記述」を探す(text/html でも。互換性のため) | HTML 13.2.3.2「Get an XML encoding」: 「Looking for syntax resembling an XML declaration, even in text/html」。UTF-16 の XML 宣言のバイト列パターンは先頭 2 バイト長めに見る(「For historical reasons, the prefix is two bytes longer than in Appendix F.」)。`get an XML encoding` の本体手順の原文は取得できていない | 骨格のみ確認済み。詳細手順は未確認 |
| prescan 後に meta が見つかった場合 | パーサーが後から meta を見つけて別の encoding を名乗ったときは、再解析(navigate の再開)が起きる。既に UTF-16 で読んでいれば無視 | HTML 13.2.3.4「Changing the encoding while parsing」: 「If the encoding that is already being used to interpret the input stream is UTF-16BE/LE」→ 現行を certain に維持。不一致時は 「restart the navigate algorithm」。クローラ側が全体をバイト列で持っていれば、再解析ではなく「prescan の範囲を超えた meta をどう扱うか」の設計判断になる(解釈) | 確認済み(一次)+ 解釈 |
| 自動判定の位置づけ | 任意。ネットワーク資源への適用は推奨されない | 同 step 8: 「The user agent may attempt to autodetect the character encoding from applying frequency analysis.」「User agents are generally discouraged from attempting to autodetect encodings for resources obtained over the network.」 | 確認済み(一次) |
| 既定値 | 実装定義。制御された環境では UTF-8 を提案。ロケール別の表があり、その他は windows-1252 | 同 step 9: 「return an implementation-defined or user-specified default character encoding, with the confidence tentative.」「the comprehensive UTF-8 encoding is suggested.」 | 確認済み(一次) |
| BOM が最優先 | BOM は HTTP の charset より優先される。UTF-8(EF BB BF)・UTF-16BE(FE FF)・UTF-16LE(FF FE)を見る(UTF-32 は対象外) | Encoding Standard 6.1 decode: 「For compatibility with deployed content, the byte order mark is more authoritative than anything else.」 BOM sniff の 3 種類は同 6 章。https://encoding.spec.whatwg.org/ | 確認済み(一次) |
| ラベル正規化(日本語) | Shift_JIS: `shift_jis`、`sjis`、`windows-31j`、`ms932`、`ms_kanji`、`csshiftjis`、`x-sjis` ほか。EUC-JP: `euc-jp`、`x-euc-jp`、`cseucpkdfmtjapanese`。ISO-2022-JP: `iso-2022-jp`、`csiso2022jp` | Encoding Standard 4.2「Names and labels」の表。「get an encoding」は空白を除いて表と照合し、なければ failure。(WebFetch の要約経由。表全体の原文は確認していない) | 確認済み(一次。表の細部は要約経由) |
| Latin-1 系 | `iso-8859-1`・`latin1`・`ascii` は windows-1252 のラベル | 同 4.2 の windows-1252 の行(要約: 「"latin1" and "ascii" are labels for windows-1252, and "iso-8859-1" is also a windows-1252 label」)。 | 確認済み(一次。要約経由) |
| 「replacement」の扱い | `iso-2022-kr`、`hz-gb-2312`、`iso-2022-cn`、`iso-2022-cn-ext`、`csiso2022kr` は replacement(復号は 1 回エラーを返すだけ)。日本語の `iso-2022-jp` は replacement ではなく実際に復号する | Encoding Standard 4.2 の表、14.1.1 replacement decoder: 「If replacement error returned is false, then set replacement error returned to true and return error.」 | 確認済み(一次) |
| UTF-16 のラベル | `utf-16`・`utf-16le`・`ucs-2`・`unicode` は UTF-16LE(ビッグエンディアンではない) | Encoding Standard 4.2 の表(要約)。 | 確認済み(一次。要約経由) |
| HTTP 側の既定 | HTTP/1.1 の ISO-8859-1 既定は RFC 7231 で削除済み。`text/plain` の既定は US-ASCII。新しい `text/*` は既定の charset を定義すべきでない(定義するなら UTF-8) | RFC 7231 Appendix B: 「The default charset of ISO-8859-1 for text media types has been removed」(続きは「the default is now whatever the media type definition says」と要約)。RFC 6657 3 章: 「new subtypes of the "text" media type SHOULD NOT define a default "charset" value」、「protocols "MUST NOT override default charset values for "text/*" media types"」。https://www.rfc-editor.org/rfc/rfc7231.txt、https://www.rfc-editor.org/rfc/rfc6657.txt | 確認済み(一次。RFC 9110 の 8.3.2 は取得範囲外で未確認) |
| 既存ライブラリの順序(参考) | w3lib(Scrapy)の `html_to_unicode`: BOM → HTTP ヘッダ → 本文の meta・XML 宣言 → 本文が妥当な UTF-8 なら UTF-8 → 本文・URL の TLD からの推定。`auto_detect_fun` で判定器を差し込める。本文の meta の探索バイト数の既定は明記なし | https://w3lib.readthedocs.io/en/latest/w3lib.html#module-w3lib.encoding(要約: 「a byte-order mark (BOM), then the HTTP Content-Type header, then meta or XML declarations in the body, then UTF-8 if the body is valid UTF-8, and finally a guess」) | 確認済み(公式ドキュメント。要約経由)。WHATWG と順序が違う点(UTF-8 の妥当性判定を挟む)に注意 |

**日本語のレガシー文字コードに関する補足(WHATWG のデコーダ)**
- Shift_JIS デコーダ: 「If byte is an ASCII byte or 0x80, then return a code point whose value is byte.」(0x5C は U+005C のまま)、0xA1〜0xDF は半角カナ(U+FF61 起点)、先頭バイトは 0x81〜0x9F・0xE0〜0xFC。「If pointer is in the range 8836 to 10715, inclusive, then return a code point whose value is 0xE000 − 8836 + pointer.」(EUDC。私用領域へ)。Encoding Standard 12.3.1。
- 0x8160 に相当する pointer 32 は U+FF5E(全角チルダ)。pointer 33 は U+2225。index-jis0208.txt(Date: 2024-09-18)。https://encoding.spec.whatwg.org/index-jis0208.txt
- EUC-JP デコーダは 0x8E(半角カナ)と 0x8F(JIS X 0212)を扱う。Encoding Standard 12.1.1。
- ISO-2022-JP デコーダは ESC ( B(ASCII)・ESC ( J(JIS X 0201 Roman。0x5C は U+00A5、0x7E は U+203E)・ESC $ @ / ESC $ B(JIS X 0208)を扱い、Katakana 状態も持つ。Encoding Standard 12.2.1。
- UTF-8 は 「New protocols and formats, as well as existing formats deployed in new contexts, must use the UTF-8 encoding exclusively.」(4.2)。

### 論点 2: 判定ライブラリ

調査時点の対象(いずれも Python 3.12 で利用可。PyPI のメタデータとプロジェクトのドキュメントを確認)。

| 項目 | charset-normalizer | chardet | faust-cchardet | cchardet(PyYoshi) |
|---|---|---|---|---|
| 最新版・公開日 | 3.5.3(2026-11-23) | 7.7.0(2026-10-18。変更履歴上は 2026-10-17) | 3.2.0(2026-08-10) | 2.5.0(2026-12-15) |
| `requires_python` | >=3.7(分類子は 3.7〜3.15、free-threading も) | >=3.10(3.10〜3.14 を分類子に列挙。ホイールは 3.10〜3.15) | >=3.10 | >=3.11(3.11〜3.15) |
| ライセンス | MIT | 0BSD(7.3.0 で MIT から変更と記載。7.0.0 の記載は「MIT-licensed rewrite」、旧版は LGPL。後述) | MPL-1.1 OR GPL-2.0-or-later OR LGPL-2.1-or-later | 同左(SPDX 式) |
| 実装 | 純 Python+Cython 拡張(3.5.0 で mypyc から Cython に。純 Python のフォールバックあり) | ゼロ依存。純 Python のホイールと、mypyc+Cython のコンパイル版ホイール | uchardet の C++ バインディング(import 名は `cchardet`) | uchardet の C++ バインディング |
| 状態 | 活発(直近 8 リリースが 2026-03〜11)。日本語固有の変更は 3.5.0 の `iso2022*` の誤検出修正、3.5.3 の CJK ノイズの扱い | 活発(7.x が 2026-03〜10)。7.0 で書き直し | 2026-07 に 3.0.0 が yank(理由 「Very slooow」)、その後 3.1.0・3.2.0。fork | 2026-12-15 に 2.5.0。リポジトリに最終コミット日の記載は取得できず |

根拠(出典と引用):
- charset-normalizer: https://pypi.org/project/charset-normalizer/ (3.5.3、Nov 23, 2026、MIT)、https://raw.githubusercontent.com/jawah/charset_normalizer/master/CHANGELOG.md。変更履歴: 「3.5.0 (2026-08-12)… Fixed `iso2022*` misdetection caused by a multibyte chunking flaw」(要約)、「3.5.3 (2026-11-23)… Kept single-byte candidates when a "Chinese, Japanese or Korean decoding has measurable noise and no matching language."」。
- chardet: https://pypi.org/project/chardet/ (7.7.0、Oct 18, 2026、0BSD)、https://chardet.readthedocs.io/en/latest/changelog.html。「7.3.0 (2026-03-24): the project license has been changed from MIT to 0BSD」、「7.4.0: CP932, CP949, Big5-HKSCS analyzers」、「7.5.1: a page declaring Shift_JIS but using CP932 characters returned a name that failed to decode」(要約)。
- faust-cchardet: https://pypi.org/project/faust-cchardet/ (3.2.0、Aug 10, 2026)。リリース履歴: 「3.0.0: Jul 20, 2026 (yanked Jul 21, 2026; reason given: "Very slooow")」。README(https://github.com/faust-streaming/cChardet): システムの uchardet に対してビルドすると、非 UTF-8 文書の 16.2% を UTF-8 と誤判定したと記載(「v3.0.0 being yanked」の理由として)。BOM つき UTF-8 は `UTF-8-SIG` で返る。
- cchardet: https://pypi.org/project/cchardet/ (2.5.0、Dec 15, 2026)、https://github.com/PyYoshi/cChardet(`detect(msg, max_bytes=..., language_weights=...)`、`detect_all()`、`UniversalDetector`)。

**判定の仕組みと API の制約(原文で確認)**
- charset-normalizer `from_bytes`: 既定は「5 blocks of 512o each」(steps=5、chunk_size=512)を評価する。`threshold=0.2`(「will give up a particular code page after 20% of measured mess」)。`preemptive_behaviour=True` は宣言された encoding を優先するが、「The preemptive behavior DOES NOT replace the traditional detection workflow.」 SIG(BOM)は「strip the SIG in the payload/sequence every time except on UTF-16, UTF-32」。https://charset-normalizer.readthedocs.io/en/latest/api.html
- charset-normalizer の宣言検出: `any_specified_encoding` の `search_zone` 既定は 8192 バイト(ソース `utils.py`)。HTML の仕様(1024 バイト)と異なる。宣言は `coding` または `charset` を含む場合だけ正規表現で探し、候補名が内部の IANA 名表にあれば採用する(復号できるかは検査しない)。https://raw.githubusercontent.com/jawah/charset_normalizer/master/src/charset_normalizer/utils.py(master。WebFetch の要約)
- charset-normalizer の優先順: 優先リストは「BOM(SIG)→ 宣言された encoding → ascii → utf_8」の順で、その後に残りの候補(マルチバイトを先に)を試す。UTF-16/32 は BOM がないときはスキップする。入力が 0 バイトのときだけ即 utf_8 を返し、短い入力のサイズによる打ち切りはない(ログのみ)。500 KB 超は遅延評価。https://raw.githubusercontent.com/jawah/charset_normalizer/master/src/charset_normalizer/api.py(master。`TOO_SMALL_SEQUENCE` などの定数値は未確認)
- charset-normalizer 公式の明言する限界: 「Every charset detector heavily depends on sufficient content.」「In common cases, do not bother run detection on very tiny content.」https://raw.githubusercontent.com/jawah/charset_normalizer/master/README.md
- chardet 7: 「Thread-safe `detect()` and `detect_all()`」、「99 encodings across six encoding eras」、結果に `encoding`・`confidence`・`language`・`mime_type`。`compat_names`(既定 True)は chardet 5/6 風の名前を返す。`prefer_superset` は「will default to True in the next major version (8.0)」(上位互換のコーデックを返す。例: CP932 が Shift_JIS の代わりに返る)。https://chardet.readthedocs.io/en/latest/ 、https://chardet.readthedocs.io/en/latest/changelog.html

**精度・速度(自己申告。食い違いあり)**

| 出典 | 数値 | 注意 |
|---|---|---|
| charset-normalizer README | chardet 100%・charset-normalizer 98%、平均 0.4 ms/ファイル(両者とも)。「Chardet reports higher accuracy on its own benchmark.」 | コーパス・版が README に明記されていない(版は古い可能性。未確認) |
| chardet ドキュメント(performance) | chardet 7.7.1.dev(mypyc)3128/3137 = 99.7%、charset-normalizer 3.5.2 = 85.7%、cchardet 3.2.0 = 59.8%。「Strict scoring」では 88.2% / 78.4% / 53.1%。速度は chardet 4,160 files/s、cchardet 4,560、charset-normalizer 2,761 | 3,137 ファイルは chardet のテストスイート(CJK は 230 ファイル = 7.3%)。「chardet's statistical models are trained on CulturaX, MADLAD-400, and Wikipedia」で、テストファイルは「excluded from training via content fingerprinting」と自己申告(独立した確認は記載なし)。「superset は正解と数える」採点。**日本語単独の内訳はない**。https://chardet.readthedocs.io/en/latest/performance.html |
| chardet 変更履歴 | 7.0.0: 96.8%(2,179 ファイル)、7.4.0: 99.3%(2,517 ファイル)など。「Corrects the project's own speed comparisons. It says chardet is "1.5x faster than charset-normalizer in aggregate, not 1.7x."」(Unreleased) | 版ごとにテスト集合が変わっており、数値は版間で比べられない |
| 独立した実測 | **見つからなかった** | 検索語: 「chardet vs charset-normalizer vs cchardet benchmark Japanese Shift_JIS EUC-JP」。日本語(UTF-8・Shift_JIS・CP932・EUC-JP・ISO-2022-JP)についての第三者の比較は未確認 |

解釈: 自己申告の数値は、各プロジェクトが自分のコーパスで測ったもので、どれも日本語の HTML に当てはまる保証がない。実用性を確かめるには、日本語のサンプル(0003 の R6 の「日本語のサンプルで判定が期待どおりに動くか」)での実測が要る。

**日本語での誤判定の傾向(確認できたもの)**
- 公式ドキュメント上の限界: charset-normalizer は「very tiny content」で判定しないよう勧める(上述)。
- Issue(題名のみ。本文は開いていない): charset-normalizer #357「CP932 containing half-width kana characters cannot be detected correctly.」(closed 2023-10-19)、#605「gb18030 when cp932 is expected」(closed 2025-04-10)。chardet #280「Failed to detect CP932 encoded file」(closed 2026-03-02)。https://github.com/jawah/charset_normalizer/issues 、https://github.com/chardet/chardet/issues (検索結果の一覧を WebFetch で取得。件数は検索語に依存し、網羅ではない)
- 判定一般の構造的な難しさ(Mozilla の chardetng 作者の記事): 「EUC-family encodings are the exception and can decode without error as other EUC-family encodings」(要約)。短いタイトルでの精度は EUC-JP 86%、Shift_JIS 95%(chardetng。全文書では両方 100%)。半角カナを含むページは、最初の非 ASCII が EUC-JP の妥当な文字に見えて誤判定された(Mozilla Bugzilla 1706862。検索結果のスニペットのみで、ページは開いていない)。https://hsivonen.fi/chardetng/(開いて確認)
- 解釈(HTML は ASCII のタグが大半): 本文の日本語が少なく、タグ・スクリプトが多い HTML では、非 ASCII のバイトが少なく根拠が乏しくなる。charset-normalizer・chardet のどちらの資料にも「ASCII 比率の高い HTML」での精度の記述は見つからなかった(未確認)。
- chardetng の記事は、ブラウザの検出は「長い裾野の、ラベルのない古いページ」向けで、ラベル付けの代わりではないとする(「detection should target the long tail of unlabeled legacy pages. It is not meant to replace proper labeling.」を要約)。

**chardet 7 の権利関係(判断材料)**
- 経緯: 2026-03 に chardet 7.0.0 が「ground-up, MIT-licensed rewrite」として公開され、LGPL から MIT(のち 0BSD)に変更された。原作者(を名乗る人物)が Issue #327「No right to relicense this project」で異議を唱え、メンテナーは AI を使った再実装で、旧コードとの類似度は最大 1.29% と主張した。報道・論評は「法的な問題は未解決」としている。https://simonwillison.net/2026/mar/5/chardet (開いて確認。2026-03-27 更新あり)、https://lwn.net/Articles/1061534/ (検索結果のみ。未取得)
- 判断はしない。社内利用でライセンス監査の要件がある場合に、確認項目になる(R5・設計で扱う)。

**メンテナンス・配布形態の補足**
- chardet 7.7.0 は純 Python ホイールとコンパイル版ホイール(CPython 3.10〜3.15)の両方が PyPI にある。charset-normalizer 3.5.3 も純 Python ホイール(`py3-none-any`)と多数のプラットフォーム別ホイール。linux/macOS/Windows 向けの cp312 ホイールの有無は、ファイル表が途中で切れたため個別には確認していない(未確認)。

### 論点 3: Python の標準コーデック

| 項目 | 答え | 根拠 | 確度 |
|---|---|---|---|
| コーデック名と別名 | `cp932`(別名 `932`・`ms932`・`mskanji`・`ms-kanji`)、`shift_jis`(別名 `csshiftjis`・`shiftjis`・`sjis`・`s_jis`)、`euc_jp`(別名 `eucjp`・`ujis`・`u-jis`)、`euc_jis_2004`(`jisx0213`・`eucjis2004`)、`iso2022_jp`(`csiso2022jp`・`iso2022jp`・`iso-2022-jp`) | Python 3.12 `codecs` 「Standard Encodings」表。https://docs.python.org/3.12/library/codecs.html | 確認済み(公式) |
| WHATWG ラベルとの食い違い | WHATWG では `sjis`・`shift_jis`・`windows-31j`・`ms932`・`ms_kanji`・`x-sjis` が同一(Windows-31J 互換)。Python では `sjis`/`shift_jis`/`csshiftjis` → `shift_jis`、`ms932`/`ms_kanji`/`mskanji` → `cp932`、`windows_31j`・`x_sjis`・`x_euc_jp` は別名にない | CPython 3.12 `Lib/encodings/aliases.py`: `'sjis' : 'shift_jis',`、`'ms_kanji' : 'cp932',`。「`windows_31j`: not present」(取得した全文の照合による)。https://raw.githubusercontent.com/python/cpython/3.12/Lib/encodings/aliases.py | 確認済み(一次。ソース)。IANA でも `MS_Kanji` は Shift_JIS(MIBenum 17)の別名で、Windows-31J(MIBenum 2024)の別名は `csWindows31J` のみ(https://www.iana.org/assignments/character-sets/character-sets.xhtml)。「cp932」は IANA の別名にない |
| `shift_jis` の復号範囲 | 1 バイト目が 0x81〜0x9F・0xE0〜0xEA の 2 バイト文字だけを受け付ける。IBM 拡張(0xFA〜0xFC)・NEC 選定 IBM 拡張(0xED〜0xEE)・(JIS X 0208 の表にない)NEC 行 13 は復号エラーになる(解釈: 表の中身まではソースで確認していない。先頭バイトの条件は原文) | CPython `Modules/cjkcodecs/_codecs_jp.c` `DECODER(shift_jis)`: 「`else if ((c >= 0x81 && c <= 0x9f) \|\| (c >= 0xe0 && c <= 0xea))`」(要約経由。`else return 1;` でエラー) | 先頭バイトの条件は確認済み(一次)。「①(NEC 行 13)が復号できない」は二次資料(mojoauth)のみ。未確認扱い |
| 0x5C・0x7E | Python の `shift_jis` の復号は ASCII のまま(U+005C、U+007E)。符号化では U+00A5→0x5C、U+203E→0x7E を受け付ける(非 strict ビルド)。`cp932` は 0x00〜0x80 をそのまま通す | `DECODER(shift_jis)`: `#ifdef STRICT_BUILD JISX0201_R_DECODE … #else if (c < 0x80) OUTCHAR(c);`。`STRICT_BUILD` はファイル内で定義されない(ビルド設定で定義される場合のみ有効)。`ENCODER(shift_jis)`: 「`else if (c == 0x00a5) code = 0x5c; /* YEN SIGN */`」。`DECODER(cp932)`: 「`if (c <= 0x80) { OUTCHAR(c);`」。https://raw.githubusercontent.com/python/cpython/3.12/Modules/cjkcodecs/_codecs_jp.c | 確認済み(一次)。標準配布の Python が `STRICT_BUILD` なしでビルドされている前提(通常のビルド設定は未確認) |
| WHATWG との違い(0x5C・0x7E) | WHATWG の Shift_JIS も ASCII のまま。ISO-2022-JP の Roman 状態(ESC ( J)のときだけ U+00A5・U+203E | Encoding Standard 12.3.1 / 12.2.1(上述) | 確認済み(一次) |
| 波ダッシュ(0x8160) | `shift_jis` は U+301C(波ダッシュ)、`cp932` は U+FF5E(全角チルダ)。WHATWG の Shift_JIS(Windows-31J 互換)は U+FF5E。符号化側も、`shift_jis` は U+301C を、`cp932` は U+FF5E を受け付け、反対側は受け付けない | WHATWG: index-jis0208.txt の pointer 32(0x8160)= 0xFF5E(確認済み)。Wikipedia(Code page 932): 「mapped to U+FF5E rather than U+301C」(記事)。Python 側の U+301C は、検索結果のサマリと Qiita(Ruby の記事: 「Wave Dash は Shift_JIS には変換できるが CP932 には変換できない。」)のみで、CPython の対応表の原文は開いていない | WHATWG・CP932 側は確認済み。**Python `shift_jis` が U+301C は二次資料のみ(未確認)** |
| CP932 の未割り当て・私用領域 | `cp932` は 0xA0 → U+F8F0、0xFD〜0xFF → U+F8F1〜U+F8F3、半角カナ 0xA1〜0xDF → U+FF61〜(= 0xFEC0+c)に復号する。WHATWG の Shift_JIS は 0xA0・0xFD〜0xFF をエラーにする | `DECODER(cp932)`: 「`if (c == 0xa0) OUTCHAR(0xf8f0); /* half-width katakana */`」「`OUTCHAR(0xf8f1 - 0xfd + c);`」(Windows compatibility のコメントあり)。WHATWG 12.3.1(0xA0・0xFD〜0xFF の分岐がない = エラー) | 確認済み(一次。照合は解釈) |
| EUDC(ユーザー定義文字) | WHATWG は pointer 8836〜10715 を U+E000 起点の私用領域に復号する(「interoperable legacy from Windows known as EUDC」)。Python の `cp932` の私用領域(U+E000〜)の範囲は CPython ソースの表を開いていない | Encoding Standard 12.3.1(要約) | WHATWG 側は確認済み。Python 側は未確認(既存の Indexer 実装は私用領域を「読めない」扱いにしている。`decoding.py`) |
| `euc_jp` | 0x8E(JIS X 0201 半角カナ)と 0x8F(JIS X 0212、3 バイト)を復号する。JIS X 0208 の表のみ(NEC・IBM 拡張の有無は表を開いていない) | `DECODER(euc_jp)`: 「`if (c == 0x8e) … if (c2 >= 0xa1 && c2 <= 0xdf) OUTCHAR(0xfec0 + c2);`」「`else if (c == 0x8f) … TRYMAP_DEC(jisx0212, …)`」。非 strict では 0xA1C0 → U+FF3C(`#ifndef STRICT_BUILD` の分岐。要約) | 確認済み(一次。要約経由)。「CP932 拡張の文字を含む EUC-JP(eucJP-ms 系)が `euc_jp` で復号できるか」は未確認 |
| `euc_jis_2004` | JIS X 0213:2004 を含む別のコーデック。`euc_jp` とは別。Python に WHATWG の「EUC-JP」に完全に一致するコーデックはない(解釈) | codecs 表。`_codecs_jp.c` に `euc_jp` / `euc_jis_2004` / `shift_jis_2004` を別個に宣言(`CODEC_STATELESS`) | 確認済み(一次)+ 解釈 |
| `iso2022_jp` 系 | `iso2022_jp`: JIS X 0208・JIS X 0201 Roman(+ 1978 の `JISX0208_O`)。`iso2022_jp_1`: + JIS X 0212。`iso2022_jp_ext`: + JIS X 0201 **Katakana(ESC ( I)**。半角カナを許すのは `iso2022_jp_ext` のみ | `_codecs_iso2022.c`: 「iso2022_jp: `REGISTRY_JISX0208, REGISTRY_JISX0201_R, REGISTRY_JISX0208_O`」「iso2022_jp_ext: `… REGISTRY_JISX0201_K …`」。WHATWG の ISO-2022-JP は Katakana 状態(ESC ( I)を持つ。つまり WHATWG のほうが半角カナを復号できる範囲が広い(解釈) | 確認済み(一次。要約経由) |
| ISO-2022-JP は 7 ビット | 全バイトが 0x7F 以下(ESC シーケンスで切り替え)。行末までに ASCII か JIS X 0201 Roman に戻る。本文は ASCII で終わる | RFC 1468: 「already in 7-bit form」、「the text must end in ASCII」(要約)。https://www.rfc-editor.org/rfc/rfc1468.txt | 確認済み(一次) |
| `errors` モード | `strict`(既定。UnicodeDecodeError)、`ignore`、`replace`(復号では U+FFFD)、`backslashreplace`(復号では `\xhh`)、`surrogateescape`(復号で U+DC80〜U+DCFF。符号化で元のバイトに戻る)。`xmlcharrefreplace`・`namereplace` は符号化のみ | Python 3.12 `codecs` 「Error Handlers」表。https://docs.python.org/3.12/library/codecs.html | 確認済み(公式) |
| `utf-8-sig` | 復号時、先頭の UTF-8 の BOM があれば読み飛ばし、なくても読める | 同 codecs: 「On decoding, an optional UTF-8 encoded BOM at the start of the data will be skipped.」 | 確認済み(公式) |
| `utf_16`(BOM の扱い) | BOM(LE/BE)で方向を決める。BOM がない場合は、先頭の 2 バイト以上を消費した時点で `UnicodeError("UTF-16 stream does not start with BOM")`(インクリメンタル/ストリーム版)。一括復号の関数は C 実装(`utf_16_decode`)で、BOM なしの場合の挙動はソースの要約からは断定できなかった(ネイティブ順になる可能性がある) | CPython `Lib/encodings/utf_16.py`: 「`(output, consumed, byteorder) = codecs.utf_16_ex_decode(input, errors, 0, final)`」「`raise UnicodeError("UTF-16 stream does not start with BOM")`」。「0 はネイティブ順」は原文で確認できていない | インクリメンタルの挙動は確認済み(一次)。一括復号で BOM なしの場合は未確認 |
| UTF-16 BOM つきを `cp932` に通すと | BOM のバイトが私用領域などの文字に化け、BOM 以降は NUL 混じりの文字化けになる | 既存 Indexer 実装のコメント(`decoding.py`)。Python の挙動そのものは実行していない | 既存コメントの記述のみ(未確認) |
| インクリメンタルデコーダ | 多バイト文字の途中で分割された入力は `final=False` のとき保持され、`final=True` で未完のバイトがあればエラー処理に入る | codecs 「IncrementalDecoder」: 「If `final` is true the decoder must decode the input completely and must flush all buffers.」 | 確認済み(公式) |

**Python 3.12 で WHATWG に近づける際の差(解釈)**: `windows-31j` は WHATWG のラベルだが Python に別名がないため、ラベル→コーデック名の自前の表が要る。`shift_jis` ラベルを Python の `shift_jis` にそのまま渡すと、WHATWG とは別のコーデック(IBM 拡張・NEC 行 13 が復号できない、波ダッシュの対応先が異なる)になる。Python 標準に WHATWG の `iso-2022-jp`(半角カナあり)・`euc-jp`(JIS X 0212 + 拡張)と完全に同じ動作のコーデックはない。`webencodings`・`w3lib.encoding.resolve_encoding`(「maps an alias to its Encoding Standard codec name」)のような変換層は存在する(w3lib は確認済み。`webencodings` は今回調べていない)。

### 論点 4: 変換方式の比較の技術論点(一般的な知見と、リポジトリで確認できる前提)

設計判断は出さない。以下は、比較の材料である。

**4-0. 現行の前提(リポジトリの読み取りで確認済み。Web ではない)**
- `content_hash` は「送る原本のバイト列全体の SHA-256」(`connector-interface-v0.3.md` 5.4)。Indexer は再計算も照合もしない。Connector が変換して送る場合、「原本」は変換後のバイト列になる(定義上、変換前のバイト列とはハッシュが別の値になる)。
- Indexer は `decode_text()` で、UTF-16/32 の BOM → `utf-8-sig`(厳密)→ `cp932`(厳密。私用領域を含むものは不可)の順に試し、`mime_type` の `charset` は使わない(`_base_mime_type` でパラメータを捨てる)。HTML は、復号した `str` を `BeautifulSoup(html, "lxml")` に渡す(`extraction/html.py`)。
- 「限界」として、`decoding.py` のコメント自身が、EUC-JP のバイト列が CP932 として復号できて文字化けのまま索引化されうること、半角カナへの誤判定を挙げている。

**4-1. 論点と根拠**

| # | 論点 | 内容 | 根拠 | 確度 |
|---|---|---|---|---|
| a | 原本の保持と変換後の本文 | 変換する側は、(i) 変換前のバイト列を `content_hash`・`size` の対象にするか、(ii) 変換後のバイト列を対象にするかで、再取得時の「変更なし」判定とサイズ上限の意味が変わる。変換規則・判定器・ライブラリのバージョンが変わると、同じ原本でも変換後のバイト列が変わりうる(解釈。判定の揺れは論点 2 の自己申告の精度差から) | `connector-interface-v0.3.md` 5.4(リポジトリ)。解釈は調査者 | 確認済み(リポジトリ)+ 解釈 |
| b | 可逆性・変換できない文字 | 正しい復号器で Unicode に変換する限り、CP932 → UTF-8 は文字単位で情報を落とさない(復号できるバイト列について)。落ちるのは、(1) 復号エラー時に `replace` を使った U+FFFD、(2) `ignore` による欠落、(3) 私用領域(EUDC)の文字(Unicode 上の意味がない)、(4) `surrogateescape` の U+DC80〜U+DCFF(UTF-8 に符号化できない孤立サロゲートになるため、そのまま UTF-8 化できない)。逆方向(UTF-8 → 元の文字コードに戻す)は、波ダッシュ・全角チルダ等の対応が符号化先のコーデックで異なる | Python `codecs` の Error Handlers 表(確認済み)。波ダッシュ・EUDC: 論点 3。「孤立サロゲートの処理」は共通処理側に既にある(`connector-interface-v0.3.md` の用語表の「共通処理」の記述) | 確認済み(公式・規格)+ 解釈(「情報を落とさない」の範囲) |
| c | 誤った復号器の選択は不可逆に近い | 誤ったコーデックで復号して UTF-8 にすると、元のバイト列が失われる(復号が成功した場合でも)。Indexer 側で復号する方式では、原本のバイト列が残るため、後から別の判定でやり直せる(解釈。再取得せずに再処理できるかは Indexer の設計次第) | 一般論。Wikipedia「Mojibake」(記事): 「a web browser may not be able to distinguish between a page coded in EUC-JP and another in Shift-JIS」(要約)。https://en.wikipedia.org/wiki/Mojibake | 解釈(記事 1 件)。一次の裏付けなし |
| d | 二重デコード・宣言の食い違い | HTML の本文中の `<meta charset="Shift_JIS">` は変換後も残る。変換後のバイト列(UTF-8)を、meta を信じる HTML パーサにバイトのまま渡すと、再び誤った復号をする。`str` で渡すと、lxml は meta に文字コードの宣言がある `str` をエラーにすることがある。lxml 公式は「You should generally avoid converting XML/HTML data to unicode before passing it into the parsers.」と述べる。Indexer は復号した `str` を `BeautifulSoup(html, "lxml")` に渡す(4-0)。この組み合わせで meta に文字コードを書いた HTML がどう振る舞うかは、**実行して確認していない** | lxml 公式 https://lxml.de/parsing.html 「Python unicode strings」: 「Unicode strings with encoding declaration are not supported.」(XML 宣言の例)、HTML では 「specifies a charset in a meta tag of the header」で同様(要約)。BeautifulSoup 公式 https://beautiful-soup-4.readthedocs.io/en/latest/#encodings : 「the <meta> tag has been rewritten to reflect the fact that the document is now in UTF-8」(出力時)。Indexer の実装: `html.py` | lxml の記述は確認済み(公式。要約経由)。現行 Indexer での実際の挙動は**未確認**(R6 の検証候補) |
| e | ISO-2022-JP は ASCII として「正しく」復号できてしまう | ISO-2022-JP は 7 ビットで、全バイトが ASCII の範囲。現行の Indexer の `decode_text()` は、`utf-8-sig` の厳密復号が成功した時点で採用するため、ISO-2022-JP のページは ESC シーケンス(`$B…`)が残った文字化けのまま索引化される(解釈。RFC 1468 の性質と `decoding.py` の順序からの推論。実行は未確認)。判定側でも、ESC(0x1B)を含む 7 ビット文字列を ISO-2022 として先に調べる必要がある | RFC 1468(「already in 7-bit form」)、`decoding.py`(リポジトリ) | 7 ビット性は確認済み(一次)。Indexer の結果は解釈(未実行) |
| f | 判定の置き場所と情報の有無 | HTTP の `Content-Type`・HTTP ヘッダ・URL(TLD、パス)・同じサイトの他のページの傾向は、取得側(Connector)にしか残らない。Indexer は `mime_type`(+ `raw_content`)しか受け取らず、charset は捨てている(4-0)。逆に、変換を Connector に置くと、他の種類のソース(FS など)の文字コードの判定は Indexer のまま残る。判定結果をどちらかに寄せるか、結果(判定した文字コード名)を別フィールドで渡すかは、設計の選択肢(判断はしない) | w3lib の `html_to_unicode` は、BOM・HTTP ヘッダ・本文の宣言・TLD を入力に使う(論点 1)。Mozilla は TLD を判定の手がかりに使う(https://hsivonen.fi/chardetng/。「The .jp TLD uses a separate Japanese-specific detector, shift_or_euc」を要約)。Indexer の現状: リポジトリ | 確認済み(w3lib・chardetng の記述)+ 解釈 |
| g | 規格の立場 | 新しい形式・プロトコルは UTF-8 を排他的に使う(WHATWG)。HTML の既存ページは、ラベル・BOM・prescan で決め、自動判定は推奨されない(ネットワーク資源)。「変換して UTF-8 で渡す」「Indexer が複数を扱う」のどちらの方式でも、「何を根拠に決めたか」(ラベルか判定か)を記録できるかが、後で誤判定を調べるときの材料になる(解釈) | Encoding Standard 4.2、HTML 13.2.3.2(論点 1) | 確認済み(一次)+ 解釈 |
| h | 判定のコストと入力の範囲 | 判定は全文ではなく先頭の一部で足りる場合が多い(charset-normalizer は既定で 5 ブロック × 512 バイト、500 KB 超は先頭 500 KB を主に検査。chardet は `max_bytes`)。取得を直列にして数千ページ規模なら、速度は主要なボトルネックにならない可能性が高い(chardet の自己申告: 1 ファイルあたり平均 0.24〜0.36 ms 程度。調査者の解釈で、実測はしていない) | charset-normalizer API ドキュメント、`api.py`、chardet performance(論点 2) | 数値は自己申告。解釈 |

**4-2. 比較表(事実・条件のみ。推奨は出さない)**

| 観点 | Connector が UTF-8 に変換して送る | Indexer が多様な文字コードを扱う |
|---|---|---|
| 原本のバイト列と `content_hash` | 送る原本 = 変換後のバイト列(解釈。(i) 変換前を別の手段で保持する選択肢もあるが、現行の interface では `raw_content` と `content_hash` が対になる) | 原本のバイト列をそのまま送り、`content_hash` と一致する |
| 判定に使える情報 | HTTP ヘッダ・URL・BOM・meta を Connector が持つ | Indexer は `mime_type` のみ(現状 charset は捨てている)。別フィールドの追加は契約の変更になる |
| 他のソース(FS)への効果 | なし(Web 限定) | FS にも効く(I-44 は FS にも当てはまる既存制約) |
| 誤判定の取り返し | 変換後に元のバイト列が残らない場合、Connector の判定を直して再取得が要る | 原本が残るため、判定の変更後に Indexer 側の再処理で足りる可能性(解釈。再処理の経路は未確認) |
| 変更する文書・コード | Connector 設計、Web Connector 実装 | Indexer 設計・`decoding.py`、interface(charset の受け渡しを追加する場合) |
| ライブラリの置き場所 | Crawler(`apps/crawler`)の依存に判定ライブラリが入る | Indexer(`apps/indexer`)の依存に判定ライブラリが入る |

## 補足

- Indexer 現行の `decoding.py` は「自動判定ライブラリは使わず、厳密なデコードを UTF-8 → CP932 の順に試す」設計で、既知の限界(EUC-JP の誤読、半角カナ)をコメントしている。論点 2〜3 の知見(EUC-JP と Shift_JIS は構造が近い、半角カナが誤判定の典型、ISO-2022-JP は 7 ビット)は、このコメントの限界と整合する。
- XML(`text/xml`、XHTML、サイトマップ XML)の文字コードは XML 仕様の規則(BOM・XML 宣言・既定 UTF-8)による。今回は HTML のみ調べた(未調査)。サイトマップ(R2)・`robots.txt`(RFC 9309 は UTF-8 を要求)は R2 の担当。
- `Content-Type` の charset パラメータの構文(引用符・大文字小文字・不正値)の解析方法は、Python 3.12 標準(`email.message`)・httpx(`Response.charset_encoding` など)の挙動を調べていない。R1(HTTP クライアント)との境界。
- 0003 の R6(技術検証)で、日本語のサンプル(UTF-8、Shift_JIS、CP932、EUC-JP、ISO-2022-JP、meta のみ指定、charset の誤指定)に対する判定器の実測と、Indexer の `BeautifulSoup(str, "lxml")` が meta の宣言つきの `str` でどう振る舞うかの確認が、この調査で埋まらなかった点にあたる。

## 出典

| 情報 | URL | 公開/更新日 | 種別 | 状態 |
|---|---|---|---|---|
| HTML Standard 13.2.3.2(エンコーディング判定・prescan・meta・XML 宣言)、13.2.3.4 | https://html.spec.whatwg.org/multipage/parsing.html#determining-the-character-encoding | Living Standard(2026-12-17 取得) | 公式 | 開いて確認(要約経由。prescan 以降の原文の細部、`get an XML encoding` 本体は未確認) |
| HTML Standard 2.5.3 meta からの文字コード抽出 | https://html.spec.whatwg.org/multipage/urls-and-fetching.html#extracting-character-encodings-from-meta-elements | 同上 | 公式 | 開いて確認 |
| HTML Standard 4.2.5.4(1024 バイト・作者要件) | https://html.spec.whatwg.org/multipage/semantics.html#charset | 同上 | 公式 | 開いて確認 |
| Encoding Standard(ラベル・BOM・各デコーダ) | https://encoding.spec.whatwg.org/ | Living Standard(2026-12-17 取得) | 公式 | 開いて確認(前半・後半とも要約経由。末尾の約 57,000 文字は未取得) |
| WHATWG index-jis0208 | https://encoding.spec.whatwg.org/index-jis0208.txt | Date: 2024-09-18 | 公式 | 開いて確認(pointer 28〜35 のみ) |
| Python 3.12 codecs | https://docs.python.org/3.12/library/codecs.html | 3.12 | 公式 | 開いて確認 |
| CPython `_codecs_jp.c`(3.12 ブランチ) | https://raw.githubusercontent.com/python/cpython/3.12/Modules/cjkcodecs/_codecs_jp.c | 取得日 2026-12-17 | 公式(ソース) | 開いて確認(抜粋は要約経由。変換表 `mappings_jp.h` は未取得) |
| CPython `_codecs_iso2022.c` | https://raw.githubusercontent.com/python/cpython/3.12/Modules/cjkcodecs/_codecs_iso2022.c | 同上 | 公式(ソース) | 開いて確認 |
| CPython `aliases.py` | https://raw.githubusercontent.com/python/cpython/3.12/Lib/encodings/aliases.py | 同上 | 公式(ソース) | 開いて確認 |
| CPython `utf_16.py` | https://raw.githubusercontent.com/python/cpython/3.12/Lib/encodings/utf_16.py | 同上 | 公式(ソース) | 開いて確認 |
| IANA Character Sets | https://www.iana.org/assignments/character-sets/character-sets.xhtml | 取得日 2026-12-17 | 公式 | 開いて確認(要約経由) |
| RFC 7231 Appendix B | https://www.rfc-editor.org/rfc/rfc7231.txt | 2014 | 公式 | 開いて確認 |
| RFC 6657 | https://www.rfc-editor.org/rfc/rfc6657.txt | 2012 | 公式 | 開いて確認 |
| RFC 1468(ISO-2022-JP) | https://www.rfc-editor.org/rfc/rfc1468.txt | 1993 | 公式 | 開いて確認 |
| RFC 9110 8.3.2 | https://www.rfc-editor.org/rfc/rfc9110.html#name-charset | 2022 | 公式 | 取得したが該当節が範囲外で未確認 |
| charset-normalizer PyPI | https://pypi.org/project/charset-normalizer/ 、https://pypi.org/pypi/charset-normalizer/json | 3.5.3、2026-11-23 | 公式 | 開いて確認 |
| charset-normalizer README・API・CHANGELOG・ソース | https://raw.githubusercontent.com/jawah/charset_normalizer/master/README.md 、…/CHANGELOG.md 、…/src/charset_normalizer/api.py 、…/utils.py 、https://charset-normalizer.readthedocs.io/en/latest/api.html | master(2026-12-17 取得) | 公式 | 開いて確認(ソースは要約経由) |
| chardet PyPI・ドキュメント・変更履歴・performance | https://pypi.org/project/chardet/ 、https://chardet.readthedocs.io/en/latest/ 、…/changelog.html 、…/performance.html | 7.7.0、2026-10-18 | 公式 | 開いて確認 |
| faust-cchardet PyPI・README | https://pypi.org/project/faust-cchardet/ 、https://github.com/faust-streaming/cChardet | 3.2.0、2026-08-10 | 公式 | 開いて確認 |
| cchardet PyPI・README | https://pypi.org/project/cchardet/ 、https://github.com/PyYoshi/cChardet | 2.5.0、2026-12-15 | 公式 | 開いて確認(最終コミット日は未確認) |
| charset-normalizer Issue 一覧(検索) | https://github.com/jawah/charset_normalizer/issues?q=is%3Aissue+%28shift_jis+OR+cp932+OR+euc_jp+OR+japanese%29 | 取得日 2026-12-17 | 一次 | 一覧のみ(Issue 本文は未確認) |
| chardet Issue 一覧(検索) | https://github.com/chardet/chardet/issues?q=is%3Aissue+%28shift_jis+OR+cp932+OR+euc-jp+OR+japanese%29 | 同上 | 一次 | 一覧のみ(Issue 本文は未確認) |
| chardetng(Mozilla)の設計記事 | https://hsivonen.fi/chardetng/ | 取得日 2026-12-17(公開日は未確認) | 一次(当事者の記録) | 開いて確認(要約経由) |
| chardet 7.0 の再実装・再ライセンス | https://simonwillison.net/2026/mar/5/chardet | 2026-03-05(更新 03-06、03-27) | 記事 | 開いて確認 |
| w3lib.encoding | https://w3lib.readthedocs.io/en/latest/w3lib.html#module-w3lib.encoding | 取得日 2026-12-17 | 公式 | 開いて確認(要約経由) |
| lxml の Unicode 文字列の扱い | https://lxml.de/parsing.html | 取得日 2026-12-17 | 公式 | 開いて確認(要約経由) |
| BeautifulSoup の Encodings | https://beautiful-soup-4.readthedocs.io/en/latest/#encodings | 取得日 2026-12-17 | 公式 | 開いて確認(検出の順序の記述は取得範囲になく未確認) |
| Code page 932(Wikipedia) | https://en.wikipedia.org/wiki/Code_page_932_(Microsoft_Windows) | 取得日 2026-12-17 | 記事 | 開いて確認 |
| 波ダッシュ・全角チルダ(Qiita。Ruby の記事) | https://qiita.com/QUANON/items/fdc97e2925f3855a9eb5 | 公開日未確認 | 記事 | 開いて確認 |
| Mojibake(Wikipedia) | https://en.wikipedia.org/wiki/Mojibake | 取得日 2026-12-17 | 記事 | 開いて確認(要約経由) |
| Python の shift_jis と cp932 の違い(mojoauth の解説群) | https://mojoauth.com/dev-guides/shift-jis-vs-shiftjis-2004 | 公開日未確認 | まとめ | 検索結果のスニペットのみ(未確認。結論の根拠にしていない) |
| Mozilla Bugzilla 1706862(半角カナの誤判定) | https://bugzilla.mozilla.org/show_bug.cgi?id=1706862 | 公開日未確認 | 一次 | 検索結果のスニペットのみ(未確認) |
| chardet の再ライセンスの報道 | https://lwn.net/Articles/1061534/ 、https://www.theregister.com/2026/03/06/ai_kills_software_licensing/ | 2026-03 | 記事 | 検索結果のスニペットのみ(未確認) |
| 内部: Indexer の復号 | `apps/indexer/src/loreley_indexer/documents/extraction/decoding.py`、`extractor.py`、`html.py` | リポジトリ(取得日 2026-12-17) | 一次(リポジトリ) | 開いて確認 |
| 内部: Crawler の依存 | `apps/crawler/pyproject.toml` | 同上 | 一次(リポジトリ) | 開いて確認 |
| 内部: Web 概要 | `docs/v0.x/system-design/crawler/connector/connector-web-v0.3.md`(CW-U-12、I-44)、`connector-interface-v0.3.md`(5.4) | 同上 | 一次(リポジトリ) | Grep で該当行を確認 |

## 見つからなかったもの・取れなかったもの

- **日本語(UTF-8・Shift_JIS・CP932・EUC-JP・ISO-2022-JP)に絞った、判定ライブラリの第三者による精度比較**: 探した切り口は「chardet vs charset-normalizer vs cchardet benchmark Japanese」、各ライブラリの Issue 一覧、chardet・charset-normalizer の公式ベンチマーク。見つかったのは自己申告のみで、日本語の内訳はない。
- **HTML(ASCII のタグが大半)・短い文書での誤判定の傾向を定量化した資料**: 探した範囲では無かった。charset-normalizer の README が「very tiny content」で判定しないよう勧めるのが唯一の公式記述。
- **Python `shift_jis` の波ダッシュ(U+301C)・CP932 の私用領域の範囲の原文**: CPython の変換表(`mappings_jp.h`)が大きく取得できなかった。二次資料のみ。
- **Indexer の `BeautifulSoup(str, "lxml")` が、meta の文字コード宣言つきの HTML の `str` をどう扱うか**: 実行環境がなく未確認。
- **HTML の `get an XML encoding` の本体手順、prescan の細部(コメント・属性の走査規則)**: WebFetch の要約で取得できず。
- **RFC 9110 8.3.2(charset)**: 取得範囲外。RFC 7231・6657 で代用した。
- **LWN の記事(購読者リンクの可能性)**: 取得していない。
- **探していない切り口**: `webencodings` パッケージ、httpx・requests の `response.encoding`/`apparent_encoding`、Python 標準の `email.message` による `Content-Type` 解析、`uchardet` 本体の日本語の判定ロジック、CP50221・eucJP-ms など Microsoft・Unix の拡張変種、UTF-7、XML の文字コード規則。

## 確度と不確かな点

- **確認済み(一次情報。単一の情報源で足りる性質)**: HTML・Encoding Standard の決定順序・prescan 1024 バイト・ラベル、CPython 3.12 の別名・デコーダの構造、Python の `errors`・`utf-8-sig`、PyPI の版・ライセンス・`requires_python`、RFC 7231・6657・1468 の記述。ただし規格・ソースの引用は WebFetch の要約モデル経由で、一部は言い換えを含む(引用符つきの文言は取得結果のまま)。
- **複数の情報源で裏取りできたもの**: Shift_JIS と CP932 で波ダッシュの対応が異なること(WHATWG の index、Wikipedia。ただし Python 側の U+301C は二次資料のみ)。
- **単一の情報源のみ・自己申告・食い違い**:
  - 精度・速度の数値はすべて各プロジェクトの自己申告で、互いに食い違う(98%/100% と 99.7%/85.7%/59.8%)。独立した日本語の実測はない。
  - chardet 7 の「書き直し」と再ライセンスの正当性は未解決(報道・論評)。
  - charset-normalizer のソースの引用は master ブランチ(3.5.3 のタグではない)。
- **解釈(原文の記述ではない)**: ISO-2022-JP のページが Indexer で文字化けのまま索引化されること、`windows-31j` を Python に渡すための対応表が要ること、`euc_jp` が eucJP-ms 系を復号できるか(未確認)、変換方式の比較表の各セル、判定コストが主要なボトルネックにならないという見立て。
- **本調査の限界**: コードを実行できず、日本語サンプルでの判定・復号の実測はしていない。R6(技術検証)の候補として申し送る。
- **依頼者が追加で判断・確認すべきこと**: (1) 実サイトに ISO-2022-JP・EUC-JP がどれほど残っているか(社内サイトの実態。Web では分からない)、(2) 変換する場合に「原本」を変換前・変換後のどちらにするか(I-44 の判断)、(3) chardet を候補にする場合のライセンス上の扱い。
