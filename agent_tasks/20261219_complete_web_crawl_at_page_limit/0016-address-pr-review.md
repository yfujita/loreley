# PR #127 の外部レビューへの対応

日付: 2026-12-19

## 経緯

ユーザーが PR #127 のレビュー結果(95/100、Critical 0・Important 0・Suggestion 2)を渡し、「指摘が適切であれば対応して」と指示した。どちらも妥当と判断して対応した。

## 対応

| 指摘 | 対応 |
| --- | --- |
| S-1: 列挙の完了時に URL の保持を手放す | `WebEnumerationStream` が `Completed` に達したら frontier・discovered・processed を空にする。`release()` と共通の `_forget_urls()` にまとめた。列挙中のピークは変わらない |
| S-2: S4 の注意に、上限を下げたときの削除を足す | `max_pages` を保存値より下げたときにも S4 の警告を出し、箇条書きを 1 件足した(`isMaxPagesLowered`)。STATUS.md の「ユーザー判断待ち」だった項目は、これで解消 |
| 4 章の推奨: メモリの計測を別 Issue にする | https://github.com/yfujita/loreley/issues/128 を起票した |

指摘にはなく、agent の判断で直したもの(完了報告でユーザーに伝える):

- 警告の見出し: 「起点や範囲の変更は…」→「起点・範囲・上限の変更は…」(上限だけを下げた場合にも出るため)
- 「範囲を広げる場合は、新しい文書が追加されるだけです。」: 上限で打ち切って完了するようになり、範囲を広げると以前の文書が上限の外になって削除されうるので、正しくなくなっていた。その旨の文に直した

## 変更したファイル

- `apps/crawler/src/loreley_crawler/connectors/web/enumeration.py`、`apps/crawler/tests/connectors/web/test_enumeration.py`
- `apps/web/src/admin/features/sources/{components/SourceFormAlerts.vue, form/connectors/web.ts, form/connectors/registry.ts, pages/SourceEditPage.test.ts}`、`apps/web/tests/e2e/admin/sources/sourceWeb.spec.ts`
- `docs/v0.x/ui-design/admin/sources-v0.6.md`(2.5 を追加)、`system-design/crawler/connector/connector-web-v0.6.md`(6.7 に手放す時点)、`system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.9.md`(判定の追記。長い全文版のモジュール構成 v0.11 は版を増やさず、この追記を優先と書いた)

## 検証(メインエージェントが実行)

- Crawler: pytest 5806 passed・3 skipped、ruff check・format --check 成功。追加した解放のテストは、解放の処理を外すと失敗することを確かめた(外した変更は戻した)
- Web: vitest 236 files・4292 passed、lint・format:check・build 成功
- E2E: `admin/sources` で 132 件を実行し、追加した 1 件だけがテスト側の期待値の誤り(保存値は 50,000)で失敗した。直して `sourceWeb.spec.ts` の 16 件が成功
- 375px の警告の表示をスクリーンショットで確認した
- Crawler の結合テストは再実行していない(CI で確認する)

## レビュー

`code-reviewer`: Critical・Important なし。nit 3 件はどれも直していない。

- 見出しと「範囲を広げる場合」の文はユーザー承認がない → 完了報告で伝える
- 上限を大きく下げたときの削除の割合のしきい値に触れていない → 直前の項目に説明があり、今の文は誤りではないので足さない
- 単体テストが内部の属性を見る → 外から観測できないため許容(テストにコメントあり)

`web-ui-reviewer` は省略した。追加は既存の警告の 1 項目と出す条件だけで、部品・配置は変わらず、E2E とスクリーンショットで確認したため。
