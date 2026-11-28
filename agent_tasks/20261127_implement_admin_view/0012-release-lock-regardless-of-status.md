# 0012 `status=null` でもロックを解放できるようにする(ユーザー決定の反映)

作成日: 2026-11-29 / 工程: 実施(フェーズ 5 の追加変更。軽微)
ブランチ: `feature/implement-admin-view-sources` / 前提: 0011(フェーズ 5)

## 1. ユーザーの決定(2026-11-29)

0011 の 6 章 9(ユーザー確認事項)に対し、**S2 で「ロックを解放…」を出す**(`status=null` でも出す)。0011 の 6 章 9 の「出さない」は本記録で置き換える(0011 は書き換えない)。

## 2. 変更

- `src/admin/features/sources/sourceActions.ts`: `canReleaseLock(view)` から `status` 引数を外し、ロック状態が解放可能(`release-lock` を含む)かだけで判定する。データソースの `status` には依存しない(`status=null`・削除中でも止まったロックの復旧口を残す。EP-08 は設定がなくても解放できる)。
- `src/admin/features/sources/pages/SourceDetailPage.vue`: 呼び出しを追従。
- テスト: `sourceActions.test.ts`(`status=null` を出さないテストを削除し、status に依存しないことのテストに置換)。E2E `sources.spec.ts` の `status=null` のテストを「編集・起動・削除は出さない / 止まったロックの『ロックを解放…』は出す(押すと `dlg-lock-release` が開く)」に変更。

## 3. 検証(メインエージェント。`apps/web`)

`gen:api:check`・`typecheck`・`lint`・`format:check`・`build` 成功。`npm run test` 128 ファイル・2060 件成功(0011 の 2061 件から 1 件減)。`npm run test:e2e` 222 件成功。5173・15173 は空き。レビュー(code・test)は、変更が 1 関数の条件除去とテストの置換のみで、ユーザーの決定どおりの変更のため省略した。

## 4. 未対応事項・次のアクション

- 0011 の 8 章のとおり(フェーズ 6 の開始前に、失敗時の invalidate と S4 の編集用クエリの扱いを決める)。
- 設計書追従の申し送り: S2 の `status=null` でも「ロックを解放…」を出す(F・sources 画面仕様に明記がなかった点)。
- ユーザーの指示により push・PR を作成する(base は `main`)。
