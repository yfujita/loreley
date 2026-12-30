# F7 結合テスト・スモーク・文書

## 実施した作業

結合テスト(api・mcp・chat)とスモーク(`userGuest.spec.ts`)の追加、既存テストの見直し(未ログインのログイン要求は guest を無効にして確認)、README 類・`.env.example`・`CLAUDE_PROJECT.md` の更新。アプリのコードと設定は変更なし。

## 検証(実装担当の実行。直列、ポート 9203)

api 277 passed / 19 skipped(既定 skip)、mcp 43、chat 39、real-backend 15、indexer 40、crawler 48 passed。結合テストの ruff、`apps/web` の typecheck・lint・format:check 成功。

## 実 OpenSearch で確認できたこと

- 新規セットアップ直後の guest は `_seq_no` 1(作成0・有効化1)で有効・`all`
- `extend_mapping` で旧マッピングに項目が足され、guest は無効・範囲なしで作られる
- `web` 経由の12通りのパスは発行口にすべて届かず 404
- guest 共有枠: 続けて2人が質問すると `rate_limited` 0件。1人が `[stub:burst]` で使い切ると、同時の別の guest は `rate_limited` 1件で回答全体が `search_failed`

## 未対応・未確認

- README の同名ユーザー置き換え手順は通しで未実行
- TLS 終端プロキシを含む公開構成は実機未検証
- chat・mcp の結合テストの lint は CI で実行されない

## 次にやること

F8 レビュー。
