# 0003 フェーズ 0: 準備と基準値の測定

- 日付: 2026-12-12
- 担当: メインエージェント
- プラン: `0002-work-plan.md` のフェーズ 0(ユーザーが 2026-12-12 に承認)

## 実施した作業

- 作業ブランチ `feature/search-view-foundation` を作成した。
- **比較基準(基準の SHA)**: `fa86322f9827754e859b6e690cd4ba281a91c3e1`(`main` の先端)。以降のすべてのレビューの基準にする。
- ポート 5173・5174・15173・15174 は空いていた(`lsof`)。

### `npm ci` について

ローカルの Node が `v25.2.1` で、`package.json` の `engines`(`^22.22.2 || ^24.15.0 || >=26`)と `.npmrc` の `engine-strict=true` により `npm ci` が `EBADENGINE` で失敗した。代わりに、既存の `node_modules` がロックファイルと一致することを `npm ls --depth=0`(終了コード 0)で確かめ、そのまま使う。CI は `apps/web/.nvmrc`(24.15.0)、Docker のビルドはイメージの Node を使うので影響しない。本タスクは依存を追加しない(プランの前提)。

## 基準値

| 項目 | 値 | 用途 |
| --- | --- | --- |
| ローカル `time npm run build`(typecheck + Admin) | 41.5 秒(vite build 部分 11.4 秒) | SFE-U-9 の比較元 |
| ローカル `npx playwright test --list` | 729 件・35 ファイル(すべて `chromium`) | フェーズ 5 の件数の比較元 |
| ローカル `time npx playwright test tests/e2e/admin/ tests/e2e/infrastructure/` | 729 passed、19.4 分 | SFE-U-5 のローカルの比較元 |
| CI の `e2e` シャード(run 48603191460、`main`、2026-12-10) | shard 1: 4 分 23 秒 / shard 2: 5 分 37 秒 / shard 3: 9 分 20 秒 / shard 4: 4 分 53 秒(`timeout-minutes` 30) | SFE-U-5 の CI の比較元 |
| CI の `web` ジョブ(同上) | 2 分 34 秒(`timeout-minutes` 20) | SFE-U-9 の CI の比較元 |

直近の `main` の run(48799302680、`fa86322`)は文書だけの変更で `e2e`・`web` がスキップされていたため、それらが動いた直近の run(48603191460)を使った。

## 未対応事項・次にやること

- フェーズ 1(ST-5 `shared/` の見直し)を `code-implementer` で実施する。
