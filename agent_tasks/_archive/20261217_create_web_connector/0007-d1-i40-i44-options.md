# 0007 D1: I-40・I-44 の判断材料(案)

日付: 2026-12-17
担当: system-designer(報告をメインエージェントが保存)。設計書は書き換えていない。以下の推奨はすべて「案」で、ユーザーの判断(U1)が必要。

## 前提として確認された事実(system-designer の報告より。根拠の行番号は報告時点)

- 現在の契約: Connector は内部でリトライしない(interface 3.1 の CI-P-5。承認済みの案)。待機によるペーシングは許されている。列挙の `Failed` は `retry` の属性に関わらずリトライされず、ジョブは `failed` になる(architecture 6.2・4.6)。共通処理の `DocumentEnumeration` は最初の失敗を保持し、以降の `next()` でも同じ失敗を送出する(再開できない。`documents/enumeration.py`)
- 取得時のリトライは Crawler が `Retrier` で行う(`crawl/fetch_stage.py`、`common/retry.py`)。`Retry-After` は参照しない。`ConnectorError` に `Retry-After` を運ぶ項目はない。`common` はどのモジュールからも import できる
- 取り消しは Job Runner の確認点だけで反映される。`next()` の中の待ちは中断できない(architecture 4.7)
- Indexer の `decode_text` は宣言を見ず、UTF-16/32 の BOM は読めない扱い、次に `utf-8-sig`(厳密)、次に `cp932`(厳密)の順(`decoding.py`)。この方式は K71(2026-11-11 にユーザー承認。「UTF-8 → CP932、自動判定ライブラリは使わない」)
- `mime_type` のパラメータは抽出の前に捨てられるが、検索インデックスには受け取った文字列のまま保存され、メタデータ変化の判定(indexer-api 4.3 (b))にも使われる
- 読めない文書は `undecodable_text` の `extract_failed` になり、タイトルとメタデータだけが登録される。**スキップではない**(D1 の依頼文の「スキップ」は誤りだった。D2 は `extract_failed` を前提にする)
- FS は `mime_type` にパラメータを付けず、文字コードは Indexer が判定する前提(connector-file-system-v0.3)。FS の EUC-JP・ISO-2022-JP にも同じ制約がある
- PD 4.2: Indexer は原本を保存しない。どちらの方式でも、誤った復号を直すには再クロールが要る(R3 の「Indexer 側なら再処理で足りる」は成り立たない。報告者の解釈)

## I-40 / CI-U-11: 列挙中の一時的な失敗

| 案 | 内容 | 変わる文書 | FS・共通処理への影響 | 削除の安全性 | 備考 |
|---|---|---|---|---|---|
| **(a) Connector 内で上限付きリトライ(推奨)** | 列挙の `next()` の中で行う HTTP 取得(ページ・robots.txt・サイトマップ)に限り、一時失敗(接続エラー・タイムアウト・5xx の一部・429)を上限付きで再送。尽きたら従来どおり列挙の `Failed` | interface 3.1 の CI-P-5 に例外を追記、CI-U-11 を解消、9章を更新。architecture 6.1 の「Connector は内部でリトライしない」に例外を追記、13.8 を更新(6.2 は変えない) | なし。FS・共通処理・既存テストは変わらない | 保たれる | 実装は小(`common.retry` を再利用できる)。`next()` の中の待ちは中断できず、取り消しの反映が遅れる |
| (a') (a) の変形: 失敗ページを後回しにして再訪 | frontier の末尾に回して上限付きで再訪 | (a) と同じ | (a) と同じ | 保たれる | 長めの障害を吸収しやすいが、frontier の状態が増える(中) |
| (b) `EnumerationStream` に再開の契約 | `next()` が「再開できる一時失敗」を送出したら、Crawler が `Retrier` で待ってから `next()` を呼び直す | interface 3.2・3.3・6章、architecture 6.2・4.6・4.8 | 共通処理の失敗保持を変える。そのテストも直す。FS は挙動不変 | 保たれる | 取り消しの反映は良いが、契約と共通処理の変更(中)。MVP には大きい |
| (c) 列挙全体を再実行 | 失敗したら `enumerate()` を最初から | architecture 6.2・4.6・7.7 | 共通処理の ID 集合・`enumerated_count` を変える | 保たれる | 失敗のたびに数千ページを再取得し負荷が倍増。ページ数が多いと成功しにくい(中〜大) |
| (d) 現状維持 | 一時失敗が 1 件でもあれば列挙全体が `Failed` | なし(CI-U-11 を「現状維持」で閉じる) | なし | 保たれる | 失敗が続くとクロールが完了せず、削除も進まない |
| (e) 判定できなかったページを飛ばして `Completed` | — | — | — | **破れる**(CW-P-2 と要件に反する) | 不採用 |
| (f) 列挙では取得せず URL を先に返す | — | CW-U-14 の構成 | — | `fetch` が失敗するとそのページ以降のリンクが欠け、問題が移るだけ | 不採用 |

- 計算例(推測。ページごとの一時失敗が独立に確率 p で起きると仮定): 1 回の列挙が成功する確率は (1−p)^N。N=3,000 のとき、p=0.0001 で約 74%、p=0.001 で約 5%。(c) は 1 回ごとの成功率が同じなので改善しにくい。(a) で 3 回試せば、独立な失敗ならページの失敗率は p^3 になる(サーバ再起動など相関のある障害は、待ちの長さを超えると吸収できない)
- 429・`Retry-After`(どの I-40 案でも共通の案): `Retry-After` をホストごとの「次の要求を送ってよい時刻」としてペーシングに反映する(CI-P-5 が許す範囲。契約の変更は要らない)。取得(`fetch`)時の 429 は従来どおり `fetch_transient` で、再送は Crawler のリトライが行い、送る前にペーシングで `Retry-After` を守る(続けば取得段階の連続スキップ 20 件で `failed` になり、安全側)。列挙中の 429 は (a) のリトライの対象。`Retry-After` には上限を置き、超える値なら待たずに「尽きた」扱いにする(値は D2)。(a) は列挙中の取得だけに限る(取得時まで Connector でもリトライすると Crawler の 3 回と掛け合わさり最大 9 回になるため)
- (a) の条件(案。数値は D2): 対象は接続エラー、接続・読み取りのタイムアウト、502・503・504(500 を含めるかは D2)、429。それ以外の 4xx、プロトコル異常、文字コードの失敗は対象外。上限は、1 ページあたりの試行回数・待ちの合計・`Retry-After` の上限の 3 つ(列挙 1 回あたりの総数の上限は D2)。回数はログに件数だけ残し、URL は CW-U-17 の伏字に従う。値は、architecture 6.1 と同じ設定値をレジストリ組み立て時に `WebConnectorType` へ注入する(FS の `FileSystemSettings` と同じ形。`create` の引数は変えない)
- ユーザー承認が必須: (a) は interface の CI-P-5(承認済みの案)と architecture 6.1 の方針を変える。(b)・(c) は interface の契約か architecture 6.2 の変更。(d) は変更なしだが「Web は一時失敗 1 件でクロールが失敗する」制約を受け入れる判断になる

## I-44: 文字コードの扱い(CW-U-12)

| 案 | 内容 | 変わる文書・コード | FS への影響 | 原本と `content_hash` | 備考 |
|---|---|---|---|---|---|
| **A1 Indexer を広げる。charset は `mime_type` のパラメータで渡す(推奨)** | Web Connector は HTTP の `Content-Type` に charset があれば `text/html; charset=<ラベル>` として渡す。Indexer は BOM → パラメータの charset(自前のラベル表)→ HTML の meta の prescan(先頭 1024 バイト、HTML 仕様どおり)→ ESC を含む 7 ビット列は ISO-2022-JP → UTF-8 → CP932 の順に厳密に復号し、失敗したら次の候補へ進む。判定ライブラリは使わない | Indexer の `decoding.py`・`extractor.py` とテスト、indexer-architecture 4.2・K71(承認済みの内容の変更)、indexer-api 4.3、indexer-module-structure。interface 4章の `mime_type` の注記、connector-web CW-U-12。Web Connector は付けるだけ | **改善する**(FS の HTML の meta 宣言と ISO-2022-JP も読める)。FS の送る内容は変わらない。該当文書は次回クロールで `text_hash` が変わり、1 回だけ `updated` になる | 原本のバイト列のまま。`content_hash` の意味は変わらない(interface 5.4) | 読めなければ現行どおり `extract_failed`。ラベルは許可した表でだけ解決し、`codecs` に生で渡さない。ラベルなし EUC-JP は現行と同じ(多くは読めない扱い、短いかなは文字化け)。実装は中 |
| A2 `documents[]` に新しい項目(例: `charset`)を足す | A1 と同じだが渡し方が別項目 | A1 に加え、indexer-api 4.3 の項目、interface 3.2 の `DocumentMetadata`・4章、Crawler の共通処理・モデル | A1 と同じ | 同じ | 中〜大(interface の要素を変える) |
| B Connector が UTF-8 に変換して送る | Web Connector が A1 と同じ順序で復号し UTF-8 にして送る。復号できなければ原本のまま送る | connector-web CW-U-12・13、interface 5.4・7章(「原本」が変換後になる。CI-P-3 に関わる)。Indexer は変わらない | なし(FS の制約は残る) | `content_hash` は変換後のハッシュになり「原本」の意味が変わる。サイズ上限は変換前と変換後で測る対象がずれる(CP932 → UTF-8 で最大約 1.5 倍。推測) | 誤った復号のまま UTF-8 にすると元のバイト列が失われる。meta の古い宣言が残るため、Indexer が将来 bytes で BeautifulSoup に渡すと本文が空になる(R6 V4 D)。Indexer が `str` で渡すという制約が要る。中 |
| C 判定ライブラリを補助に使う(A1 か B に追加) | ラベルも BOM もなく既定の復号に失敗したとき charset-normalizer を使う | A1 か B に加え、依存の追加。K71 の「自動判定ライブラリは使わない」の変更 | A1 と組めば FS にも効く | 同じ | 短文・ASCII の多い HTML で誤判定し、`confidence` は当てにならない(R6 V5)。文字化けのまま索引化される危険が増える |
| D 現状維持(必要なら ESC 規則だけ足す: D') | Web も原本のまま、パラメータなしで送る。Indexer は変えない。D' は Indexer に「ESC を含む 7 ビット列は ISO-2022-JP」の規則だけ足す | D: connector-web CW-U-12 と Indexer 設計に制約として記録。D': indexer-architecture 4.2・K71 と `decoding.py` の小さな変更 | D: なし。D': ISO-2022-JP が直る | 変わらない | ラベルのある EUC-JP のサイトは、ほぼ全ページが `extract_failed`。D' でなければ ISO-2022-JP は文字化けのまま索引化される |

- 推奨理由(A1。案): ①原本のバイト列と `content_hash` の意味を変えない。②判定に必要な情報は A1 で Indexer に揃う(Connector にしかないのは HTTP の charset だけで、`mime_type` のパラメータで運べる。API の項目も interface の要素も変えない)。③FS の同じ制約も、HTML の meta と ISO-2022-JP の分は同時に改善し、文字コードの判断が Indexer の 1 か所に残る。④判定ライブラリを使わない方針は K71 と同じで、R6 V5 の観測とも整合する。欠点: Indexer の変更が要り、K71(承認済み)の変更になる。Connector もリンク抽出のために最小限の文字コードの扱い(lxml へのヒント程度)を持つ
- 実態によって推奨が変わる条件(推測): 社内サイトが UTF-8 と Shift_JIS/CP932 だけなら D(または D')で足りる。ラベルのある EUC-JP・ISO-2022-JP のサイトがあるなら A1 が要る(D では EUC-JP のサイトがほぼ全ページ `extract_failed`)。ラベルのない EUC-JP が多いなら A1 でも救えず、C の検討が要るが、誤判定のリスクがあるので MVP では推奨しない

## 2 つの判断の関係

- I-40 と I-44 は独立で、どの組み合わせでも成立する
- 文字コードの失敗は一時的な失敗ではないので、(a) のリトライの対象外(取得も失敗させず、Indexer の `extract_failed` に任せる)。D2 の判定表に明記する
- (a) の CI-P-5 の改訂と、A1 の interface 4章の注記は、D4a で interface v0.4 として 1 回にまとめられる
- A1 は Indexer の実装を伴うので、G2 の PR 分割に影響する(「Crawler + Indexer」の PR)。(a) は Crawler の中で閉じる
- (a) で `next()` の中に再送の待ちが入ると、取り消しの反映の遅れ(CW-U-16・CI-U-9)が大きくなる。取り消しを Connector に届ける方式(R5 の案 B は interface の変更)と、(a) の待ちの上限は、D2 で一緒に決める

## D2 で決める事項(U1 の回答が前提)

- (a) の数値: 試行回数、1 ページの待ちの合計の上限、`Retry-After` の上限、500 を対象に含めるか、列挙全体の再送の総数の上限の要否。architecture 6.1 の値(3 回、1 秒・2 倍・上限 30 秒)を既定にするか
- (a) の値の渡し方(レジストリ組み立て時の注入。案)と `common.retry` の再利用
- `Retry-After` を反映したホストごとのペーシングの状態の持ち方(列挙と取得で共有。CW-U-7)
- 取り消しの方式(CI-U-9 の A・B・C)と、待ちの上限との組み合わせ
- A1 の場合: ラベル表の範囲(`iso-8859-1`・`ascii` を windows-1252 にするか)、HTTP charset の厳密な復号に失敗したら次の候補へ進む規則(R6 V4 の規則 1。WHATWG とは違う挙動)の採否、prescan を HTML 仕様どおりに作ること(コメント内の偽 meta を拾わない)、Connector が付けるパラメータの正規化、Indexer が `mime_type` をパラメータつきのまま保存するか(推奨はそのまま)、リンク抽出で Connector が使う文字コードの扱い
- 外部情報の調査は必須のものなし。実装時の実測で足りるもの: lxml.html に bytes と HTTP charset のヒントを渡したときの ISO-2022-JP・EUC-JP のリンク抽出、`codecs` に未知・非テキストのラベル(`zlib`・`rot13` など)を渡したときの挙動(許可リストで避ける)

## U1 でユーザーに確認する質問(推奨つき)

- Q-40-1: 列挙中の取得の一時失敗に、(a)「Connector 内で上限付きリトライ。尽きたら列挙の `Failed`」を採り、interface の CI-P-5 と architecture 6.1 にこの例外を追記してよいか。推奨: (a)。選択肢: (a) / (b) 再開の契約 / (d) 現状維持
- Q-40-2: 429・`Retry-After` は、上限付きの「次の要求までの待機(ペーシング)」として扱い、取得時の再送は従来どおり Crawler のリトライに任せる、でよいか。推奨: はい(上限値は D2)
- Q-44-1: Indexer の文字コードの扱いを A1 に広げてよいか(K71 と indexer-architecture 4.2 の変更、`mime_type` に charset のパラメータを許す、を含む)。推奨: A1。選択肢: A1 / B / D / D'
- Q-44-2: 対象にする社内サイトに EUC-JP や ISO-2022-JP のページはあるか。それらに文字コードの宣言(HTTP ヘッダか meta)は付いているか。「ない、または UTF-8・Shift_JIS が大半」なら D' に縮められる。分からない場合の推奨は A1
- Q-44-3: 判定ライブラリ(charset-normalizer)は MVP では使わない、でよいか。推奨: 使わない(K71 と同じ)

## 変更したファイル

- 本作業記録のみ(system-designer はファイルを書いていない)

## 未対応事項・次にやること

- U1: 上の質問をユーザーに確認し、回答を「確定済みの回答」として記録する
- R6b の結果(`research/feasibility-poc-followup.md`)を受け取る
- 回答と R6b の結果を添えて、D2(system-designer による Web Connector の詳細設計)に進む
