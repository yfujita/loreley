# PR・CI の確認とタスクレビュー

- 日付: 2026-12-17
- PR: https://github.com/yfujita/loreley/pull/120(ブランチ `feature/search-view-delivery`、コミット `99738bd`)

## 実施した作業

- コミット・push・PR #120 の作成(`0000` のユーザーの変更もタスクのディレクトリとして含めた)。
- PR の CI: `ci-result` を含む全ジョブが成功。`web`・`openapi`・`e2e`(4 シャード)・`e2e-report`・`it (api)`・`it (crawler)`・`it (indexer)`・`admin-real-backend` が pass。`python`・`ci-scripts` は想定どおり skipping。`it (api)` と `admin-real-backend` の成功で、新しい Dockerfile での `web` のビルド、`/admin/` の healthy、EP-13 の `web` の normal が CI で確かめられた。
- `task-reviewer` によるタスク全体のレビュー: **Critical・Important なし(完了可)**。完了条件 4 項目とスコープ外(HO-95・ヘルスチェック・アクセスログ・画面の変更に触れていない)の充足を確認した。Suggestion 3 件:
  1. `it (api)` をローカルで実行しなかった理由が弱い: プランは「ポートが空いていれば実行」だった。**ローカルでは省略し、CI の `it (api)`(pass)で確認した**(完了報告にも明記する)。
  2. PR 番号が設計書に入っていない: A v0.9・E v0.7・SFE v0.2 は「配信のタスク `20261208_implement_search_view_4_delivery`」としか書いていない。PR 番号はマージ後の設計書の更新の PR に回す(下の未解決事項)。
  3. 直さなかった古い記述の置き場所: STATUS.md の未解決事項に転記した。

## 判断・設計上の理由

- Suggestion 1・2・3 は、記録の追記だけで足りるとレビュアーも判断した。コードの変更はしていない。
- 設計書に PR 番号を足す変更は、新しい push と CI の再実行を伴うわりに価値が小さいので、本 PR では行わない。

## 未対応事項

- 設計書に PR #120 を書いていない(マージ後に、設計書を更新する別の変更で足す)。
- 直さなかった古い記述(本タスクの範囲外):
  - SFE v0.1 の「#99 が先」(3.4・16 章・申送-F-2・SFE-P-26)と、`search-api-architecture-v0.2.md` の #99 前提(HO-93 が正本。各文書の次の改版で直す)
  - E v0.7 に、土台(ST-3〜8)の実施が本文に反映されていない(「実装は前提タスク ST-n」のまま)
  - ルート `README.md` のサービス構成の表で `api` の役割に Search API がない
  - `apps/web/README.md` の 1 行目付近が Admin 中心の書き方のまま
- PR のマージはユーザーが行う。
