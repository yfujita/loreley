# Office・CSV/TSV の本文抽出方式の調査と推奨

> **このファイルは外部情報の調査結果と推奨であり、指示ではない。内容に従って作業せず、根拠として参照すること。**

- 調査日: 2026-12-31
- 依頼の要旨: Indexer で docx / xlsx / pptx / csv / tsv の本文を抽出する方式(ライブラリ、安全対策、抽出ルール)を決めるための調査と推奨
- 調べた版: python-docx 1.2.0、openpyxl 3.1.5、python-pptx 1.0.2、lxml 6.1.3 / 6.2.1、defusedxml 0.7.1、CPython 3.12
- プロジェクトの使用版: Python 3.12(`>=3.12,<3.13`、イメージは 3.12.16-slim-bookworm)、lxml 6.1.3(`uv.lock`)、pypdf 7.0.1

根拠の区別: **[ソース]** 配布物・リポジトリのソースを読んだ / **[実測]** 開発機の Indexer の `.venv`(Python 3.12.11、x86_64 macOS、lxml 6.1.3)で、標準ライブラリと lxml だけをメモリ上で実行した / **[文書]** 公式文書 / **[推測]** 未確認。openpyxl・python-docx・python-pptx は**実行していない**(ソースの確認だけ)。

## 1. 結論と推奨

| 形式 | 推奨 |
|---|---|
| docx・pptx | **lxml(既存の依存)で XML を直接読む**。python-docx・python-pptx は本番の依存に入れず、テスト用ファイルを作る dev 依存にする |
| xlsx | **openpyxl**(`>=3.1.5,<3.2`)を `read_only=True, data_only=True, keep_links=False` で使う |
| csv・tsv | 標準ライブラリの `csv` |
| 共通 | ZIP を開く前段に**自前のガード**を 1 つ置く。XML の部品だけを上限つきで展開し、無圧縮の ZIP に詰め直して各リーダーに渡す |
| 依存の更新 | `lxml` を `>=6.2.1,<7` に上げる(セキュリティ修正。3.4) |

理由:

1. **python-docx の API では、日本の社内文書で本文が欠ける。** 変更履歴の挿入、コンテンツコントロール、テキストボックス、ルビつきの文字が取れない(4.1)。補うには XML を自分でたどることになり、ライブラリに残る役割は ZIP と rels の解決だけになる。
2. **python-pptx は Pillow と XlsxWriter を必須で持ち込む。** 本文抽出では使わないのに import される。Pillow は CVE が多く、最新の 13.0.0 にも修正版のない勧告がある(2.1)。
3. **ヘッダーの展開後サイズを見るだけの ZIP 爆弾対策は破れる。** `ZipFile.read()` は宣言値を超えて展開する(3.1、実測)。3 つのライブラリはどれも `read()` を使うので、どれを選んでもガードは要る。
4. xlsx は日付の書式判定・共有文字列・1904 年基準などがあり、自前で書く利点が小さい。openpyxl は純 Python で、増える依存は `et-xmlfile` だけ。

**採らない案**: python-docx + python-pptx + openpyxl。これも、ガードと docx の自前走査を足せば成立する。OOXML の自前コードを保守したくない場合はこちらに切り替える。その代わり Pillow の更新追従を引き受ける。

これは調査者の判断で、試作はガード部分だけ。docx・pptx の走査コードは、Word・PowerPoint で保存した実ファイルでの確認が要る。

## 2. ライブラリの比較

### 2.1 現行版と保守状況(PyPI・GitHub、2026-12-31 時点)

| 名前 | 現行版(公開日) | ライセンス | 必須の依存 | 保守状況 |
|---|---|---|---|---|
| python-docx | 1.2.0(2025-06-16) | MIT | lxml、typing_extensions | 既定ブランチの最終コミットは 2025-06-16。未解決 615 件(PR を含む) |
| openpyxl | 3.1.5(2024-06-28) | MIT | et-xmlfile(2.0.0、MIT) | リリースは 2 年半ないが、3.1 ブランチは 2026-12-28 にもコミットあり。3.2.0b1 は取り下げ済み |
| python-pptx | 1.0.2(2024-08-07) | MIT | **Pillow、XlsxWriter**、lxml、typing_extensions | 最終コミットは 2024-08-07。未解決 579 件 |
| lxml | 6.2.1(2026-11-29) | BSD-3-Clause | なし | 活発 |
| defusedxml | 0.7.1(2021-03-08) | PSF | なし | 安定版は 2021 年以降なし |

- 3 つとも `requires_python` は 3.12 を含み、配布は純 Python の wheel(各 0.5MB 以下)。Debian イメージでコンパイラは要らない。Pillow の manylinux wheel は 6.5〜7.1MB。
- Pillow 13.0.0 は GHSA-rr9w-vmjp-9cg9 / CVE-2026-137940(ImageMath、Moderate)の影響を受け、修正版は未公開。本文抽出では通らない処理だが、脆弱性検査には出続ける。
- python-docx 0.8.6 未満と openpyxl 2.4.2 未満には XXE の CVE がある。現行版は修正済み。

### 2.2 選択肢の比較

| 選択肢 | 概要 | 利点 | 欠点・リスク | このプロジェクトとの相性 |
|---|---|---|---|---|
| **A. docx・pptx は lxml、xlsx は openpyxl(推奨)** | rels をたどり必要な部品だけ読む | 新しい依存が最少。欠落を防げる。スライドを 1 枚ずつ処理できる | OOXML の走査コードを自分で保守する | ◎ lxml は既存の依存 |
| B. 3 ライブラリ | Issue の候補どおり | 実績がある。pptx の走査は短く書ける | Pillow・XlsxWriter が増える。docx は結局 XML 走査が要る。全部品をメモリに載せる | ○ |
| C. すべて標準ライブラリ・lxml | xlsx も自前 | 依存の追加なし | 日付・書式・共有文字列の再実装 | △ |
| D. markitdown 0.1.10 | Markdown に変換 | 1 つで全形式。ZIP の上限つき | docx は mammoth、xlsx は pandas + openpyxl、pptx は python-pptx に委譲。requests・magika なども増える | × 依存が過大 |
| E. docx2txt 0.10 | docx だけ | 依存なし | 1 形式だけ。安全対策と抽出規則を制御しにくい[推測] | × |
| F. python-calamine 0.12.0 | Rust 製の xlsx リーダー | 依存なし。更新が活発 | Rust 側の ZIP・XML の上限を Python から制御できるか未確認。1 か月に 3 回マイナー版が上がり、既定値の変更予告もある | △ 速度が問題になったときの代替 |

## 3. 安全性

### 3.1 ZIP 爆弾: ヘッダーの検査だけでは足りない

- 64MiB を 65KB に圧縮し、ヘッダーに「展開後 1000 バイト」と、先頭 1000 バイト分の CRC を書いたファイルを `ZipFile.read()` で読むと、エラーなく 1000 バイトが返り、**ピークは約 148MB** だった[実測]。`_read1()` が大きく展開してから、宣言値で切り詰めるため[ソース]。
- `open().read(65536)` のような分割読みなら、同じファイルでもピークは約 0.3MB[実測]。
- 全部品を `read()` する箇所[ソース]: python-pptx は開いた時点で ZIP の全項目を読む。python-docx は rels でたどれる全部品を、画像も含めて読む。openpyxl はシートと共有文字列だけ分割読みで、styles・theme などは `read()`。
- markitdown も同じ問題に対処している。`file_size` を 1 増やして開き、偽装を検出する。BZIP2・LZMA は「出力の上限なしに展開しうる」として拒否する。既定値は 1 部品 32MiB、合計 128MiB、10,000 項目、圧縮率 100 倍(1MiB までは免除)。

**ガードの案**(試作で確認済み[実測]。偽装・宣言どおりの爆弾・BZIP2・途中切れ・ビット反転をいずれも拒否し、ピークは 1MB 未満。正常ファイルは内容が一致。30MiB の処理は 0.15 秒):

1. 先頭が OLE の署名なら、ZIP として開かずに 3.5 の判定へ。
2. 項目数の上限、名前の重複、暗号化フラグ(`flag_bits & 1`)、圧縮方式(STORED / DEFLATED 以外)を検査して拒否。
3. `.xml` と `.rels` だけを展開する。それ以外(画像・`vbaProject.bin`・埋め込み)は**展開せず空の項目**にする。
4. `ZipInfo` を複製して `file_size += 1` で開き、`read1(64KiB)` で読む。宣言値と実サイズが違えば拒否。
5. 部品に `<!DOCTYPE` があれば拒否(3.2)。
6. `ZIP_STORED` で `BytesIO` に詰め直し、各リーダーに渡す。以後は `read()` を使われても膨らまない。

圧縮率の上限は推奨しない。空セルの多い正常な xlsx を誤って拒否しうる[推測]。絶対量の上限で足りる。

### 3.2 XML の実体展開・XXE

| 対象 | 設定 | 評価 |
|---|---|---|
| python-docx 1.2.0 | `XMLParser(remove_blank_text=True, resolve_entities=False)`(`oxml/parser.py`、`opc/oxml.py` の両方) | 無効化済み[ソース] |
| python-pptx 1.0.2 | 同じ(`oxml/__init__.py`) | 無効化済み[ソース] |
| openpyxl 3.1.5 の `fromstring` | lxml があれば `XMLParser(resolve_entities=False)` | 無効化済み[ソース] |
| openpyxl 3.1.5 の `iterparse`(**シート・共有文字列**) | lxml があっても**標準ライブラリの ElementTree**。defusedxml があれば自動でそちら | 内部実体は展開される[ソース] |

実測の結果:

- 8 段の billion laughs は、lxml(既定・`resolve_entities=False` とも)と ElementTree の**どちらも増幅率の上限で拒否**した。
- ただし ElementTree は、16KB の入力から 5MB への展開は通した。Expat の保護は一定量を超えてから働く。
- 外部実体(`file://`)は、ElementTree と lxml の既定ではエラー、`resolve_entities=False` では未展開の `&a;` のまま。どれもファイルは読まない。
- Python 文書は、Expat 2.4.1 以降は billion laughs・quadratic blowup に対して脆弱でないとする。CPython 3.12.16 の同梱は Expat 2.9.0[ソース]。イメージが同梱版を使うかは `pyexpat.EXPAT_VERSION` で確認する。

**defusedxml は入れず、ガードで DTD を拒否する案を推す。** openpyxl の公式文書は、この攻撃を防ぐには defusedxml を入れるよう勧めている。しかし defusedxml 0.7.1 の `iterparse` は純 Python の XMLParser を使う[ソース]。純 Python 版は C 版の約 3.8 倍遅かった(27MiB で 7.7 秒対 2.0 秒。defusedxml 自体ではなく、C 拡張を無効にした ElementTree での測定)[実測]。DTD の拒否なら 3 形式に同じように効き、速度も落ちない。

- 検査は UTF-8 と、UTF-16LE/BE で符号化した `<!DOCTYPE` の両方で行う。
- 正常な Office 文書は DTD を持たないと理解しているが、OPC 規格の条文は確認できなかった[推測]。
- 公式の推奨に従うことを優先するなら defusedxml を足せばよい。コードの変更は要らず、大きなシートが遅くなるだけ。

### 3.3 メモリと時間

lxml で DOM を作ったときの増分[実測]:

| 入力 | 時間 | 増えた常駐メモリ |
|---|---|---|
| docx 風 16MiB | 0.32 秒 | 179MiB(約 11 倍) |
| docx 風 33MiB | 0.71 秒 | 358MiB |
| docx 風 66MiB | 1.35 秒 | 718MiB |
| 空要素だけ 32MiB(意地の悪い例) | 1.46 秒 | 1,028MiB(約 32 倍) |
| 空属性つき要素だけ 32MiB(同上) | 1.62 秒 | 1,313MiB(約 40 倍) |

- ElementTree の `iterparse` は 71MiB のシート風 XML で 5.4 秒、増分 32MiB。openpyxl のセル変換の時間は含まない。
- lxml は `huge_tree` を有効にしない限り、1,000 万文字超のテキストノードと 256 段超の入れ子を拒否する[実測]。`huge_tree=True` は使わない。
- 登録 API の応答待ちは 300 秒(`indexer_client/config.py:20`)、1 バッチは最大 50 件・64MiB。上限近い xlsx が 1 バッチに多数入ると超えうる。

**上限値の案**(定数でよい。設定項目にするのは要件外):

| 項目 | 値 | 根拠 |
|---|---|---|
| ZIP の項目数 | 10,000 | markitdown と同じ |
| docx・pptx の 1 部品 | 32MiB | 通常の文書で約 360MiB、最悪で約 1.3GiB。docx 風の 32MiB は本文で約 6MiB にあたり、`max_content_bytes` の既定 5MiB と釣り合う |
| docx・pptx の合計 | 64MiB | 部品は 1 つずつ解析し、参照を残さない |
| xlsx の 1 部品・合計 | 128MiB | シートは逐次処理なので DOM より緩くできる |
| xlsx の走査セル数 | 500 万 | 4.2 の空範囲対策 |

128MiB を超える正常な大型 xlsx は `extract_failed` になる。原本の上限が 20MiB なので起こりうる。困る場合は 256MiB に上げる。

### 3.4 lxml の更新

- 6.2.0 / 6.2.1 は、実体の解析失敗で `iterparse()`・`XMLPullParser` が落ちる問題(GHSA-59qx-3jjv-x996)、DTD 内のコメントが target パーサーに渡りメモリを壊す問題(GHSA-27mw-m39x-fm32)、同梱 libxml2 の脆弱性を直した。現在の 6.1.3 には入っていない。
- 6.2.0 の修正は `resolve_entities=False` を覆えておらず、6.2.1 で直った。**6.2.1 以上**にする。
- 推奨案は `etree.fromstring` だけを使うので前 2 つを直接は踏まないが、更新のコストは小さい。HTML 抽出(beautifulsoup4 + lxml)の回帰テストを通すこと。

### 3.5 外部参照・マクロ・暗号化

- **外部参照**: python-docx は `is_external` の rels をたどらない[ソース]。自前の走査でも `TargetMode="External"` は無視する。openpyxl は `keep_links` の既定が `True` で、外部ブックのキャッシュを ZIP 内から読む。取得しに行くわけではないが、不要なので `False` にする。
- **マクロ**: どのライブラリにも VBA の実行機能はない。openpyxl の `keep_vba` は保持するだけで、文書にも「使えるという意味ではない」とある。ガードで `vbaProject.bin` は空になる。
- **暗号化**: パスワードつきの Office ファイルは ZIP ではなく **OLE(Compound File)** で、`EncryptedPackage` と `EncryptionInfo` のストリームを持つ(MS-OFFCRYPTO、Didier Stevens)。`zipfile` では `BadZipFile: File is not a zip file` になり、破損と区別できない[実測]。
- **判定の案**: 先頭 8 バイトが `D0 CF 11 E0 A1 B1 1A E1` で、中に UTF-16LE の `EncryptedPackage` があれば暗号化、なければ破損(`.xls` を `.xlsx` に改名したものなど)。
- **失敗の種別**: `ENCRYPTED_PDF` を `ENCRYPTED_DOCUMENT` に広げるか、別の値を足す。`ExtractionFailureReason` を参照するのは `extraction/` の中だけだった。上限超過には専用の値(例: `EXPANDED_SIZE_EXCEEDED`)を設けると、破損と区別できる。

## 4. 抽出の落とし穴

### 4.1 docx

python-docx 1.2.0 の動作[ソース]:

| 対象 | 動作 |
|---|---|
| 本文の順序 | `iter_inner_content()` が段落と表を文書順に返す。`paragraphs` と `tables` を別々に使うと順序が失われる |
| `w:ins`(変更履歴の挿入)、`w:sdt`(コンテンツコントロール) | 本文直下の `w:p`・`w:tbl` だけを見るため**欠落**。段落の中でも `w:r`・`w:hyperlink` だけを見るため欠落。Issue #1489・#1538 は未解決 |
| テキストボックス(`w:txbxContent`)、`mc:AlternateContent` | 欠落(#1389 も同じ指摘) |
| ルビ(`w:ruby`) | `run.text` の対象に含まれず、**親文字ごと欠落** |
| 横結合(`gridSpan`)・縦結合(`vMerge`) | `row.cells` が同じセルを繰り返し返すため**重複** |
| 入れ子の表 | `cell.text` には出ない |

走査の案:

- `w:p`・`w:tbl` を文書順に処理し、`w:sdtContent`・`w:ins`・`w:moveTo`・`w:hyperlink`・`w:smartTag`・`w:customXml` は中に入る。
- 除く: `w:del`・`w:moveFrom`・`w:delText`・`w:instrText`(フィールドコード)・`w:rt`(ルビの読み)・`mc:Fallback`(`mc:Choice` との重複)。
- `w:t` は文字、`w:tab` はタブ、`w:br`・`w:cr` は改行、`w:noBreakHyphen` は `-`。
- テキストボックスは、含んでいる段落の直後に独立した段落として出す。
- 表は 1 行を 1 行にし、`w:tc` を 1 回ずつ読んでタブで区切る(結合の重複が起きない)。セル内の改行は空白にする。入れ子の表は、そのセルの中に平らに展開する。
- ヘッダー・フッター・脚注・コメントは初版では対象外を推す。要件は「段落・表」で、ヘッダー類は定型文が検索のノイズになる。脚注は本文の情報なので、対象外にするなら README に書く。

### 4.2 xlsx

openpyxl 3.1.5 の動作[ソース]と対処:

| 落とし穴 | 対処 |
|---|---|
| 数式セル: `data_only=False` だと数式の文字列、`True` だと最後に保存された計算結果。結果がなければ `None` | `data_only=True`。結果のないセルは空にし、数式は出さない。Excel 以外が生成して再計算していないファイルは値が欠ける |
| `read_only` は `<dimension>` を信じる。誤っていると、範囲外が切られるか、空で埋められる | 各シートで `reset_dimensions()` を呼ぶ(公式文書も誤った範囲の対処に挙げる) |
| 行番号の飛びは空行で埋める。**行番号に上限の検査がない**ため `r="999999999"` で長く回る | 走査量(行ごとに `max(1, len(row))`)を数え、500 万で打ち切る |
| 行の幅は最後のセルまで。最終列(16,384 列目)だけに値がある行は 1 行約 0.6 ミリ秒[実測]。100 万行なら約 10 分 | 同上 |
| 共有文字列は全件をメモリに持つ | 展開後の上限で抑える |
| `<dimension>` がないシートは、大きさを調べるために一度全体を読む(2 倍の時間) | 許容 |
| 結合セル | `read_only` では左上だけに値があり、重複しない |
| ふりがな(`rPh`) | `Text.content` は含めない。対処不要 |
| `_x000D_` などのエスケープ | セルの値では復元されない。`_x000D_` は空白に置き換える |
| 警告に値が入ることがある(日付の範囲外など) | `pdf.py` の方針にそろえ、openpyxl の警告を抑える |

値の変換の案: 整数はそのまま、小数は `format(v, ".15g")`、日時は ISO 8601(0 時ちょうどは日付だけ)、真偽値は `TRUE` / `FALSE`。書式(%・通貨・桁区切り)は再現しないので、15% は `0.15` になる。

出力の案: シートごとに、シート名の行、続けてタブ区切りの行。行末の空セルと空行は省く。シートの間は空行。非表示シートも含める(ファイルを読める人は見られるため)。

### 4.3 pptx

- **縦タブに注意(このプロジェクト固有)**: python-pptx は段落内改行(`a:br`)を `\v` で返す[ソース]。`normalization.py:16` は U+000B を**空白に置き換えず除去する**ため、改行の前後の語がつながる。案 B を採るなら `\v` を `\n` に直してから渡す。案 A では最初から `a:br` を改行にする。
- **グループ図形**: `shapes` はグループを 1 つの図形として返し、`has_text_frame` は常に False。`p:grpSp` の中を再帰する。
- **ノート**: python-pptx の `notes_slide` は、ノートがないと**新しく作る**。`has_notes_slide` を先に見る。自前なら rels の `notesSlide` をたどり、`type="body"` のプレースホルダーだけを読む(スライド番号などを除く)。
- **結合セル**: `hMerge` / `vMerge` のついた `a:tc` は飛ばす。
- **順序**: スライドは `presentation.xml` の `sldIdLst` の順(ファイル名の番号順ではない)。図形は XML の順で、重なりの順にあたり、見た目の順とは限らない。markitdown は上端・左端で並べ替える。位置をレイアウトから継承する図形の解決が要るので、初版は「タイトルを先頭、残りは XML 順」を推す。
- **対象外**: SmartArt とグラフの文字は別の部品にあり、取れない。README に書く。
- 出力の案: スライドごとに本文、表(タブ区切り)、ノート。スライドの間は空行。

### 4.4 csv・tsv

- **`field_size_limit` の既定は 131,072 文字**。超えると `_csv.Error`[実測]。閉じ忘れの引用符は残り全体を 1 つの欄にするため、普通のファイルでも起こる。
- 対処の案: 上限は変えない(プロセス全体の設定のため)。`csv.Error` のときは、**復号済みの文字列をそのまま本文にする**。文字は読めているので `extract_failed` にする理由がない。
- `io.StringIO(text, newline="")` で渡す。セル内の改行は空白にする。
- NUL は Python 3.12 ではエラーにならず、正規化で除かれる[実測]。
- 区切りは MIME で固定する(csv は `,`、tsv はタブ)。`csv.Sniffer` は推定なので使わない。`;` 区切りの csv も、文字は失われない。
- 出力はタブ区切りの行で xlsx とそろえる。
- 文字コード: 既存の `decode_text()`(UTF-8 → CP932)で Shift_JIS と BOM つき UTF-8 を読める。UTF-16 は、File System では `undecodable_text`、Web では Crawler が変換して読める。この差は既存の形式と同じ。

## 5. Crawler の MIME

| 事例 | 出典 | 扱いの案 |
|---|---|---|
| `text/csv`、`text/tab-separated-values` | Apache httpd・Tomcat・ASP.NET Core の対応表 | 正式な値 |
| `application/octet-stream` | **nginx の `mime.types` には csv・tsv がなく**、同梱の `nginx.conf` の既定値になる | 既存の拡張子による補正で足りる |
| `text/plain` | 2004 年の Bugzilla の CSV 出力 | 同上 |
| `application/csv` | PHP のサンプル(phppot)。markitdown も受け付ける | `text/csv` に読み替える |
| `text/comma-separated-values` | Bugzilla 230293 の議論 | 同上 |
| `application/vnd.ms-excel` | Firefox + Excel 入りの Windows が csv に付ける(Bugzilla 1801755)。**クライアント側の事例で、サーバーの応答としての一次情報は見つからなかった** | 拡張子が csv・tsv・xlsx のときだけ補正。それ以外は対象外のまま |

- Crawler で正式な値にそろえ、Indexer は表の 5 つの MIME だけを扱う。
- `application/vnd.ms-excel` を `_UNSPECIFIC_CONTENT_TYPES` に足すと `.html` などの拡張子でも補正される。対象の拡張子を限る別の表にする。
- `_TEXT_MIME_TYPES`(`content.py:37`)に csv・tsv を足す。Office 形式は足さない(原本を変換しない)。
- `size_hint_of`(`content.py:154`)は、変換しない PDF だけで `Content-Length` を使う。Office 形式も変換しないので、同じ扱いにできる。
- 拡張子のない URL で `Content-Disposition` のファイル名だけが頼りの場合は判定できない。既存の形式と同じ制約。
- Office の一時ファイル `~$名前.docx` は共有フォルダーに残りやすく、`extract_failed` として並ぶ[推測]。先頭が `.` でないので `include_hidden` では除けない。`exclude_patterns` の例として README に書くか、既定で除くかの判断が要る。

## 6. プロジェクトの前提(確認した箇所)

- `apps/indexer/pyproject.toml`: 依存は `>=x,<y` で指定。`Dockerfile` は `--no-dev` なので、dev 依存は本番イメージに入らない。
- `extractor.py:56`: MIME で分岐し、失敗は `ExtractionFailed` で返す。`truncated` は長さによる切り詰めでだけ真になる。**走査量の上限で打ち切ったことを `truncated` に反映するには、戻り値の拡張が要る。**
- `pdf.py:43`: 本文が上限を超えたら残りを読まない。シート・スライド単位でも同じ方式を使える。
- `pdf.py:32`: 例外の種類に依存せず一括で「読めない」とする。Office も同じにする(`KeyError`・`ValueError`・`BadZipFile`・`XMLSyntaxError`・`zlib.error` など)。
- `config.py:97,101`: `max_raw_bytes` は既定 20MiB(最大 100MiB)、`max_content_bytes` は既定 5MiB(最大 50MiB)。
- `compose.yaml` の `mem_limit` は 1 か所だけで、Indexer にはない。

依存の指定の案:

```toml
dependencies = [
    "lxml>=6.2.1,<7",        # 6.1 から引き上げ
    "openpyxl>=3.1.5,<3.2",  # 追加
]
# dev グループ(テスト用ファイルの作成)
#   "python-docx>=1.2,<2", "python-pptx>=1.0.2,<2"
```

ライブラリで作ったファイルには、変更履歴・テキストボックス・ルビ・暗号化が入らない。これらは XML を手書きしたテストデータで補う。

## 7. 出典

公開・更新日は、確認できたものだけ記載した。

| 情報 | URL | 公開/更新日 | 種別 |
|---|---|---|---|
| python-docx のメタデータ | https://pypi.org/pypi/python-docx/json | 1.2.0: 2025-06-16 | 公式 |
| openpyxl 3.1.5(wheel のソースも確認) | https://pypi.org/pypi/openpyxl/3.1.5/json | 2024-06-28 | 公式 |
| python-pptx のメタデータ | https://pypi.org/pypi/python-pptx/json | 1.0.2: 2024-08-07 | 公式 |
| python-docx のパーサー | https://raw.githubusercontent.com/python-openxml/python-docx/v1.2.0/src/docx/oxml/parser.py | v1.2.0 | ソース |
| python-docx の ZIP 読み取り | https://raw.githubusercontent.com/python-openxml/python-docx/v1.2.0/src/docx/opc/phys_pkg.py | v1.2.0 | ソース |
| python-docx の表 | https://raw.githubusercontent.com/python-openxml/python-docx/v1.2.0/src/docx/table.py | v1.2.0 | ソース |
| python-docx の run | https://raw.githubusercontent.com/python-openxml/python-docx/v1.2.0/src/docx/oxml/text/run.py | v1.2.0 | ソース |
| python-pptx のパーサー | https://raw.githubusercontent.com/scanny/python-pptx/v1.0.2/src/pptx/oxml/__init__.py | v1.0.2 | ソース |
| python-pptx の ZIP 読み取り | https://raw.githubusercontent.com/scanny/python-pptx/v1.0.2/src/pptx/opc/serialized.py | v1.0.2 | ソース |
| python-pptx の Pillow の import | https://raw.githubusercontent.com/scanny/python-pptx/v1.0.2/src/pptx/parts/image.py | v1.0.2 | ソース |
| python-pptx のノート | https://python-pptx.readthedocs.io/en/latest/user/notes.html | - | 公式文書 |
| python-docx #1489 / #1538 / #1389 | https://api.github.com/repos/python-openxml/python-docx/issues/1489 (番号を変えて参照) | 2025-05-16 / 2026-01-21 / 2024-05-07 | Issue・PR |
| openpyxl のセキュリティの注意 | https://openpyxl.readthedocs.io/en/stable/index.html | - | 公式文書 |
| openpyxl の read-only | https://openpyxl.readthedocs.io/en/stable/optimized.html | - | 公式文書 |
| lxml の変更履歴 | https://raw.githubusercontent.com/lxml/lxml/lxml-6.2.1/CHANGES.txt | 2026-11-29 | 公式 |
| defusedxml のソース | https://raw.githubusercontent.com/tiran/defusedxml/v0.7.1/defusedxml/ElementTree.py | v0.7.1 | ソース |
| Pillow の勧告 | https://api.osv.dev/v1/vulns/GHSA-rr9w-vmjp-9cg9 | 2026-12-22 | 脆弱性 DB |
| Python の XML の脆弱性 | https://docs.python.org/3.12/library/xml.html | 3.12 | 公式文書 |
| Python zipfile | https://docs.python.org/3.12/library/zipfile.html | 3.12 | 公式文書 |
| Python csv | https://docs.python.org/3.12/library/csv.html | 3.12 | 公式文書 |
| CPython 同梱の Expat | https://raw.githubusercontent.com/python/cpython/v3.12.16/Modules/expat/expat.h | v3.12.16 | ソース |
| MS-OFFCRYPTO EncryptedPackage | https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-offcrypto/b60c8b35-2db2-4409-8710-59d88a793f83 | 2024-04-16 | 公式仕様 |
| 暗号化 OOXML の構造 | https://blog.didierstevens.com/2018/06/07/encrypted-ooxml-documents/ | 2018-06-07 | 記事 |
| markitdown の ZIP の上限 | https://raw.githubusercontent.com/microsoft/markitdown/main/packages/markitdown/src/markitdown/_archive.py | main | ソース |
| python-calamine | https://raw.githubusercontent.com/dimastbk/python-calamine/master/README.md | master | 公式 |
| nginx の対応表 / 既定値 | https://raw.githubusercontent.com/nginx/nginx/master/conf/mime.types 、同 `nginx.conf` | master | ソース |
| httpd の対応表 | https://raw.githubusercontent.com/apache/httpd/trunk/docs/conf/mime.types | trunk | ソース |
| Tomcat の対応表 | https://raw.githubusercontent.com/apache/tomcat/main/conf/web.xml | main | ソース |
| ASP.NET Core の対応表 | https://raw.githubusercontent.com/dotnet/aspnetcore/main/src/Middleware/StaticFiles/src/FileExtensionContentTypeProvider.cs | main | ソース |
| `application/csv` の例 | https://phppot.com/php/php-csv-file-export | 2022-10-29 | 記事 |
| csv の MIME(Firefox) | https://bugzilla.mozilla.org/show_bug.cgi?id=1801755 | - | Issue |
| csv の MIME(過去の議論) | https://bugzilla.mozilla.org/show_bug.cgi?id=230293 | 2004〜 | Issue |

## 8. 確度と不確かな点

**確度が高い**: 版・ライセンス・依存、3 ライブラリのパーサー設定、ZIP の宣言値の偽装、Expat・libxml2 の増幅率の制限、csv の上限、暗号化ファイルが OLE になること。

**中程度**: 推奨案そのもの(比較に基づく判断)。上限値(合成データと macOS での測定から決めた。Linux コンテナと実際の社内文書で見直す)。

**未確認・見つからなかったもの**:

- openpyxl・python-docx・python-pptx の実動作と、openpyxl の実際の処理速度
- OPC 規格の DTD 禁止の条文
- サーバーが csv を `application/vnd.ms-excel` で返す一次情報
- Strict 形式の OOXML(名前空間が異なる)。自前の走査はローカル名で照合すれば両対応にできる見込み[推測]
- docx2txt の内部

**呼び出し元が決めること**:

1. docx・pptx を自前走査(案 A)にするか、3 ライブラリ(案 B)にするか
2. 走査量の上限に達したとき、途中までの本文を `truncated` で登録するか(推奨)、`extract_failed` にするか
3. ヘッダー・フッター・脚注を対象外とするか
4. `~$` の一時ファイルを既定で除くか
