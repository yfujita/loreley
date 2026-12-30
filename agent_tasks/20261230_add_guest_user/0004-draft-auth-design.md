# F1 認証設計 v0.2 の起草

## 実施した作業

`system-designer` が `docs/v0.x/system-design/auth/auth-design-v0.2.md`(v0.1 への追補)を起草した。テスト・実機確認はしていない。

## 主な設計判断(すべて「案」。F3 で承認を得る)

- D23 guest は `_id` と `builtin` の印で識別、`password_hash` は固定値 `!`
- D24 公開の許可は別項目 `guest_public_allowed`。公開構成で有効保存したときだけ許可し、ローカルで保存すると取り消す
- D25 guest の作成が利用者索引への最初の書き込み(`_seq_no`=0)のときだけ有効で作る
- D26 無効で作る guest の閲覧範囲は「なし」
- D27 現構成の名前の Cookie か Bearer があれば空でも 401。別方式・別構成の Cookie 名は無視
- D28 `me` に `is_guest`、401 に `guest_available`。ログイン画面に「ログインせずに使う」
- D29 代理資格情報は `api` のメモリに1値、期限60分(残り30分まで再利用)、発行口は `web` が中継しない `/internal/`
- D30 `mcp` の回数制限は guest 全体で1枠
- D31 guest の Search API 応答に `X-Loreley-Guest` を付け、画面の持ち主と違えば破棄
- D32 ログアウト後は常に `/search/`(guest 無効なら nginx がログインへ)
- D33 ユーザー管理 API の `enabled` は現構成の実効値、`needs_public_approval` を追加。guest への仮パスワードは 409
- 8.4 同名の一般ユーザーがいれば起動時に警告し、手順で対処

## 残るリスク・実装時に確認すること

- ローカル構成で guest 有効だと DNS rebinding で閲覧範囲を読まれうる(アクセス元を制限しない回答の帰結。設計書 5.5)
- ループバック以外の URL のローカル構成: 検索は可、ログイン・ログアウトは 403、Chat は 421
- 利用者索引を失って作り直すと、ローカル構成では guest が有効・全データソースになる
- 要確認: 新しい索引の最初の書き込みの `_seq_no` が 0 か、`web` から発行口に届かないか、guest 共有枠の `rate_limited` の出方

## 次にやること

F2 画面設計。
