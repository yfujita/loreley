# 0040 タスクレビュー(T1)と指摘への対応

日付: 2026-12-19
担当: task-reviewer・code-reviewer・test-reviewer・document-writer・document-reviewer、メインエージェント

## T1 の結果

Critical はなし。0000 の完了条件は、設計書と実装の整合(下の Important 1・3)を除いて満たしている。Important 3 件、Suggestion 3 件。

## Important への対応

### 1. UI 仕様と違う挙動に、承認の記録がなかった

先の「判断点は仕様通りで大丈夫」は、変更の注意の位置だけを聞いた質問への回答だった(`v-select` の件は含めていない)。3 点を改めて質問した。

| 質問 | ユーザーの回答(2026-12-19) |
|---|---|
| 種別の選択部品(仕様は `<select>`、実装は `v-select`) | 「v-select のまま(推奨)」 |
| 仕様にない 2 つの挙動(種別の切り替えでエラー表示と通知を消す。範囲の編集で起点の「範囲の外」のエラーを消す) | 「残して仕様に書く(推奨)」 |
| 読めない更新日の表示(仕様は「読み取れません」、実装は「なし」) | 「仕様を実装に合わせる(推奨)」 |

反映先: `ui-design/admin/sources-v0.5.md`・`documents-v0.4.md`。コードは変えていない。

### 2. PR-1 の終盤の修正が再レビューされていなかった

- code-reviewer(`7d8ac68..34bfa56` の本体): Critical・Important なし
- test-reviewer(`deb1787` と `34bfa56`): Critical・Important なし。Crawler の単体テストは 5776 件成功、3 件スキップ
- code-reviewer が、0034 の説明の誤りを 1 件指摘した。`;` を含むクエリのセッション ID がある URL へ**転送**される場合は、除外ではなく列挙が `Failed` になる(何も削除しない)。`apps/crawler/README.md` と追補 10.1 に書き足した

### 3. 設計書が実装に追従していなかった

- 追補 v0.5 の 16章: CI の行、Admin View のコードと UI デザイン仕様の行
- フロントエンドのモジュール構成 v0.11 を新規に作った
- UI 仕様は上の 2 版
- document-reviewer: Critical なし、Important 4 件(記述の誤り・未作成の 0040 への参照)と Suggestion・Nitpick。直した
- CI の実行範囲の確認(0027 P1-10 で求めた確認): PR-1 の変更 134 ファイルのうち `docs/`・`agent_tasks/` を除く 105 ファイルを `ci_changes.decide_from_paths` にかけた。python は indexer・crawler、結合テストは indexer・crawler・api、admin-real-backend が対象で、PR #123 の CI と一致した。規則の変更は不要

## 直さない指摘

| 指摘 | 理由 |
|---|---|
| `<base href>` が使えないページで相対リンクを捨てたことが、ログに出ない | 設計で受け入れた動き。追うには手がかりがないので、後で足す候補 |
| `<base href="https:foo">` を、ブラウザと違う扱いにする | まずない誤記。範囲外へは出ない |
| robots.txt の解決できない転送先の説明文が「同じオリジンの外」になる | 文言だけ |
| テストの固定の追加 3 件(`nofollow` だけの文書が取り直しで返る、noindex と大きさの上限の順、`http` の基準の `//host`) | 本体の不具合ではない。PR-2 の範囲を広げないので、後で足す候補 |
| 結合テストの中断のケースが、Crawler のリトライの初回の待ち(既定 1 秒)に依存する | 0033 の「残る限界」のとおり |

## 記録の補足(T1 の Suggestion)

- PR-1 の CI は、head `09d063a` で全ジョブ成功
- 結合テストの時間(CI。PR #124): crawler 約 5 分、api 約 9 分(上限 45 分)
- web-ui-reviewer は、ジョブの警告 `secret_urls_excluded` を実データで確認した。更新日の「なし」の画面表示は、応答を差し替えて確認した(実データでは Search API の null まで)
- V1a の Suggestion・Nitpick は、項目ごとの対応の可否を記録していない
- 追補 v0.5 の `34bfa56` に伴う改訂は、当時 document-reviewer の再確認をしていない
- `.claude/rules/e2e-testing.md` の Vitest 専用ファイルの列挙に `sourceFormValues.ts` がない(`.claude` は変えていない)
- 古い版のモジュール構成を指す参照が残る(`apps/web/README.md`・`apps/web/eslint.config.js` が F v0.9、architecture v0.8 が F v0.10)

## 完了報告で伝えること(残るリスクと申し送り)

- 1 ページの HTML(閉じていない `<b>` が 256 個以上、約 10 MB のテキストなど)で、列挙全体が `Failed` になる(0028)。検知できない打ち切りも残る
- ユーザーが受け入れた残るリスク: `host.docker.internal` 経由の接続、robots.txt で拒否された転送先の文書が期限で削除されうること
- `;` で区切ったセッション ID を持つ URL は取り込めない。転送で当たるとクロールが失敗する
- `\` を含む URL を API で登録すると、編集画面でそのまま保存できない可能性がある(未確認)
- 行の削除ボタンにも、追加ボタンと同じクリックの空振りが起きる可能性がある(未確認)
- 依存の版のずれ(Crawler は urllib3 2.8.1・lxml 6.2.1、Indexer・api は 2.8.0・6.1.3)。上げる場合は別 Issue
- I-49(登録されていない connector_type の PUT が 500)は別 Issue の候補
- 未確認: Linux の実機と arm64 での期限の動き、compose v2.3.3 での `enable_ipv6: false` の効果
- デプロイの順序: Indexer を先に、戻すときは Crawler を先に。既存の compose 環境は `docker compose down` が必要
- 起動時のネットワーク検査を環境変数で有効にする形は、メインエージェントが決めた(0032)
- 設計書は v0.4 と追補 v0.5 の 2 冊を組で読む。後で 1 冊にまとめるのを勧める
- 変更した既存テスト: PR-1 は `apps/indexer/tests/api/test_validation.py`、`apps/crawler/tests/` の依存ルール・`test_registry.py`・`fake_connector.py`・`main/test_assembly.py`・契約テストなど。PR-2 は `apps/web` の sources・documents・jobs のテストとフィクスチャ、`apps/api/tests/admin/routers/` の 2 件(追加)

## 次にやること

- PR #124 の CI の成功を確かめ、ユーザーがマージする
