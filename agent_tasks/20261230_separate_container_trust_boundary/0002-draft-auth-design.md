# 0002 設計書 v0.3 の起草

- system-designer が `docs/v0.x/system-design/auth/auth-design-v0.3.md`(追補、D39〜D48)を起草。
- **プランへの追加(メイン判断)**: `/api/chat/` の `proxy_hide_header` に `Clear-Site-Data`・`Refresh` を足す(侵害された chat によるログアウト・別サイトへの遷移を防ぐ。画面は両ヘッダーを使わない)。
- 指摘の扱い: AU-10 が 503 のとき Host・Origin 検査より先に 503 になる点は許容。再検討条件の「外部入力を直接受けるサービス」は「利用者の要求を直接受けるサービス」に直す(Crawler と区別するため)。`apps/mcp` の `bearer.py` のコメントも直す。
- 次: document-reviewer のレビュー
