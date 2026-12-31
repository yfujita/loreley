# Connector 共通インタフェース設計書 v0.9(v0.4〜v0.8 への追補: 対象ごとの探索)

- 版: v0.9
- 更新日: 2026-12-31
- 前版: `connector-interface-v0.8.md`(変更しない)。v0.4〜v0.7 も変更しない
- 本書の形: **追補**(v0.8 と同じ形)。共通インタフェースの設計は **v0.4〜v0.8 と本書の 6 つを組で読む**。食い違うところは、新しい版を優先する。本書にない節は、それを持つ最も新しい版のまま。見出しの番号は v0.4 の節番号を指す。
- 出典: タスク `20261231_crawl_state_persistence`(GitHub Issue #179)の要件定義 0000 と、作業プラン 0001 の D21。状態管理の正本は `../crawl-state-v0.1.md`(以下 crawl-state)。
- v0.9 の改訂の要点:
  - 列挙を「1 件ずつ返すストリーム」から「1 つの対象を調べて、見つけたものを返す操作」に変える。待ち行列・発見済み・処理済みの管理は `crawl` に移る。
  - `EnumerationStream` と `Completed` をなくし、`EnumerationSession`・`FoundTarget`・`TargetExplored` を足す。
  - `DocumentRef.locator` を文字列にする(保存して後で使うため)。
  - 再開で調べ直す対象(再試行)を `explore` に伝え、`EnumerationSkip` に `is_retry` を足す。データソースに届くことを確かめる `ensure_source_available` を足す。
- **変えないもの**: `ConnectorType`、`fetch`、`EnumerationSkip` の元からある項目の意味、エラー分類、中断、識別子の規則、リトライの分担。
- 変更した節: 3.1、3.2、3.3、5.3、10章、11.2、11.3。

本書で使う区分: 「確定」は 0000 の要件、「採用した案」は、プランの決定と本書で決めた細部で、ユーザーの包括指示(承認は不要)に基づくもの。個別の内容をユーザーが確認したものではない。

本書で足す ID: CI-K-18(確定)、CI-P-27〜31(採用した案)。

---

## 3.1 の改め(責務の分担)

| 責務 | 担当 |
| --- | --- |
| 1 つの対象を調べる(要求・走査、リンク・エントリの判定、範囲の絞り込み) | Connector |
| 対象の待ち行列、発見済み・処理済みの管理、取り出しの順の実行、処理量の計数、完了の判定、中断と再開 | `crawl`(crawl-state の 4章)(確定。CI-K-18) |
| 取り出しの順の指定、処理量の上限値の指定 | Connector(値を示すだけ) |

## 3.2 の改め(操作)

`Connector.enumerate()` と `EnumerationStream`・`Completed` を、次に置き換える(採用した案。CI-P-27)。

```python
class Connector(ABC):
    def open_enumeration(self, *, find_visited: FindVisited, resumed: bool) -> EnumerationSession
    def fetch(self, ref: DocumentRef, max_bytes: int) -> FetchedDocument      # 変えない
    def close(self) -> None                                                   # 変えない

FindVisited = Callable[[str], VisitedTarget | None]

class EnumerationSession(ABC):              # 1 つのジョブの列挙に 1 つ
    order: ExplorationOrder                 # OLDEST_FIRST(Web)/ NEWEST_FIRST(FS)
    max_counted_targets: int | None         # Web は max_pages、FS は None
    def start_targets(self) -> Sequence[str]
    def explore(self, target: str, *, is_retry: bool = False) -> Iterator[FoundTarget | DocumentRef | EnumerationSkip | TargetExplored]
    def ensure_source_available(self) -> None                   # 届かなければ ConnectorError
    def finish_exploration(self, *, truncated: bool) -> None    # 探索の終わり。既定は何もしない
    def close(self) -> None                 # 途中の explore も打ち切る。Connector は fetch に使い続けられる

class FoundTarget:     key: str             # 次に調べる対象
class VisitedTarget:   key: str; failure: str | None = None
class TargetExplored:                       # explore の最後に必ず 1 つ
    visited: tuple[VisitedTarget, ...] = ()
    counted: bool = False
    secret_url_excluded_count: int = 0
class DocumentRef:     external_id: str; locator: str; size_hint: int | None; display_name: str | None
class EnumerationSkip:                      # v0.4 の項目に is_retry を足す
    reason: EnumerationSkipReason; message: str; display_name: str
    consecutive_count: int                  # 1 以上。is_retry が真なら 0 以上
    is_retry: bool = False
```

| 項目 | 意味 |
| --- | --- |
| 対象のキー(`str`) | 1 つの実行の中で、対象を一意に表す。Web は正規化した URL、FS は `root` からの相対パス(`root` は空文字列)。プロセスをまたいで同じ対象を指すこと。ファイルディスクリプタ、inode、一覧の位置など、再起動で変わるものを使わない |
| `find_visited` | そのキーが「応答を見て処理済み」なら返す。`explore` の中からだけ呼ぶ。`ConnectorInterrupted` を送出することがあり、Connector は捕まえずに通す |
| `resumed` | 中断したクロールの続きなら真。始める前に確かめることがある Connector が使う(FS v0.8 の 3.3、Web v0.10 の 6.10)。確認は `open_enumeration` の中で終える。失敗は `ConnectorError`(`crawl` は起点の失敗と同じ扱いにする)、中断は `ConnectorInterrupted` |
| `TargetExplored.visited` | この探索で応答を見て処理済みにしたキー。対象自身を含めてよい。未発見のキーでもよい |
| `VisitedTarget.failure` | 応答を見てスキップと決めた理由。Connector だけが解釈する ASCII の文字列。後で `find_visited` が同じ値を返す |
| `counted` | 処理量の上限に数える |
| `secret_url_excluded_count` | この探索で新しく数えた件数(v0.4 の 3.3 の 8 を、列挙全体から対象ごとに変えたもの) |
| `explore` の `is_retry` | 前にスキップした対象の調べ直しなら真(crawl-state の 5.6)。その中の `EnumerationSkip` は `is_retry` を真にし、連続の件数を増やしも 0 に戻しもしない(`consecutive_count` は直前までの値)。データソースから正常に読めたら、通常どおり 0 に戻す |
| `ensure_source_available` | データソース全体に今も届くことを確かめる。FS は root を読めて空でないこと、Web は起点の要求が通常の列挙と同じ判定を通ること(本文は読まず、リンクもたどらない)。届かなければ `ConnectorError`。`crawl` は再開したクロールで呼ぶ。`explore` の結果を受け取っている途中にも呼ばれる |
| `finish_exploration` | `crawl` が探索を終えた(`truncated` は、上限で打ち切った)ときに 1 回呼ぶ。終わりのログに使う |

- `EnumerationSession` は、連続スキップの件数、リトライの残り、ログ用の件数を持つ。これらは保存せず、再開したら初期値から始まる。再開で調べ直すスキップは、成功した対象が抜けて失敗だけが並ぶので、件数に数えない。
- `ExplorationOrder` は、`crawl` が対象を取り出す順。Connector が自分で順序を管理しないことで、Web の幅優先と FS の深さ優先を同じ共通処理で扱う(採用した案。CI-P-28)。
- `locator` を文字列にする(採用した案。CI-P-29)。現在の Web・FS は、どちらも文字列を入れている(実装で確認した事実)。

## 3.3 の改め(列挙の契約)

1. **`explore` の終わり方**: 0 件以上の `FoundTarget`・`DocumentRef`・`EnumerationSkip` の後、`TargetExplored` を 1 つ返して終わる。または例外を送出する。`TargetExplored` なしで終わった探索は、終わったとみなさない。
2. **完全性**: `TargetExplored` を返してよいのは、その対象から見つかるものをすべて返したか、返せなかったものを `EnumerationSkip` で申告したとき。列挙の全体が完全かどうかは、`crawl` が全対象の確定から判断する。
3. **何度でも調べられる**: 同じ対象をもう一度 `explore` してよい。前回と同じものを返しても、`crawl` が重複を除く。
4. **例外**: 起点の失敗と続けられない失敗は `ConnectorError`(v0.7 の 2b の 5 のまま)。例外の後、そのセッションは使えない。
5. **発見済みの判定をしない**: 同じ `FoundTarget`・`DocumentRef` を何度返してもよい。1 回の `explore` の中の重複は、Connector で除いてもよい。
6. **逐次に返す**: 見つけたものを全件ためずに返す。
7. **呼び出し**: `open_enumeration` は 1 つのジョブで 1 回、最初の `explore`・`fetch` より前に呼ぶ。調べる対象が残っていなくても呼ぶ。`explore` は 1 つずつ。`fetch` は、`explore` の途中では呼ばれない。`ensure_source_available` は、`open_enumeration` の後ならいつでも呼ばれる。

v0.4 の 3.3 のうち 3・4・7 と、v0.5〜v0.7 の 2a・2b・10 は、「`next()` が返す」を「`explore` が返す」、「`Completed`」を「`crawl` が探索を終える」と読み替えて残す。2a の「上限で打ち切ったら申告する」は、`crawl` が `max_counted_targets` で判断するので、Connector の責務でなくなる。

**形の検査**: `documents` が、返された値を 1 件ずつ検査する。型の違い、空でない文字列であるべき値、`TargetExplored` の後の値、`TargetExplored` がないままの終わりは、`connector_internal_error`(source)。

## 5.3 への追記(衝突の検出)

- 重複と衝突の規則(規則を適用する前の `external_id` が同じなら重複、違えば衝突)は変えない。比べる相手を、メモリの集合から、保存した文書の記録に変える(crawl-state の 4.3)。再開の前に見つけた文書とも比べる。

---

## 10章 への追記(テスト観点)

| # | 観点 | 期待 |
| --- | --- | --- |
| 6・8・19(改め) | 終わり方と逐次性 | `explore` が、スキップの後も続きを返し、最後に `TargetExplored` を 1 つ返す。最初の 1 件を受け取る前に、全件をためない |
| 24(新規) | 再探索 | 別のセッションで同じ対象を `explore` しても、対象に変更がなければ同じ集合を返す(FS・Web) |
| 25(新規) | 中断 | `find_visited` が送出した `ConnectorInterrupted` が、変換されずに `explore` の外へ出る(Web。通信の途中を含む) |
| 26(新規) | キーと `locator` の往復 | JSON に直して戻した値で、`explore`・`fetch` ができる(FS は孤立サロゲートを含む名前) |
| 27(新規) | 再試行のスキップ | `is_retry` で調べた対象のスキップは `is_retry` が真で、連続の件数が変わらない(FS・Web) |
| 28(新規) | ソースの確認 | 届かないソースで `ensure_source_available` が `ConnectorError`(FS は空になった root、Web は起点の 4xx・5xx・範囲外への転送・robots の拒否)。Web は起点だけを要求する |

## 11.2 への追記(確定)

| ID | 内容 | 出典 |
| --- | --- | --- |
| CI-K-18 | 状態管理・永続化・再開の処理を共通にし、URL の正規化・リンク抽出・ディレクトリの走査は各 Connector が担当する。Web の待ち行列の仕様を FS に押し付けない。Connector は保存先を知らない | 0000 の要件 1・2 |

## 11.3 への追記(採用した案)

| ID | 内容 | 本書 | 代わりの案 |
| --- | --- | --- | --- |
| CI-P-27 | 1 つの対象を調べる `explore` を中心にした操作に置き換える | 3.2・3.3 | ストリームのまま、Connector にストアを渡す。書き込み順と確定の規則を、Connector ごとに実装することになる |
| CI-P-28 | 取り出しの順を、Connector が 2 つの値から示す | 3.2 | 優先度の数値を対象ごとに持つ。今の 2 つには要らない |
| CI-P-29 | `locator` を文字列にする | 3.2 | 任意の JSON にする。使う Connector がない |
| CI-P-30 | `resumed` を渡す | 3.2 | 渡さない。FS が、空になった `root` を「0 件」と区別できない |
| CI-P-31 | 再試行を `explore` の引数で伝え、ソース全体の確認を別の操作にする | 3.2 | `crawl` が Connector の件数を無視して数え直す。文書にならない正常な読み取りが `crawl` から見えず、数えられない |
