# 0009 フェーズ 6: ST-8 の確認とローカルでの総合検証

- 日付: 2026-12-12
- 担当: メインエージェント
- プラン: `0002-work-plan.md` のフェーズ 6

## 実施した作業

### ST-8: `ci.yml`・`ci_changes.py` の確認(変更なし)

- `apps/web/**` の変更(`apps/web/.*\.md` と `apps/web/tests/real-backend/.*` を除く)は `web`・`openapi`・`e2e`・`it (api)`・`admin-real-backend` を動かす(`ci_changes.py` の `apps/web/.*` の規則)。本タスクの変更はこれに当たる。`.github/` は変えていない。
- `web` ジョブは `npm run lint`・`format:check`・`build` を実行する。`build` が Admin の後に Search も作るので、Search のビルドも CI で検出される(`timeout-minutes: 20`、基準 2 分 34 秒)。
- `openapi` ジョブは `npm run gen:api:check`(Search の生成物の検査を含む。ルート README の「CI」の表は 0005 で更新済み)。
- `e2e` ジョブは `npx playwright test --shard=N/4`。プロジェクトが 2 つになり、シャード分割には Admin と Search の spec が一緒に入る。各シャードが 2 つの開発サーバーを起動する(`timeout-minutes: 30`、基準の最長は shard 3 の 9 分 20 秒)。実測は PR の CI(フェーズ 9)。
- `admin-real-backend`(スモーク)は `tests/real-backend/playwright.config.ts` を使い(`scripts/run-admin-real-backend-test.sh`)、`playwright.config.ts` の `webServer` 配列の変更の影響を受けない。ただし `apps/web/Dockerfile` の `COPY` の追加により、イメージのビルドで Search のビルドが走る(0007 のローカルの `docker build` で成功を確認済み)。
- 結論: **`ci.yml`・`ci_changes.py` の変更は要らない**。`timeout-minutes` の余裕はフェーズ 9 の CI の実測で判断する。

### ローカルでの総合検証

すべて `apps/web` で実行し、成功した。

| コマンド | 結果 |
| --- | --- |
| `npm run gen:api:check` | 成功(Admin・Search) |
| `npm run typecheck` | 成功 |
| `npm run lint` | 成功 |
| `npm run format:check` | 成功 |
| `npx vitest run` | 195 ファイル・3432 件成功 |
| `npm run build` | 成功(`dist/`・`dist-search/`) |
| `npx playwright test tests/e2e/admin/ tests/e2e/infrastructure/ tests/e2e/search/` | 731 件成功(18.5 分。0008) |
| `docker build apps/web` | 成功(0007) |

受け入れ基準の 1〜6 を満たしている。

## 未対応事項・次にやること

- フェーズ 7(code-reviewer と test-reviewer のレビュー)。基準の SHA は `fa86322f9827754e859b6e690cd4ba281a91c3e1`
