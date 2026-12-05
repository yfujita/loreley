# 0007 PR-2 の code-reviewer(5-2)と指摘への対応

作成: 2026-12-06 / 工程: フェーズ 5-2。前の記録: 0006。比較基準 `81c4a62`、レビュー対象コミット `1cf3b20`。

## 1. 結果

総評「マージしてよい」。Critical・Important なし。確認できたこと: 62 行すべてが版の文字列だけの変更(機械検査を再現。不一致 0。`git diff --check` 問題なし)、参照先の節・見出し・ID は新版の全行で成り立つ(見出しの追加は B 7.2、C 3.8・5.11、A 9.2.12〜15、indexer arch 15.8、F 5.6、E 6.8・7.8 だけで、参照される節の番号はずれていない。indexer arch の 3〜5・9 章は v0.10 と v0.11 で完全に同じ。`apps/crawler/README.md` の ID 23 件は新版にすべてある)、直し漏れ 0、直さない行の理由は実物と一致。確認しなかった範囲: テスト・lint・CI、crawler の arch・api・module の全節の本文 diff(見出しと改訂履歴の「変更した節」で判断)、`.claude/agents/web-ui-designer.md:53`。

## 2. 指摘と対応

| 指摘 | 対応 |
| --- | --- |
| [Suggestion 1] 元から節が合わない行の扱いが揃っていない。`tests/integration/indexer/test_01_startup.py:10`(9.8)だけ v0.10 のまま。crawler の `test_30_ttl_deletion.py`(L12 の 9.8)や api の `test_30_queries.py:16`(AAA-U-1)は版を直しており、`tests/integration/indexer/README.md:129` は v0.11 を指すので、docstring だけ v0.10 になる。9 章は v0.10・v0.11 で完全同一、12 章は追記のみ | **直した**(`indexer-architecture-v0.10.md` → `v0.11.md`。1 行)。9.8 の誤りは範囲外のまま(版に依存しない)。**0003 の 3 章の「直さない」から外す**。これで直す行は **63 行・32 ファイル** |
| [Suggestion 2] `apps/crawler/README.md:248` 「`docker stop` の所要時間は未実施」は、arch v0.6 の 10 章(6.1 秒の実測)や同 README の L358 と食い違う(L358 は更新済み) | 範囲外の持ち越しに追加(L3 を直さない理由にはならないとの判断に同意) |
| [Nitpick 3] `apps/crawler/README.md:205・397`「CAPI-U-2 は未決」だが、CAPI-U-2 は api v0.4 の時点で解消済み(`crawler-api-v0.6.md:656`) | 範囲外の持ち越しに追加 |
| [Nitpick 4] `apps/api/README.md:5` の「追従改訂が済むまでは実装を正とする」自体が古い(D は v0.3・v0.4 で追従済み) | 範囲外の持ち越しに追加(Z-2 の判断は妥当) |

## 3. 検証(コミット後の再実行)

`ruff check` 通過、`pytest --collect-only` は indexer 40 件のまま。差分は版の文字列だけ(1 行)。

## 4. 範囲外の持ち越し(追加分。PR 本文にも書く)

`apps/crawler/README.md:248`(docker stop の所要時間)・`:205`・`:397`(CAPI-U-2)、`apps/api/README.md:5`。既出のもの: 0006 の 3 章。

## 5. 次

PR-2 作成 → `ci-result`(E2E・IT が動く)→ ユーザーがマージ → task-reviewer(8 章)。
