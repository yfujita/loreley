# 0016 検索語の上限を 100 字にする

## ユーザー指示

「検索語は100字制限とかでいいよ」(2026-12-20)。0000 を直した(256 → 100 コードポイント)。

## 確認

検索語を 100 字にして、ヒットする文書を置いた条件で 2,039 通りを確認した。失敗は `ﷺ`(U+FDFA)× 100 の 1 通りだけ(503 になる)。0015 の「2-gram 側の条件を外す」対策は入れず、既知の制限にする(G2 で示す)。

## プランへの影響(0006・0007 への追加)

- `apps/api/src/loreley_api/search/base/constants.py` の `MAX_KEYWORD_LENGTH`
- `apps/web/src/search/lib/keyword.ts` の `MAX_KEYWORD_LENGTH`
- 上限を前提にしたテスト(`apps/api/tests/search/`、`apps/web/src/search/`、`tests/integration/api` の SIT-94 など)
- UI デザイン仕様(`docs/v0.x/ui-design/search-view-*`)の 256 の記述
- フェーズの構成と順序は変えない。Web UI の変更は数値だけなので、`web-ui-reviewer` を省く判断(0006)は変えない。
- GitHub Issue #130 の本文は 256 のまま(未編集)。

## 次にやること

設計書に反映し、`document-reviewer` で再レビュー、G2。
