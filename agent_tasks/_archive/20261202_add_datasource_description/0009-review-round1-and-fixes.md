# 0009 レビュー 1 巡目と対応(code / test / document)

作成日: 2026-12-02

比較基準: `1c1dccc`。web-ui-reviewer は未実施(0010 以降)。

## code-reviewer: Critical・Important なし

- Nitpick 1: 前後の空白の範囲が Python の `strip()`(U+001C〜001F・U+0085 も除く)と JS の `trim()`(U+FEFF を除く)でわずかに違う → **対応しない**。画面が trim 済みを送るため U+FEFF は一致し、差が出るのは先頭・末尾に U+001C〜1F・U+0085 があるときだけで、画面の検証が厳しくなる方向。逆向きのすり抜けはなく、起きてもサーバーの 400 `range` が欄に出る設計(0006 に記録済み)
- Nitpick 2: `toRequest.ts` の import の並び順 → **対応しない**。lint は通っており、直すと Web の品質ゲート(E2E 約 20 分)の再実行が必要になるため
- 重点観点(検証の分担・PUT 全置換、後方互換、strict マッピング、XSS、文字数の数え方、スコープ、sources-v0.2.md との対応)はすべて問題なし

## test-reviewer: Important 1 件・Suggestion 3 件・Nitpick 3 件

- **Important**: `apps/api/tests/admin/services/test_source_commands.py` の 1,000 文字ちょうどの受理テストのアサーションが弱い(`<= 1000` のみ)→ **対応済み**。`sent == description.strip()` と `len(sent) == 1000` に強化
- Suggestion 1: クロール開始で説明の型違いが `config_invalid` になることと、キー無しの旧レコードでクロールが開始できることを、クロール層で確認していない → **対応済み**。`apps/crawler/tests/crawl/test_start.py` に 2 件追加(`description=5` で `config_invalid`・`failure_detail` に "description" が含まれ値 `5` は含まれない / キー無しの旧レコードで `ReadyToFinish`・connector の `create` が呼ばれる)
- Suggestion 2: 孤立サロゲートを Admin API → 実 Crawler で通す結合テストがない → **見送り**(優先度低。単体で両側を個別確認済み。API 結合テストの所要が約 10 分で、追加の再実行コストに見合わない)
- Suggestion 3: 旧文書を Crawler・EP-02 経路で読む結合テストがない → **見送り**(任意。単体で補完)
- Suggestion 4: `trim()` と `strip()` の差のテストがない → **見送り**(0006・本記録の code-reviewer Nitpick 1 に記録。サーバーの 400 が安全網)
- Nitpick(`hasattr` の確認、`updated_at` の `>` 比較、E2E の `dd` の位置指定)→ **対応しない**(いずれも実害が小さく、既存の流儀の範囲)

修正後の検証(メインエージェントが再実行): `apps/api` の該当テスト 29 passed・`ruff check` 通過。`apps/crawler` の `test_start.py` 30 passed、全体 3390 passed・3 skipped、`ruff check`・`ruff format --check` 通過。Important の再確認は test-reviewer に依頼する。

## document-reviewer: Critical なし・Important 3 件・Suggestion 5 件・Nitpick 3 件

Important(すべて対応済み):
1. モック v0.2 が「案・ユーザー承認待ち」のまま → 「承認済み(ユーザー回答 2026-12-02)」に修正
2. `sources-v0.2.md` に承認前の表記(2.5 見出し・「(案)」・§5 の未解決事項・§6 の自己矛盾)が残る → 修正。§5 に「状態」列を追加
3. `crawler-architecture-v0.5.md` が「実機で確認済み」と書いていた根拠記録の不足と、「500 になる」の過大な記述 → メインエージェントが Crawler 結合テスト 17 passed を再実行して 0008 に記録したうえで、確認した事実(旧定義の strict 索引が OpenSearch で 400 拒否/init 再実行で `description` が追加され 201 で通る)と、導出(Crawler が 500)を書き分けた。`apps/crawler/README.md` の結合テスト件数(13→17)も整合させた

Suggestion(対応済み): crawler-api v0.5 §3.3 の追記漏れ、改訂記録の「ID 体系」誤記(crawler-api・module-structure)、旧版を指す現行依存の記述(admin-api-v0.2 983 行目、frontend-architecture-v0.3 85 行目)、UC-20 の出典に 0005 を追加、SD §5.1 の新しい同一性の主張を削除。Nitpick のうち `sources-v0.2.md` 1.1 の未設定条件(空白だけ)を実装に合わせた

追加候補の判断(document-reviewer の判断に従う):
- `admin-view-v0.1.md`: 今回対応(同一 v0.1 内の更新。#39 の更新記録・10.1 の別表・AF-1・AF-2・S2〜S4 の参照)。※10.1 の見出し(「#37・#38 は…」)は未変更(軽微)
- `apps/api/README.md:35`: 今回対応(v0.2 に修正)
- `api-base-design-v0.1.md` の申し送り: 足さない(admin-view を今回対応したため)
- `crawler-design-decisions-v0.4.md`: **別タスク**(決定を持たない要約文書。参照先が architecture v0.4・crawler-api v0.4・module-structure v0.5 のまま)
- `apps/web/README.md:105`・`apps/web/eslint.config.js:3`・`apps/api/README.md:104`・`tests/integration/api/*.py` の docstring の旧版参照: **別タスク**(版の追従のみ。節番号は新版でも成り立つ)

## 未対応事項

- test-reviewer による Important の再確認、web-ui-reviewer(独立スタックを起動して実施)、task-reviewer
- 別タスクに回す設計書・参照の整理(上記)
