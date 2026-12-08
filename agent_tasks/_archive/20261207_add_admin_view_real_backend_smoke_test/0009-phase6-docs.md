# 0009 フェーズ 6: 文書

## 実施した作業の概要

document-writer が、実行方法と CI の変更を文書に反映した(2026-12-08)。記載はスクリプト・it-common.sh・compose・Playwright の設定・environment.ts・ci.yml・ci_changes.py・ci_result.py を読んで確かめている。実装との食い違いはなかった。

## 変更したファイル

- `apps/web/README.md`
  - 新しい節「実バックエンドのスモークテスト」(正本。「E2E の実行範囲」と「依存ルール」の間): 目的、前提、実行(全件・spec 名・`-g`・`--keep`・`--help`、終了コード、環境変数、所要時間の目安 約 2 分/初回ビルド込み約 3.5 分)、ポートと排他、誤接続ガード、出力と trace の見方、テストの方針と対象外、スキップ・抽出失敗・原本サイズ超過を作る仕組み、テスト一覧(8 件)
  - 「テスト」の Playwright の項に「`tests/e2e/` はモック E2E。`tests/real-backend/` は設定が別で `npm run test:e2e` に含まれない」
  - 「E2E の実行範囲」の表に `tests/real-backend/**` の行、ディレクトリ構成に `tests/real-backend/`
- ルート `README.md` の「CI」
  - 依存関係の表を `ci_changes.py` の `RULES` に合わせた(既存行への `admin-real-backend` の追加、新しい 3 行)
  - ジョブの表に `admin-real-backend`、「E2E の不安定さへの対処」にスモークの flaky は Step Summary に集計されない旨
  - 成果物の表「3 種類」→「4 種類」と `admin-real-backend-logs`(常に保存・14 日)
  - ローカルでの再現の表に `admin-real-backend`(`it` とは排他)
  - 所要時間の節は CI の実測がまだないため触らない
- `.claude/rules/e2e-testing.md`: 構成の節に `tests/real-backend/` はモック E2E とは別でこのルールの対象外、の 1 行

## 検証

- `apps/web` で `npm run format:check` 成功(README は prettier で整形)。
- ルート `README.md` は HEAD の時点から Prettier の対象外で、既存の文体に合わせて整形していない。

## 判断・設計上の理由

- 0003 I-3 に従い、`--keep` で残したスタックに Playwright を直接実行する手順は書かない。`--keep` は失敗後の調査用で、再実行はスクリプトから(先に後始末のコマンドで消す)と書いた。
- 要約未生成は「実データでは作れないので 0 件の表示だけを確かめる」にとどめた(理由の詳細は未確認のため書かない)。
- 0005 の申し送り(0003 S-1 の成果物の説明の修正)は README に反映済み: `results/` は Playwright の出力ログ、compose の診断情報はスクリプトの出力(`admin-real-backend.log`)に入る。

## 未対応事項・次にやること

- CI(Linux)でスキップを作れなかった場合は、README の「スキップ…を作る仕組み」を直す。
- PR 後、CI の所要時間の実測をルート README の「全件実行の所要時間」に追記する。成果物の中のパスの階層を CI の成果物で確かめ、必要ならルート README の表現を具体的にする。
- 次: フェーズ 7(全体の検証)。
