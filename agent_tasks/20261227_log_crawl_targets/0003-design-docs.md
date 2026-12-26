# フェーズ1: 設計書の追補

## 実施した作業
- ブランチ feature/log-crawl-targets を作成(開始コミット e6ec6dee31aadad84167d32d6dad264bf01e2e5e)。
- system-designer が追補 4 文書を起草。document-reviewer がレビュー(Important 5 → 修正 → 再レビューで Important 1 → メインで修正 → 解消を確認)。

## 変更したファイル(docs/v0.x/system-design/crawler/、すべて新規・未コミット)
- connector/connector-interface-v0.6.md
- connector/connector-file-system-v0.5.md
- connector/connector-web-v0.7.md
- crawler-module-structure-v0.10.md

## 判断
- 失敗時の `crawl ended` の水準は INFO のまま(プラン外の変更をしない)。LOG_LEVEL=WARNING では出ないことを設計・README の記載事項に明記。
- 指摘を受け、executor.py・run.py の失敗ログにも ContextLogger を使う(プラン D1 の範囲拡大)。

## 未承認の案(実装前にユーザー確認)
- CM-P-45: (a) executor.py・run.py で ContextLogger を使う (b) ContextLogger の作りと書き方の制限 (c) README の「最後の INFO」は手がかりで確定ではないと説明 (d) crawl ended は INFO のまま
- CFS-P-35: 列挙失敗の path は走査中のディレクトリ。detail は enumeration_incomplete と connector_internal_error のときだけ
- CW-P-87: Web の列挙失敗 WARN に url= を出す。想定外の例外は型名・errno 名だけ。終了の INFO より先に出す

## 次にやること
ユーザー確認後、設計書の区分を更新し、フェーズ2(実装)へ。範囲外の提案: compose にコンテナログの大きさ上限がない(module v0.10 の 7.7)。
