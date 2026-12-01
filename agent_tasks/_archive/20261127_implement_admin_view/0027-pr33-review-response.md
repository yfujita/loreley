# 0027 PR #33 レビュー対応(範囲外ページ補正の履歴・キャッシュ件数)

日付: 2026-12-01。対象: PR #33(フェーズ 10。`e922082`)への外部レビュー(条件付き承認。Critical 0・Important 2・Suggestion 1)。

## 指摘の確認と判断

| 指摘 | 確認 | 判断 |
|---|---|---|
| I-1 表示済みの表で件数が減ると、Vuetify の自動補正が `replace` を `push` に変える | **再現した**。先に E2E(J1・X1。60 件の 3 ページ目 → 40 件に更新)を書くと、2 件とも失敗(戻ると `page=3`)。初回表示の既存 E2E は、この経路を通っていなかった | 修正 |
| I-2 キャッシュの表示中(再取得中)・再取得の失敗(前回データあり)の件数でも補正する | 正しい(`isPlaceholderData` だけでは確定の判定にならない。`staleTime: 0` なので通常の経路)。0026 5 章では「稀」として見送っていたが、追加した機能の正確性に直結するため修正 | 修正 |
| S-3 補正の責務の分散 | 指摘どおり、I-1・I-2 を小さな修正で解決できれば足りる。大きな改修はしない | 対応しない |

## 変更

- `composables/useListParams.ts`: 反映待ちの条件が `replace` のとき(`pendingIsReplace`)、**同じ条件への `push` は何もしない**。順序によらず(Vuetify の通知が先でも後でも)履歴を積まない。違う条件への `push`(利用者の操作)は、従来どおり積む。
- `useJobsListPage.ts`・`useDocumentsPage.ts`: `settledItemsLength` の条件を `isSuccess && !isFetching && !isPlaceholderData && data あり` に。X1 はさらに、404(`shownData`)・行の変換失敗(`adaptedRows === null`)を除く。
- `useLastPageRedirect.ts`: 先頭のコメントを、順序依存から「`useListParams` が担保」に書き換え。
- テスト: E2E 2 本(`jobs.spec.ts`・`documents.spec.ts`。表示済みの 3 ページ目で更新 → 件数 40 → 2 ページ目へ置換、戻っても `page=3` に戻らない)、`useListParams.test.ts` +3、`useJobsListPage.test.ts` +2・`useDocumentsPage.test.ts` +2(キャッシュの再取得中・再取得の失敗)。

## 検証

- 修正前: 新しい E2E 2 本が失敗(再現)。修正後: 成功。
- 変異試験(すべて検出): `useListParams` のガードを外す(単体 1 件)、J1 の `isFetching` を外す(2 件)・`isSuccess` を外す(1 件)、X1 の `isFetching` を外す(2 件)。1 回目のガード外しは、prettier の整形で置換文字列が合わず**適用されていなかった**(検出されたように見えない結果だった)ため、整形後の文字列でやり直して検出を確認した。
- `typecheck`・`lint`・`format:check`: 成功。`vitest`: 183 ファイル・2873 件成功(+7)。
- `test:e2e`(Chromium): 705 件成功・1 件失敗(`documentsFetching.spec.ts:453`。更新ボタンのクリックが「要素が安定しない」で 60 秒の時間切れ)。単独で 6 回・`documents` 系 2 ファイル(75 件)でも成功。0022 6 章と同種の、全件実行の高負荷時の不安定と判断(原因は未特定。今回の変更とは経路が違う: 404 の error 状態で補正は動かない)。

## 見送り・申し送り

- S-3(責務の整理)は実施しない。
- ユーザー判断待ち(サイドバー外部リンクのアイコン位置・S2 の編集/クロール起動のアイコン)は、レビューの推奨(右側だけ・文字のみ)を参考にユーザーが決める。未決定。
- `RowActions` の ARIA の不揃い・ロック解放の実機成功経路・旧版ブラウザ: 従来どおり申し送り(0026 5 章)。
- 0026 5 章の「古いキャッシュの件数での置換」の見送りは、本作業で解消。
