# 作業プラン

ユーザー承認は不要の指示(0000)。変更が小さいため、planner を使わずメインエージェントが作成した。

## 判断(agent が決定)

1. 対象は**全サービス**: どのコンテナも標準出力のログに上限がなく、増え方は要求数などに比例する。Crawler だけでは残る。
2. 上限は**変更可能**にする: `.env` の `LOG_MAX_SIZE`・`LOG_MAX_FILE`。全サービス共通。サービス別の変数は要件にないので作らない。
3. `driver: json-file` を明示する(Issue の指定)。デーモン側の別のドライバより優先されるので、差し替え方法を README に書く。

## フェーズ

1. compose.yaml(拡張フィールド `x-logging` のアンカー)・`.env.example`
2. 実機確認(別プロジェクト名・別サブネット)
3. README(ルート、deploy/compose)
4. レビュー(code-reviewer。テストコードの追加はないので test-reviewer は省略。小規模のため task-reviewer は省略)
5. PR 作成と CI 確認
