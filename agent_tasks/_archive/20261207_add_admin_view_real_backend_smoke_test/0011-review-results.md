# 0011 レビュー結果と対応方針

## 実施した作業の概要

code-reviewer と test-reviewer を並列で実施した(2026-12-08)。比較基準はコミット `cc7cd8a4` からの作業ツリーの差分(`agent_tasks/` を除く)。

- code-reviewer: Critical 0・Important 0・Suggestion 1・Nitpick 2。「修正後可(そのまま進めてもよい)」。後始末の安全性・誤接続ガード・ci_changes.py の規則の順序・ci-result の配線・公開範囲(127.0.0.1 のみ)に問題なし。
- test-reviewer: Critical 0・Important 1・Suggestion 4・Nitpick 1。8 件は 0001 の要件を満たす。変異確認 7 件中 6 件を検出、1 件(M2)を見逃し。作業ツリーは変異の前後で一致(diff のハッシュが同一)、コンテナ・ロック・プロセスの残りなし。

## 変異確認(test-reviewer)

| # | 変異 | 結果 |
| --- | --- | --- |
| M1 | `datetime.ts` の書式に `timeZone: 'Asia/Tokyo'` を固定 | テスト 8 が検出 |
| M2 | `statusMaps.ts` の succeeded のラベルを「一部成功」に | **テスト 3 が見逃し** |
| M3 | `documentRows.ts` で size の null を 0 に | テスト 5 が検出 |
| M4 | `responseShapes.ts` で EP-11 の行に数値の size を必須に | テスト 5 が検出(タブ件数の確認で) |
| M5 | `OpenSearchPage.vue` で非同期の未捕捉例外 | テスト 6(pageerror の fixture)が検出 |
| M6 | `serverErrors.ts` で 409 を識別子の欄に出さない | テスト 7(c) が検出 |
| M7 | `settingsView.ts` で S2 実行周期のタイムゾーンの補足を消す | テスト 2・8 が検出 |

## 指摘と対応方針

### test-reviewer

| 重要度 | 指摘 | 対応 |
| --- | --- | --- |
| Important | `crawl.spec.ts:50-51・69-71` が「成功」を部分一致で確かめ、「一部成功」も通る(M2 の見逃し) | **対応する**。状態表示を完全一致(または「一部」を除く一致)にする。S2 の直近ジョブのカードと見出しも同様。再確認で M2 を検出すること |
| Suggestion | テスト 3 で初期状態に「成功」を許す点(妥当)と、テスト名の「J2 の自動更新で」が保証されていない | **対応する**。最初に見えた状態を `test.info().annotations` に記録し、テスト名から「自動更新で」を外す(注入なしで経路を保証できないため) |
| Suggestion | `documents.spec.ts:76・115・149・181` の「想定外の応答」がないことの確認が描画前に評価される | **対応する**。行の件数・空状態の確認の後に移す |
| Suggestion | 抽出失敗行のサイズ・試行回数の期待値が同じ応答の値(`documents.spec.ts:86・113・121`) | **対応する**。準備用文書から独立した定数(サイズ `Buffer.byteLength` で 22、試行回数 1)を `seedDocuments.ts` に置く |
| Suggestion | CI の成果物のパスと Playwright の出力先の一致を確かめるテストがない | **対応する**。`test_ci_workflow.py` で `playwright.config.ts` の `outputDir`・`outputFolder` を読み、アップロードの path と照合する |
| Nitpick | `apiErrors.spec.ts:119` の 400 の後の 404 は、反映の遅れがあると意味が薄い | **対応する(コメント)**。補助的な確認であること(作られていないことは 400 の応答が示す)をコメントに書く。誤って失敗することはないので残す |

### code-reviewer

| 重要度 | 指摘 | 対応 |
| --- | --- | --- |
| Suggestion | `README.md:220` の CI 成果物を展開した後の HTML レポートのパスが実際の階層と違う見込み(upload-artifact は複数 path の共通の祖先=ワークスペース直下をルートにする) | **対応する**。`apps/web/playwright-report/real-backend/`(trace は `apps/web/test-results/real-backend/`)に直す。PR の CI の成果物で実際の階層を確かめる |
| Nitpick | ローカルでモック E2E を実行すると `test-results/real-backend/` も消えることが書かれていない | **対応する**。`apps/web/README.md` の「出力と trace の見方」に 1 行補う |
| Nitpick | 事前確認が Chromium のインストールを確かめない | **対応しない**。データを壊すことはなく、README の「前提」に `npx playwright install chromium` を書いてあるため。確かめる処理を足すほどの価値はない |

## 未対応事項・次にやること

- 上の「対応する」を code-implementer に依頼し、修正後に test-reviewer が再確認する(M2 を入れて crawl.spec.ts が失敗すること、修正後の 8 件が成功すること)。
