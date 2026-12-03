# 0017 PR #55 の外部レビュー指摘への対応

実施日: 2026-12-04 / 比較基準: コミット b4a9f53(PR #55 のブランチ feature/add-opensearch-request-tab)。この記録の変更は、b4a9f53 に対する追加コミットで PR に載せる。

## 1. 受けた指摘(ユーザーが貼り付けた外部レビュー。条件付き承認。Critical 0・Important 2・Suggestion 2)

ユーザーの依頼: 「内容を確認して、指摘が適切であれば対応して」。実コードで確認し、4 件すべて妥当と判断して対応した。

| 指摘 | 確認結果 | 対応 |
|---|---|---|
| I-1 要求・応答が MutationCache に残る | `useMutation` に `gcTime` 指定がなく、`variables`(パス・本文)と `data`(最大 1 MiB)が既定の 5 分間残る。設計 E 8 の「ページの生存期間」より長い | `sendOpensearchRequest.ts` に `gcTime: 0`。`useOpenSearchRequest.ts` の `finally` で結果・失敗を自前の状態に移したあと `mutation.reset()`。MutationCache が空であることのテストを追加(成功後・失敗後・実行中は 1 件・実行中に離脱して完了後に空) |
| I-2 EP-15 が既存 OpenSearch 読み取りと同じ枠(16)を使う | `CATEGORY_OPENSEARCH` を共有。任意の GET/HEAD で最大約 20 秒の占有がありうる。`probe` が別区分である前例 | `common/concurrency.py` に `CATEGORY_OPENSEARCH_REQUEST = "opensearch_request"`(上限 4。仮値、設定にしない)を追加し、EP-15 の GET・HEAD だけがこの区分で実行。既存 3 区分(16・4・8)は不変。テスト: サービスの区分(GET・HEAD)、区分の独立性(2 方向)、既定の上限 |
| S-1 実行中に入力を変更すると、変更前の入力へのサーバー 400 が現在のフォームに出る | `showFailure` が現在のフォームに設定していた | `models/requestForm.ts` の `keepUnchangedFieldErrors`: 送信時(raw の form の写し)から変わっていない項目のエラーだけを出す。本文のエラーは method か body が変わったら捨てる。`form` は常に出す。残らなければ要約もフォーカス移動もしない。新しい文言なし。テスト(a)〜(d) |
| S-2 JSON 整形の 8 MiB 上限を最後のトークンで超過できる | ループ先頭でしか判定していなかった | `responseBody.ts` の `reindent` で、ループの後にも `length > MAX_FORMATTED_LENGTH` なら null。境界のテスト |

## 2. 実施と検証

- API: code-implementer(新規)が実装。ruff 通過、pytest 3874 passed。実装を一時的に戻して(EP-15 を元の区分に、上限を変える、新区分を別の limiter に向ける)テストが落ちることを確認(3 件)。
- Web: code-implementer(Phase 5 の担当。報告は途中経過のまま届かなかったため、差分とテスト実行をメインエージェントが確認)。メインエージェントの再実行: `gen:api:check`・`typecheck`・`lint`・`format:check`・`build` exit 0、vitest 190 ファイル 3137 件成功、OpenSearch 関連の E2E 62 件成功。
- docs: document-writer が反映(C 3.8・8.1・8.4・12.1・12.3(新規 AAA-P-50)・12.4・12.6、B 7.2、D 2.2・4.5・5.10、A BAPI-U-6、E 5.8・6.8・7.8・8・12.3(新規 FARC-P-53・54)、F 3.4・3.9、UI 仕様 9 章)。新しい -K- は作っていない。
- code-reviewer(追加分):「マージ可」。Critical・Important なし。確認: `finally` の `reset()` で表示・二重送信防止・失敗後の再実行は変わらない、`gcTime: 0` で実行中の mutation が GC されて結果が失われることはない(TanStack Query v5 の `optionalRemove` は pending なら消さない)、`BlockingRunner(` の全生成箇所で新区分の欠落による ValueError は起きない(独自の区分で作る `test_blocking_isolation.py` は EP-15 を呼ばない)、スレッド数の合計 32 は anyio の既定 40 以内。
  - Suggestion 1(中継層のプール `_POOL_MAXSIZE = 16` の根拠が古く、C 8.4 も更新漏れ)→ 16 のまま変えず(使う分だけ接続が作られる)、`request_relay.py` のコメントと C 8.4 の文を「EP-15 の枠(上限 4)より大きいが変えない」に直した。
  - Suggestion 2(unmount のテストが離脱時の動きを確認していない)→ 「実行中に離脱し、そのあと完了」のテストに置き換えた。`gcTime: 0` を外すと 4 件、`reset()` を外すと 3 件が落ちることを確認し、元に戻したことを `cmp` で確認。
  - Nitpick(実行中に離脱すると完了まで `setTimeout(0)` が繰り返される。ライブラリの動き。害はほぼなし)→ 対応しない。

## 3. 判断・ユーザー未確認の点

- 新区分 `opensearch_request` と上限 4(AAA-P-50)、mutation を MutationCache に残さない(FARC-P-53)、実行中に書き換えた入力へのサーバー 400 の出し方(FARC-P-54)は、レビュー指摘を受けたメインエージェントの判断(案。ユーザー未確認)。設計書に明記。ゲート 3 で承認済みの既存 3 区分の上限は変えていない。
- 上限 4 は仮値(AAA-U-7 の実測の対象に追加)。

## 4. 最終検証の結果

メインエージェントが、最後のコード変更(unmount のテストの置き換え、`request_relay.py` のコメント)のあとに順番に実行(2026-12-04):

- apps/web: `gen:api:check`・`typecheck`・`lint`・`format:check`・`build`・`test` すべて exit 0、vitest 190 ファイル 3137 件成功
- apps/api: `ruff check`・`ruff format --check` exit 0、`pytest -q` 3874 passed(111.76 秒)
- 全 E2E(`npm run test:e2e`): 726 passed(18.2 分)
- 結合テスト(`scripts/run-api-integration-test.sh`): 40 passed(444.42 秒)
- 後始末: loreley-it のコンテナ 0・ボリューム 0・ロックと `data/` なし、vite・playwright・pytest のプロセスなし、ポート 15173 は空き

## 5. 未対応事項・次のアクション

- 追加コミットを PR #55 のブランチに push し、PR にレビュー対応を伝える(ユーザーへの報告)。
- 新区分の上限 4 の実測(AAA-U-7)と、ユーザー未確認の判断(AAA-P-50・FARC-P-53・54)の確認は、既存の Issue #53(ユーザー未確認のまま決めた仕様の見直し)に追記する。
