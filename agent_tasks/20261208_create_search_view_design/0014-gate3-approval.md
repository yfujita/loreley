# 0014 ゲート 3 の承認(フロントエンド設計)

## 実施した作業

- フロントエンド設計書 `docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.1.md` のゲート 3 の判断事項を、推奨案つきでユーザーに確認した(2026-12-08)。すべて推奨どおり承認。

## 確認事項と回答

| ID | 論点 | 回答 | 対象 |
|---|---|---|---|
| VG3-1 | `shared/` の範囲 | 推奨どおり。HTTP の汎用処理(`fetchWithTimeout`・`validateResponseBody`・`toApiError` の汎用部・`findShapeProblem`)を `admin/api` から `shared/api` へ移す。Admin の公開口・振る舞いは変えない | SFE-P-9、FMOD-U-7 |
| VG3-2 | HO-91 の (2)(3) | 推奨どおり。`openapi-ts.config.ts` を配列に、`gen-api.sh`・`gen-api-check.sh` に追加、`openapi/search-v1.json` と生成コードをコミット。ci.yml・ci_changes.py は変えない | SFE-P-7、HO-91 |
| VG3-3 | Nginx の配信方針と前提タスクの分け方 | 推奨どおり。Admin と同じ型の location、HEALTHCHECK は `/admin/` のまま。前提タスクは「土台」(ST-3〜8。Search 実装タスクの最初のフェーズ)と「配信」(ST-1・2。Search 実装の後。Issue #99 が先) | SFE-P-4・5・26 |
| VG3-4 | テスト方針、反映点、案の一括 | 一括承認。テスト方針(SFE-P-21・22)、反映点 RF-1〜16、SFE-P-1〜26(タイムアウト 45 秒、通信断と Nginx の 502〜504 だけ 1 秒後に 1 回の自動再試行、前の結果を残すのは同じ条件内のページ移動だけ、空白の集合を API と揃える、クライアントのタイムアウトは 504 と同じ表示を含む) | SFE-P-1〜26、RF-1〜16 |

## 補足

- RF-12(`.claude/rules/e2e-testing.md`・README の E2E の範囲)は、設計書どおり前提タスク ST-7 で直す(このタスクでは変えない。Search の E2E がまだ存在しないため)。
- RF-15(DS)は変更なし。RF-16(SD' 8 章)は改訂せず A の HO-91 の状態と申し送りで足りるかを P4 で判断する。

## 次にやること

- system-designer: フロントエンド設計書の区分を確定に、機能設計書の RF-13(4.3 のタイムアウトの行、SF-U-3・4・5 の解消)
- P4: document-writer で E v0.7(RF-3〜8)・F v0.9(RF-9〜11)・UI 仕様(RF-14)を並列に、その後 A v0.9 への追記(RF-1・2・16、HO-94〜)
