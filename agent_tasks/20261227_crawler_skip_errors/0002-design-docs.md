# 設計書の改訂

## 実施
- system-designer が新版を起草(connector-interface v0.7 / web v0.8 / file-system v0.6、crawler-architecture v0.9 / module-structure v0.11 / design-decisions v0.8、system-design v0.13、product-design v0.27、admin-api v0.8、ui-admin functions v0.7 / frontend v0.10)。
- web-ui-designer が ui-design/admin の jobs v0.5・sources v0.7 を作成。
- document-reviewer のレビュー: Critical 1(スキップした転送先への後続の転送が黙って捨てられ、連続件数が戻る)、Important 2(Web の資源不足、system-design 未追従)。修正して再レビューで解消を確認。残った直し漏れ(E-3、FS の「読める対象」の表現)はメインが修正。

## 主な判断(ユーザー未確認。推奨案を採用。PR に記載する)
- 名称: `EnumerationSkip` / 分類 `access_denied, unreachable, not_found, redirect_refused, robots_unavailable, connection_not_allowed, unparsable, other` / 警告 `enumeration_errors_skipped`。
- CA-P-84: 登録段階のスキップも含め `succeeded`。`partially_succeeded` は識別子エラーのみ。
- CA-P-82: 列挙の連続上限 20(既存設定を共用)。
- CW-P-94: Web の資源不足(名前解決スレッドの上限を含む)は列挙の失敗。
- CFS-P-41: FS の除外判定を種別判定より先にする。

## 実装への引き継ぎ
- UI: `WarningList.vue` に `overflow-wrap: anywhere`、sources の `webHelp.ts`・`web.ts` の説明文も改める。`apps/web/README.md` の「一部成功」。
- 申し送り: indexer-architecture の「スキップのみの partially_succeeded」の記述は未改訂。
