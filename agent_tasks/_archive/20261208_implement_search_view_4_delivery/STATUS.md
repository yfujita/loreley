# タスク状態

## 基本情報

- 状態: done
- 現在工程: 完了(PR #120 のマージ待ち)
- 最終更新: 2026-12-17
- 最新作業記録: `0007-pr-review-feedback.md`(PR・CI とタスクレビューは `0006`、フェーズ 4・5 とレビューは `0005`、フェーズ 3 は `0004`、フェーズ 1・2 は `0003`、プラン `0002`、要件確認 `0001`)

## 現在の状況

- ブランチ `feature/search-view-delivery`(基準 `250c971`)。PR https://github.com/yfujita/loreley/pull/120。`0006` の時点の `ci-result` は成功(`web`・`openapi`・`e2e`・`it` 3 種・`admin-real-backend` を含む全ジョブ pass)。
- 外部レビュー(Suggestion 2 件)に対応(`0007`): `/search?q=…` の 301 でクエリを引き継ぐ(`$is_args$args`)。README の確認 5 でステータスも確かめる。CI は再実行中のため、結果を確認する。
- 実装: `web` が Search View を `/search/` で配信し、`/` は 302 で `/search/`(ST-1・ST-2)。配信の完了条件 6 項目を、ビルドした `web` のイメージ単体で確認した(`0003`)。compose で検索・プレビュー・`/admin/` も確認した(`0004`)。
- 確認の手段は手動の手順(`apps/web/README.md` の「配信の確認(手動)」。ユーザー判断 Q1)。CI の設定は変えていない。
- レビュー: code-reviewer(Critical・Important なし)、document-reviewer(Important 1 件を修正)、task-reviewer(Critical・Important なし。完了可)。
- ローカルでは `it (api)`・build・test・モック E2E を省略し、PR の CI で確認した(理由は `0005`・`0006`)。

## 次のアクション

1. ユーザーが PR #120 をマージする

## 未解決事項

- 設計書(A v0.9・E v0.7・SFE v0.2)に PR #120 の番号を書いていない(マージ後に、設計書を更新する別の変更で足す)
- 直さなかった古い記述(本タスクの範囲外。詳細は `0006`):
  - SFE v0.1 と `search-api-architecture-v0.2.md` の #99 前提(HO-93 が正本)
  - E v0.7 に土台(ST-3〜8)の実施が反映されていない
  - ルート `README.md` のサービス構成の表で `api` に Search API がない
  - `apps/web/README.md` の 1 行目付近が Admin 中心の書き方のまま
- `0000-requirements-definition.md`(ユーザーの文書)に、#99 を前提とする古い記述(前タスクの行・スコープ外・完了条件の周辺)が残る

## ユーザー判断待ち

- なし(PR のマージのみ)
