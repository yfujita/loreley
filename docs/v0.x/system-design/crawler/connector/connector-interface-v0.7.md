# Connector 共通インタフェース設計書 v0.7(v0.4〜v0.6 への追補: 列挙中の個別エラーのスキップ)

- 版: v0.7
- 更新日: 2026-12-27
- 前版: `connector-interface-v0.6.md`(変更しない。v0.4・v0.5 への追補)。v0.4・v0.5 も変更しない
- 本書の形: **追補**(v0.6 と同じ形)。共通インタフェースの設計は **v0.4・v0.5・v0.6・本書の 4 つを組で読む**。食い違うところは、新しい版を優先する。本書にない節は、それを持つ最も新しい版のまま。見出しの番号は v0.4 の節番号を指す(3.3 の 2b・10 は本書で足したもの)。
- 出典: タスク `20261227_crawler_skip_errors`(GitHub Issue #158)の要件定義 `agent_tasks/20261227_crawler_skip_errors/0000-requirements-definition.md`(以下「0000」)と、作業プラン `0001-work-plan.md`(以下「プラン」)の D1・D2・D5。
- v0.7 の改訂の要点:
  - `EnumerationStream.next()` の戻り値に、第 3 の型 `EnumerationSkip` を足す。Connector は、起点以外の個別の対象を列挙できなかったとき、列挙を終わらせずにこれを返す。
  - 3.3 の 2(完全性)に例外 2b を足す。個別の対象の失敗をすべて `EnumerationSkip` で申告していれば、`Completed` を返してよい。
  - 例外の送出が列挙の終端であることは変えない。
  - FS も、列挙中の OS の呼び出しに限り、Connector の中で上限つきのリトライをしてよい。
- **変えないもの**: `external_id`・`document_id` の規則、`ConnectorError` の分類名と属性、`fetch` の契約、`DocumentRef`・`Completed` の項目。
- 変更した節: 1.4、3.1、3.2、3.3(2b・10 を追加)、6.2、9章、10章(#6・#13 を改め、#19〜#23 を追加)、11.2(CI-K-17)、11.3(CI-P-24〜26)。

本書で使う区分: 「確定」は、0000 の「確定方針」(ユーザーが起票した Issue の本文)にある内容。「採用した案」は、プランの判断、または本書で補った細部で、ユーザーの包括指示(承認は不要。推奨案で進める)に基づいて採用したもの。**個別の内容をユーザーが確認したものではない**。ほかは v0.4 の凡例のとおり。コードの事実は main `3fedd4c` の時点。

本書で足す ID: CI-K-17(確定)、CI-P-24〜26(採用した案)。

---

## 1.4 への追記(設計原則 2 の注記)

v0.4 の設計原則 2「列挙の完了を明示させる」に、v0.5 の例外(2a)に続けて次の注記を加える。

- 例外(3.3 の 2b): 個別の対象(Web の 1 URL、FS の 1 エントリ・1 サブディレクトリ)のエラーで欠けた列挙は、欠けた対象を 1 件ずつ申告したうえで完了にする。列挙できなかった既存の文書が、TTL・割合ルールなどの既存の規則に従って削除されうることは許容する(確定。CI-K-17)。起点の失敗など、列挙を続けられない失敗は、これまでどおり完了にしない。

## 3.1 への追記(リトライの分担)

v0.4 の「Connector は内部でリトライしない」(CI-P-5)の例外は、列挙中の HTTP 取得(Web。CI-K-11)だった。これに、**FS の列挙中の OS の呼び出し**を加える(採用した案。CI-P-26)。

- 理由: `crawl` は列挙を途中からやり直せない(`next()` は列挙の位置を進める)。一時的なエラーを再試行してからスキップにする(確定。CI-K-17)には、失敗した呼び出しを知る Connector が再試行するしかない。
- 回数・待ち・対象・列挙全体の上限は、各 Connector の文書が決める(Web は Web 文書の 7.5、FS は FS 文書 v0.6 の 4.6)。待ちの間は、渡された `interrupt` で中断できるようにする。
- `fetch` は、どの Connector でも内部でリトライしない(v0.4 のまま)。

## 3.2 への追記(`EnumerationSkip`)

v0.4 の 3.2 の疑似シグネチャを、次のとおり改める(採用した案。CI-P-24)。

```
EnumerationStream
  next() -> DocumentRef | EnumerationSkip | Completed     # 失敗は ConnectorError の送出(v0.4 のまま)

EnumerationSkip                        # 列挙できずに飛ばした対象 1 件(v0.7)
  reason            : EnumerationSkipReason   # 下の表
  message           : string           # 理由の説明文。ログと failure_detail に出してよい文字列
  display_name      : string           # 対象の表示形。ログとジョブ記録に出してよい文字列(null は不可)
  consecutive_count : integer          # この対象を含む、連続してスキップした件数(1 以上。3.3 の 10)
```

- 置き場は `connectors/interface/models.py`。`EnumerationSkip` は変更できない値(frozen dataclass)、`EnumerationSkipReason` は文字列の列挙型。
- `display_name` の作り方は `DocumentRef.display_name`(v0.6 の 3.2)と同じ規則に従う(秘密を伏せ、`format_display_text` を通す)。
- `message` には、CI-P-17 と v0.6 の 6.1 の制限(本文・認証情報・FS の `root` の絶対パス・伏せていないクエリの値を入れない)がすべて当てはまる。
- `EnumerationSkip` は `external_id`・`document_id`・`locator` を持たない。列挙できなかった対象は文書と決まっていない(ディレクトリや、リンクを辿るだけのページを含む)ため。

`EnumerationSkipReason` の値(採用した案。CI-P-24。どの観測がどれになるかは、Web 文書 v0.8 の 8.2 と FS 文書 v0.6 の 7.1 が正本):

| 値 | 意味 |
| --- | --- |
| `access_denied` | 権限がない、またはログインを求められた |
| `unreachable` | 接続できない、タイムアウトした、サーバー・共有がエラーを返した |
| `not_found` | 走査の途中で対象が消えた(FS だけ。Web の 404・410 は正常な除外で、スキップにしない) |
| `redirect_refused` | 範囲外へ転送された、リダイレクトがループした、回数の上限を超えた(Web だけ) |
| `robots_unavailable` | robots.txt を取得できず、要求してよいか判定できない(Web だけ) |
| `connection_not_allowed` | 接続先の検査で拒否した、または TLS 証明書を検証できない(Web だけ) |
| `unparsable` | 応答を展開・解析できない、または上限の大きさを超えた(Web だけ) |
| `other` | 上のどれでもない |

- `ErrorCategory` を流用しない理由: 列挙の `ErrorCategory` は「列挙全体の失敗」を表し(`scope=source`)、管理者が対処を選ぶ粒度の区別(権限・到達不能・転送など)を持たないため。
- 採らない案: (a) スキップを例外で伝える。ジェネレータは例外で終わると続きを返せず(FS の実装)、「例外は終端」という契約も崩れる。(b) `Completed` に件数だけを載せる。1 件ごとのログと連続の判断ができず、失敗・取り消しで終わったときに件数が残らない。

## 3.3 への追記(列挙の契約)

### 2b(新規。完全性の例外。確定 CI-K-17。申告の形は採用した案 CI-P-24)

2 の例外として、Connector は、**起点以外の個別の対象**を列挙できなかったときに限り、それを `EnumerationSkip` で申告して列挙を続け、`Completed` を返してよい。次をすべて満たす。

1. 列挙できなかった対象 1 件につき、`EnumerationSkip` を 1 回返す。申告せずに飛ばさない。
2. 一時的なエラーは、Connector 文書の方針で再試行し、尽きてから申告する。恒久的なエラーは再試行しない(確定。CI-K-17)。
3. 対象が読めないために、その先(リンク先・配下)の対象が見つからないことは、個別に申告できない。申告した対象の件数は、列挙できなかった文書の数ではない。
4. 正常な除外(対象外の形式、範囲外、robots の拒否、Web の 404・410 など。各 Connector の文書が定めるもの)は、エラーではないので申告しない。
5. 次の失敗は `EnumerationSkip` にしない。これまでどおり例外で列挙を終わらせる。
   - 起点の失敗(Web の起点 URL のどれか、FS の `root`)
   - Connector の不具合とみなす想定外の例外、プロセス全体の資源の不足(`EMFILE`・`ENFILE`・`ENOMEM`、Web の名前解決のスレッドの上限など)
   - 中断(`ConnectorInterrupted`。失敗ではない)
6. 安全のための判定(アクセス範囲、接続先の検査、robots.txt、認証情報の除外)で要求しないと決めた対象を、スキップの後に別の方法で取りに行かない(確定。0000)。

2a(処理量の上限での打ち切り)の 2・3 にある「判定できない観測があれば `Failed`」は、「個別の対象なら `EnumerationSkip`、列挙を続けられない失敗なら `Failed`」と読み替える。2a と 2b は同じ列挙で同時に起きてよい。

### 10(新規。`EnumerationSkip` の扱い。採用した案。CI-P-24・25)

- **終端ではない**: `EnumerationSkip` を返した後も、`next()` は続きを返す。終端は、これまでどおり `Completed` か例外のどちらか 1 つ。
- **連続の件数**: `consecutive_count` は Connector が数える。スキップのたびに 1 増やし、**データソースから正常に読めたことが確かな対象で 0 に戻す**(何を正常とするかは各 Connector の文書。データソースに触れない判定では戻さない)。`DocumentRef` が返らない正常な読み取り(空のディレクトリ、404 など)は `crawl` から見えないため、数える責務を Connector に置く。
- **打ち切りの判断は `crawl`**: 上限の値を Connector に渡さない。`crawl` が `consecutive_count` を上限と比べ、達していれば列挙を打ち切ってジョブを `failed` にする(architecture v0.9 の 6.3)。Connector は上限を知らずに申告を続ける。
- **共通処理の検査**: 列挙の包みが形を検査する。`reason` が `EnumerationSkipReason`、`message` と `display_name` が文字列、`consecutive_count` が 1 以上の整数(真偽値は不可)でなければ、`connector_internal_error`(source)にする。
- **共通処理は素通しする**: `EnumerationSkip` を ID の集合・重複除去・`enumerated_count`・`max_enumerated_documents` の計数に入れない。

---

## 6.2 への追記(`enumeration_incomplete` の意味と、列挙の失敗の `scope`)

- **`enumeration_incomplete`**: Connector は、この分類を送出しなくなる(Web は起点なら `source_*`、起点以外はスキップ。FS は `root` なら `source_*`、配下はスキップ)。分類名は残し、`crawl` が「列挙中のエラーが上限まで続いたので打ち切った」ことを `failure_detail` に示すために使う(architecture v0.9 の 6.3)。将来の Connector が、続けられない途中の失敗に使うことは妨げない。
- v0.4 の「列挙は途中で 1 件ごとの失敗を返さず、`DocumentRef` を返すか、列挙全体を `Failed` にするかのどちらか」は、次に改める: 列挙は、個別の対象の失敗を `EnumerationSkip` で返し、続けられない失敗は列挙全体の `Failed` にする。`ConnectorError` で終わる列挙の失敗が `scope=source` だけであることは変わらない。

---

## 9章 への追記(FS / Web への適用性)

| インタフェース要素 | FS | Web | 適用 / 論点 |
| --- | --- | --- | --- |
| `EnumerationSkip`(3.2・3.3 の 2b・10) | 1 エントリ、または 1 サブディレクトリ | frontier から取り出した 1 URL | v0.7 で足した。分類は `not_found` が FS だけ、`redirect_refused`・`robots_unavailable`・`connection_not_allowed`・`unparsable` が Web だけ |
| 列挙中のリトライ(3.1) | OS の呼び出し(FS 文書 v0.6 の 4.6) | HTTP 取得(Web 文書の 7.5) | v0.7 で FS を足した。どちらも `interrupt` で中断できる |

## 10章 への追記(テスト観点)

| # | 観点 | 期待 |
| --- | --- | --- |
| 6(改め) | 列挙の終端 | 完了時は `Completed`。個別の対象を列挙できないときは、対象ごとに `EnumerationSkip` を返してから `Completed`。起点の失敗は `Failed`。途中で `close()` したら完了にならない |
| 13(改め) | 中断の問い合わせ | v0.4 の #13 のうち「FS は `interrupt` を呼ばない」を改める。FS も列挙中は `interrupt` を呼び、真なら `ConnectorInterrupted` を送出する(FS 文書 v0.6 の 10章 #27) |
| 19(新規) | スキップの後の継続 | `EnumerationSkip` の後の `next()` が、続きの `DocumentRef` を返し、最後に `Completed` を返す |
| 20(新規) | 形の検査 | `reason` が列挙型でない、`message`・`display_name` が文字列でない(`null` を含む)、`consecutive_count` が 0・負・真偽値・整数以外のとき、`connector_internal_error`(source) |
| 21(新規) | 計数に入らないこと | `EnumerationSkip` を何件返しても、`enumerated_count`・重複除去・衝突の検出・件数の上限が変わらない |
| 22(新規) | 連続の件数 | スキップが続くと 1、2、3 と増え、正常な判定を挟むと 1 に戻る(FS・Web) |
| 23(新規) | 漏洩しないこと | `message`・`display_name` に、クエリの値、URL のユーザー情報、FS の `root` の絶対パス、生の制御文字が入らない(FS・Web) |

## 11.2 への追記(確定)

| ID | 内容 | 出典 |
| --- | --- | --- |
| CI-K-17 | Web の個別 URL と、FS の個別ファイル・サブディレクトリの失敗は、対象をスキップして列挙を続ける。一時的なエラーは既存の方針で再試行し、上限に達したら個別エラーとして扱う。恒久的なエラーは再試行しない。個別のスキップがあっても、通常の終端に達すれば正常完了とする。列挙できなかった既存の文書が、既存の規則(TTL・割合ルールなど)で削除されることを許容し、削除を抑止する仕組みを足さない。起点・システム全体の失敗、契約違反、取り消し、所有権の喪失は、個別スキップと混同しない。v0.5 の 2a の 3「上限以外の理由で欠けた列挙は完了にしない」のうち、個別の対象の失敗の分はこの決定で改まる | 0000 の「確定方針」 |

## 11.3 への追記(採用した案)

| ID | 内容 | 本書 | 影響・代わりの案 |
| --- | --- | --- | --- |
| CI-P-24 | 型 `EnumerationSkip`(`reason`・`message`・`display_name`・`consecutive_count`)と `EnumerationSkipReason`(8 値)を足し、`next()` が返せるようにする。対象 1 件につき 1 回。例外は終端のまま。プランの分類名 `connection_refused` は、OS の「接続を拒否された」(`ECONNREFUSED`。本書では `unreachable`)と紛れるので `connection_not_allowed` にした | 3.2、3.3 の 2b・10、10章 | 列挙の戻り値を受け取る所(`documents`・`crawl`)に分岐が増える。代わりの案は 3.2 |
| CI-P-25 | 連続の件数は Connector が数え、上限との比較は `crawl` がする | 3.3 の 10 | 代わりの案: `crawl` が数える。文書にならない正常な判定が見えず、散在するエラーを連続と誤認する |
| CI-P-26 | FS の列挙中の OS の呼び出しを、Connector の中でのリトライの対象に加える(CI-P-5 の例外の追加) | 3.1 | 代わりの案: FS は再試行せず即座にスキップする。0000 の「一時的なエラーは既存のリトライ方針に従って再試行」を満たさない |
