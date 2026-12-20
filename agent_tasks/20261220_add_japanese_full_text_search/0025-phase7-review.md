# 0025 フェーズ 7: コードレビューとテストレビュー

## コードレビュー(code-reviewer)

判定は「可」。Critical・Important なし。要件・設計書(3 段のクエリ、ハイライトの設定と読むキー、`q` の上限 100、スキーマ・Dockerfile・compose のイメージの分離、README)と一致した。OpenAPI は変わらない。

- Minor 1・Nitpick 2 は直した: 結合テスト README の「未確認」の行、`digest.py` の説明文、compose README の一文。
- 見送り: `SearchStage` の型を `Literal` にする案(任意)。
- 未確認: CI の compose が `build` と `image` の両方を書いた形を扱えるか(Schema U-9 (a))。フェーズ 8 の CI で確かめる。

## テストレビュー(test-reviewer)

「概ね十分」。変異 49 件のうち生き残りは 1 件(`highlight_query` の `match_none` → `match_all`。本番形の完全一致のテストを除いた場合のみ。完全一致を含めると落ちる)。期待値を変えた既存テスト(SIT-80・82・87・88・94)に、検証の弱体化はない。

- Important I-1: 段 1(kuromoji フレーズ、boost 8)だけの差を分離した結合テストがない → **SIT-128 を追加**した(`q=経費 精算`。前提を直接クエリで確かめたうえで順位とスコアを検査する)。実機で、段 1 を外すと順位が逆転する(40.4 > 14.1 が 14.1 > 13.5 になる)ことを確認した。
- Important I-2: `tests/integration/indexer/support.py` の E501 → **直した**。ただし CI の lint は `apps/*` だけが対象で、結合テストのディレクトリは対象外なので、CI は落ちなかった。
- S-1: JA-4(`_cat/plugins`)を SIT-125 に追加した。
- 見送り: S-2(SIT-122 の順位の厳密な検査。現状は余裕があり、スコアを記録している)、N-1・N-2。
- `tests/integration/indexer` の `ruff format --check` は、既存の `samples/README.md` の埋め込みコードで差分が出る(今回の変更ではない。CI の対象外)。

## 検証(最終)

| 内容 | 結果 |
| --- | --- |
| api の結合テスト全件(`LORELEY_IT_SEARCH_HEAVY=1`。実装担当の報告) | 200 件成功、6 件 skip(`test_86` の実測) |
| indexer・crawler の結合テスト、admin の実バックエンド E2E(0024) | 40・43・10 件成功 |
| 単体テスト(api 5193 件、web 4292 件) | 成功(0023) |

## 次にやること

フェーズ 8(PR と CI)。タスク記録(`agent_tasks/`)は、過去の PR(#127 など)と同じく、本 PR に含めず、マージ後の記録用の PR で入れる。その後フェーズ 9(task-reviewer)。
