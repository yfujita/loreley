# PR #120 の外部レビュー指摘への対応

- 日付: 2026-12-17
- PR: https://github.com/yfujita/loreley/pull/120(ブランチ `feature/search-view-delivery`)
- 入力: ユーザーが貼ったレビュー結果(Critical 0・Important 0・Suggestion 2。マージ可の評価)

## 判断

- **S-1(`/search?q=…` の 301 でクエリを保持する)→ 対応した**。`0002` の 2 章・`0005` では「`/admin` と同じ型」「画面が作る URL は常に `/search/?…`」として落とす判断だった。再検討して変えた理由は次のとおり。
  - Search View ではクエリ自体が利用者向けの意味を持つ(検索条件の復元。SFE 3.4)。外部のリンクや手入力の `/search?q=…` が検索条件を失うのは不自然。
  - 変更は `return 301 /search/$is_args$args;` の 1 行で、コストがほぼない。
  - `$args` は未デコードの生の文字列なので、`%0d%0a` は `Location` にエンコードされたまま出る(改行の注入にならない)。`$uri` は使っていない。
  - `/admin` は変えない(範囲外。Admin はクエリに意味がない)。
- **S-2(クエリ付き URL の確認でステータスを直接確かめる)→ 対応した**。README の確認 5 に、`h "$B/search/?…" | head -1`(200 であること)を足し、本文の比較(同じ HTML)と分けた。両方が同じエラーを返しても比較が通る穴をふさぐ。

## 変更したファイル

- `apps/web/nginx/default.conf`: `= /search` を `return 301 /search/$is_args$args;` に。コメントを書き直した。
- `apps/web/README.md`: 確認 5 のステータスの確認を追加。補足の挙動の `/search?q=…` の行を「引き継ぐ」に。
- `docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.2.md`(16 章の配信の実施): 「クエリは落ちる」を「引き継ぐ(PR #120 のレビュー指摘で初版から変えた)」に。
- `docs/v0.x/system-design/api/api-base-design-v0.9.md`(HO-97 の結果の補足): 同上。
- 過去の作業記録(`0002`・`0003`・`0005`)は書き換えない(当時の判断の記録。本ファイルが後の変更)。

## 確認

- `nginx:1.30.8-alpine`(Dockerfile と同じタグ。ダイジェスト固定は未使用)に変更後の `default.conf` を読み込み専用で載せ、`nginx -t` が成功。ポート `127.0.0.1:18091`(事前に空きを確認)で:
  - `/search` → 301 `Location: /search/`
  - `/search?q=%E4%BC%91%E6%9A%87&source=a&page=2` → 301 `Location: /search/?q=%E4%BC%91%E6%9A%87&source=a&page=2`
  - `/search?q=x%0d%0aSet-Cookie:a=b` → `Location` はエンコードのまま(ヘッダーの注入なし)
  - `/search?`(空のクエリ)→ `Location: /search/`
- 自分で起動した `loreley-s1-check` は削除済み。
- `prettier --check apps/web/README.md`: 成功。
- フルのイメージのビルドと compose の確認は省略した(変更は `= /search` の 1 行だけで、他の location は変えていないため。`/` と `/search/` などは CI の `admin-real-backend` が同じ Dockerfile のビルドを通す)。

## 未対応事項

- 設計書に PR #120 の番号を書いていない(マージ後に別の変更で足す)。ほかは `STATUS.md` のとおり。
