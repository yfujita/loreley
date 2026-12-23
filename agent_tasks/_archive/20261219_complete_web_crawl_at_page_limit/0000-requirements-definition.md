# 20261219_complete_web_crawl_at_page_limit

GitHub Issue: [#126 Web Connector: 上限に達したクロールは、上限まで取り込んで正常終了にする](https://github.com/yfujita/loreley/issues/126)

## 背景・目的

Web Connector は、上限に達するとクロール全体を失敗(`enumeration_failed`)にする。失敗したクロールでは、列挙できた文書も登録されないことがある。

リンクの多いサイトをトップページから登録した例では、`max_pages=100` で 20 ページを要求した時点で、見つけた URL が 1,000 件を超えて失敗した。18 件を列挙していたが、登録は 0 件だった。このようなサイトは、`max_pages` を上げても成功しない。

リンクの多いサイトでも、上限まで取り込んで正常に終了できるようにする。

## 要件

### 現状(As-Is)

Web Connector の列挙には URL の数の上限が 2 つあり、どちらに達してもジョブは `failed` になる。

| 上限 | 値 | 達したとき |
| --- | --- | --- |
| 要求する URL の数 | `max_pages`(設定。既定 10,000) | 列挙が失敗する。何も削除しない |
| 見つけた URL の数 | `max_pages` の 10 倍(固定) | 同上 |

2 つめの条件は、画面の説明と Crawler の README に書かれていない。

### あるべき姿(To-Be)

- 上限は、処理したページの数(`max_pages`)だけで判定する。見つけた URL の数は、上限として考慮しない。
- `max_pages` に達したら、そこで列挙を打ち切り、ジョブを `succeeded` にする。
- 打ち切るまでに列挙できた文書は、登録される。
- 上限に達したことが、ジョブの結果と Admin View で分かる。

### 具体的にやること

- 見つけた URL の数の上限(`max_pages` の 10 倍)を廃止する。
- `max_pages` に達した場合を、列挙の失敗ではなく完了として扱う。
- 上限に達したことをジョブの結果に記録し、Admin View に表示する。
- 画面の説明、UI 仕様、設計書、Crawler の README を、新しい動きに合わせる。

## 確定事項

- **上限の数え方**: 処理したページの数だけで数える。見つけた URL の数は、上限で考慮しない(2026-12-19 のユーザー回答)。
  - 処理したページの数は、今の `max_pages` の数え方(範囲内の URL の最初の要求ごとに 1)とする(2026-12-19 にユーザーが確認)。
- **リトライの合計**: 列挙中のリトライの合計の超過は、今までどおり失敗とする(2026-12-19 にユーザーが確認)。
- **削除**: 上限に達した回も、通常の成功と同じように削除を行う(Issue #126)。
  - サイトに残っている文書でも、上限の外に出たまま期限(TTL)を過ぎれば削除される。これは許容する。
  - Web Connector 設計の CW-U-15(打ち切りは失敗にする)は、この決定に合わせて改める。
  - 大量削除を止める安全装置(削除の割合のしきい値と最小件数)は、今までどおり働く。
- **対象**: Web Connector だけとする。FS Connector の動きは変えない(Issue #126)。

## 対象範囲

- `apps/crawler`: Web Connector の列挙。上限に達したことをジョブに記録するための、Connector 共通インタフェースとジョブ記録の変更。
- `apps/web`: Admin View の、ジョブ結果の表示と、`max_pages` の説明文。
- `apps/api`: 上限に達した記録を Admin API が返すために変更が必要な場合に限る。
- `tests/integration`: 上限に達した場合の結合テスト。
- `docs/v0.x`: 関連するシステム設計書と UI デザイン仕様。必要な場合はプロダクト設計。
- `apps/crawler/README.md`

## スコープ外

- FS Connector の動きの変更。
- 上限以外の失敗の扱いの変更。接続の失敗、タイムアウト、429・5xx、列挙中のリトライの合計の超過などは、今までどおり失敗とし、何も削除しない。
- `max_pages` の既定値と指定できる範囲の変更。
- 形の規則(URL の長さ、パスのセグメント数、同じセグメントの繰り返し)の変更。
- 上限の外の文書を削除から守る仕組みの追加。

## 制約・前提条件

- Indexer への終了通知と、Indexer の削除判断は、変えなくて済む見込み。変更が必要と分かった場合は、ユーザーに確認する。
- `max_pages` に達した場合のほかは、列挙が不完全なクロールを正常終了にしない。
- Connector 共通インタフェースの「`Completed` は取りこぼしなく返したときだけ」という契約(interface 3.3 の 2)と、今回の変更は矛盾する。契約の改め方を設計で示し、ユーザーの承認を得る。
- 見つけた URL の数の上限は、メモリを使い切らないために置かれていた(Web Connector 設計 6.5)。廃止した後のメモリの扱いを設計で示す。見つけた URL の数を、ジョブの失敗や打ち切りの条件にはしない。
- 実装前に、設計と作業プランについてユーザーの承認を得る。

## 完了条件

- [ ] 見つけた URL が `max_pages` の 10 倍を超えるサイトでも、クロールが失敗しない。
- [ ] `max_pages` に達したクロールが `succeeded` になり、列挙できた文書が検索できる。
- [ ] `max_pages` に達した回も、通常の成功と同じように削除が行われ、安全装置が働く。
- [ ] 上限に達したことが、ジョブの結果と Admin View で分かる。
- [ ] 上限に達していないクロールでは、上限の表示が出ない。
- [ ] `max_pages` 以外の失敗の扱いが変わっていない。
- [ ] FS Connector の動きが変わっていない。
- [ ] 画面の説明、UI 仕様、設計書、Crawler の README が、新しい動きと一致している。
- [ ] 追加・変更した単体テストと結合テスト、および既存のテストが成功している。

## 成果物

- Web Connector、Crawler、Admin View のソースコードの変更。
- 単体テストと結合テスト。
- 更新した設計書、UI デザイン仕様、README。

## 補足・参考情報

- この要件定義は、ユーザーの依頼を受けて、agent が Issue #126 と 2026-12-19 のユーザー回答をもとに記載した。

### 関連する実装

- `apps/crawler/src/loreley_crawler/connectors/web/enumeration.py`(2 つの上限の判定)
- `apps/crawler/src/loreley_crawler/connectors/web/classify.py`(上限超過のエラー)
- `apps/crawler/src/loreley_crawler/connectors/interface/models.py`(`Completed`)
- `apps/crawler/src/loreley_crawler/crawl/run.py`(`Completed` の付帯情報を `warnings` に記録する)
- `apps/web/src/admin/features/jobs/catalogs/warningCatalog.ts`(警告の表示)
- `apps/web/src/admin/features/sources/form/connectors/web.ts`(`max_pages` の説明文)

### 関連する設計書(版番号が最大のものを参照する)

- `docs/v0.x/system-design/crawler/connector/connector-web-v0.X.md`(6.5、CW-P-20、CW-U-15。v0.5 は v0.4 への追補なので、2 つを組で読む)
- `docs/v0.x/system-design/crawler/connector/connector-interface-v0.X.md`(3.3)
- `docs/v0.x/system-design/crawler/crawler-architecture-v0.X.md`(ジョブ記録の `warnings`)
- `docs/v0.x/ui-design/admin/sources-v0.X.md`(`max_pages` の説明文)
