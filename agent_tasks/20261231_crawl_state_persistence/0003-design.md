# P2 設計書の起草(system-designer)

- 正本: `docs/v0.x/system-design/crawler/crawl-state-v0.1.md`、スキーマ `opensearch/schema/loreley-crawl-state-v0.1.md`
- 改訂: crawler(architecture v0.10・module-structure v0.12・api v0.8・design-decisions v0.9)、connector(interface v0.9・web v0.10・file-system v0.8)、admin-api v0.9、ui-admin(functions v0.8・frontend architecture v0.11)、system-design v0.16、product-design v0.30、UI 仕様(sources v0.9・jobs v0.6)

## プランから変えた点

- D3: `not_found` で未処理に戻すのは登録済みの文書だけ
- D5: 「完了」状態を持たず、202 の後に実行の記録を消す
- D7: ハッシュにするのは `connector_config` だけ
- D11: 再開できない終わり方に `count_mismatch` を追加
- D16: 親の確定はまとめて行う(20 対象・500 件・5 秒)
- D17: 登録順の取り出しは Web だけ。FS は深さ優先を保つ
- D20: 掃除は起動時・ロック解放後・ソース削除時
- 追加: FS の再開時に root が空なら失敗(CFS-P-46)

## 次

P3 設計レビュー(document-reviewer、実施中)。
