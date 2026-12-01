# 20261202_stabilize_admin_e2e

## 背景・目的

GitHub Issue #40。Admin View の E2E(Playwright・Chromium)は全件で 708 件・約 18 分かかり、全件実行の高負荷時にだけ起きる不安定の原因が未特定。E2E を安定させ、実行時間と保守性を改善する。

## 要件

### 現状(As-Is)

- `documentsFetching.spec.ts:453` が全件実行で 1 件失敗し、再実行では成功した(原因未特定)
- `jobs.spec.ts`・`sources.spec.ts`(各 2400 行超)、`documents.spec.ts`(1000 行超)が大きい
- 全件の実行時間が 17.6〜18.2 分台
- 見送ったテスト指摘が残っている

### あるべき姿(To-Be)

全件実行で再現性のある安定した結果が得られ、spec が適切な単位に分割され、実行時間が短縮されている。

### 具体的にやること

1. 不安定の原因調査(タイムアウト延長だけで解決扱いにしない)
2. 大きい spec の分割(`jobs.spec.ts`・`sources.spec.ts`・`documents.spec.ts`)
3. 実行時間の短縮
4. 見送ったテスト指摘の整理: 等価変異、`AppShell.test.ts` の実時間待ち、`fetchStub` の `unmatched` 自己検証、`queryClient.test.ts` の 20ms 実時間待ち、横スクロール判定がカード内でクリップされるはみ出しを検出できない件(`layout.ts`)

## 対象範囲

- Admin View の E2E(`web` 配下の Playwright テスト)と関連ユーティリティ、`AppShell.test.ts`・`queryClient.test.ts` など指摘のあったテスト

## スコープ外

- Admin View の機能変更
- E2E 対象ブラウザの追加(Chromium 以外)

## 制約・前提条件

- テストの網羅性を落とさない(分割・短縮でケースを削らない)
- 不安定の根本原因が特定できない場合は、その旨と調べた範囲を記録する(推測で解決扱いにしない)

## 完了条件

- [ ] `documentsFetching.spec.ts:453` の不安定の原因が特定・対処されている(または特定できなかった理由が記録されている)
- [ ] 大きい spec が分割され、テスト件数が分割前と一致している
- [ ] 全件の実行時間が短縮されている(目標値は要件確認で決める)
- [ ] 見送った指摘ごとに、対応したか見送りかが記録されている
- [ ] 全件を複数回実行して安定している

## 成果物

- 修正した E2E・テストコード、作業記録

## 補足・参考情報

- GitHub Issue #40
- 元の作業記録: `agent_tasks/_archive/20261127_implement_admin_view/` の 0022 6章・0024・0027・0028・0030 D-3
