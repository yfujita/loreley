# 0010 web-ui-reviewer によるレビュー

作成日: 2026-12-02

## 実施内容

メインエージェントが、専用プロジェクト名 `loreley-uireview` の compose スタック(`deploy/compose`。Nginx → 実 api → 実 crawler → 実 OpenSearch。検索対象は scratchpad の `uireview-docs`)を起動し、Admin API 経由でテスト用データソースを登録した。web-ui-reviewer が `http://127.0.0.1:8090/admin/` で S2・S3・S4 をレビューした。クロールの実行・削除・ジョブ操作はしていない。

テスト用データソース:
- `ui-with-desc`(複数行・空行・`<b>`・`<script>` を含む説明)
- `ui-no-desc`(未設定)
- `ui-long`('x' 1,000 文字)
- `ui-unreadable`(OpenSearch の保存値の `description` を数値 5 に直接書き換え。API は `description: null`・`unavailable.description=malformed`)
- reviewer が新規登録した `ui-review-a`

## 結果: Critical 0・Important 0・Suggestion 1

確認できたこと(375 / 768 / 1280px):
- S2: 「説明」行が種別と取得元のパスの間。改行・空行を保持。`<b>`・`<script>` は文字のまま表示され、`window.__xss` は undefined。未設定は補助色の「未設定」、読めないときは「—」+補足。1,000 文字の連続文字列でもはみ出さない
- S3: ラベル(必須印なし)・プレースホルダー・ヘルプ・カウンタが仕様どおり。Enter は改行で送信されない。1,001 文字で「(超過)」・エラー文・送信抑止・エラー要約へのフォーカス移動。貼り付けは切り捨てられない。空でも登録できる(API は null)
- S4: 既存の説明を表示・編集でき、前後空白は trim して保存、空にすると S2 で「未設定」。読めない説明は欄が空・説明だけの警告段落・欄の下の注意で、「(対象: …)」に説明を含まない(TTL・cron 式と併発する場合も仕様 2.5 のとおり)。サーバーエラー `range`/`type`/`format` は欄の下とエラー要約に出る。取得失敗はフォームを出さず再試行を出す
- コンソールエラー・失敗リクエストなし

## Suggestion(対応しない)

- 削除中の S4 で無効にした説明欄が、仕様 2.2・モックの「破線の枠」ではなく Vuetify 既定の薄い表示(opacity 0.38)になる。取得元のパスなど v0.1 からの他の無効欄も同じ見た目で、削除中の警告アラートも出るため実害は小さい。**対応しない**(フォーム全体の「削除中の無効」表現を揃える別課題。本タスクの受け入れに影響しない)。別タスクで扱う場合の候補として記録する

## 後始末

- `docker compose -p loreley-uireview down -v` でスタックを撤去。`loreley-uireview` のコンテナ・ボリューム・ネットワークは残っていない。Playwright のプロセスも残っていない。`opensearch-opensearch-1`(別スタック。3 週間前から Exited)には触れていない
- スクリーンショットは scratchpad の `ui-review/` に置かれ、リポジトリには残していない

## 未対応事項

- task-reviewer によるタスク全体のレビュー
- 別タスクに回すもの: 削除中の無効欄の見た目、`crawler-design-decisions` の新版、旧版を参照する README・eslint コメント・docstring、`docs/v0.x/test-results/` の結合テスト結果文書の更新(0009 参照)
