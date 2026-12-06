# 0008 レビュー(document-reviewer)の指摘と対応

作成: 2026-12-05 / 工程: レビュー対応。対象: A v0.5・C v0.5・D v0.3・F v0.6(コミット `32e6df2`・`ac715f0`・`a1dd59d`)。レビュアーは `document-reviewer`(1 回。実装との照合、A・C・D の一貫性、網羅性、旧版の無変更、当時の記録、設計の値・未決の状態、線引き、表の体裁を確認)。

## 1. 結果

Critical なし、Important 2、Suggestion 5、Nitpick 1。旧版は無変更、HO の更新は意図した 8 件(HO-53〜57・59・65・71)だけ、実装との照合(web の 2xx 判定・`probe` の枠・publish・nginx・`WEB_URL`・HO-53〜57 の根拠の行)は抜き取りの範囲ですべて一致、と確認された。

## 2. 指摘と対応(メインエージェントが実装を読んで事実を確かめたうえで修正)

| 区分 | 指摘 | 確かめた事実 | 対応 |
| --- | --- | --- | --- |
| Important | A 8 章(L292)が「現在の compose は Indexer に索引名を渡していない」のまま。C v0.5・A の HO-35(対応済み)と逆 | `deploy/compose/compose.yaml:142,144,231-235` で Indexer・`api` に索引名を渡している | A の該当文を「すでに揃えている(HO-35 対応済み。v0.4 までは…と書いていた)」に。改訂履歴の「変えていないもの」から外し「変更した節」に追記 |
| Important | D の R9 の検査欄・6 章冒頭・4.12(a)・7.1 が、実装済みの AST 検査(プローブの `.check(...)` の直接呼び出しの禁止)を欠き、「runner 経由はテスト」と書く | `tests/architecture/test_http_rules.py:236-243,316-327`(`DIRECT_CHECK_RECEIVERS` は空。例外なし) | 4 か所に、直接呼び出しの禁止の検査(例外なし)を足し、runner 経由の各機能のテストは「プローブ以外(Reader・クライアント)」に限定 |
| Suggestion | D R5 の検査欄・I-110 が将来形 | `tests/architecture/dependency_rules.py:65-70,91-95`(`LibraryOwners.files`) | 「実装済み(`LibraryOwners.files`。I-110・I-111)」に |
| Suggestion | D 7.2 の「偽の中継」の行が「型検査で確かめる」(同じ節の注と矛盾) | `tests/fakes/fake_request_relay.py:14`・`test_fake_request_relay_protocol.py`(`inspect`) | 「`inspect` による検査(…。型検査器は使わない)」に |
| Suggestion | A 3 章・7 章の「HTTP のヘルスプローブ」の列挙に `web` がない | D の AAM-P-12 と `dashboard.py` | `web` の `/admin/` を足した。改訂履歴の「変えていないもの」から外し「変更した節」に追記 |
| Suggestion | D 8.6 の依頼 6 の状態欄が A v0.5 と合わない | A v0.5 の 4 章は `WEB_URL` | 当時の文面は変えず、行末に「(v0.3 の注: …AAA-P-43 は廃止)」を足した |
| Nitpick | F v0.6 から A・C・D の新版への参照がない | F の版参照は v0.5 のまま(#39 の範囲) | 対応しない(#39 で F・E を改版するとき更新) |

D の改訂履歴の「変更した節」にレビュー対応の分を追記した。表の列数の不一致は 0。

## 3. 再レビューについて

修正はどれも 1 文〜1 句で、指摘された事実(実装の path:line)をメインエージェントが確かめたうえで直した。表の列数の走査(0 件)で体裁を確かめた。再レビューは行わず、`task-reviewer` が差分を見る。

## 4. 別 Issue・#39 の候補(変えていない)

- HO-34・36・37・40・41 の状態が古い(実装済み)。HO-40・41 の注意書きの中身は照合していない。
- D の AAM-U-9 の「決める場所」列と内容の食い違い、D 3 章・7.1 のファイル表のずれ(#39)。
- F v0.6 の A・C・D の版参照が旧版のまま(#39 で F を改版するとき)。
- C 12.5 の I-93 は v0.4 時点の記録のまま(C の「変えていないもの」に記載。A・C の整合は本文で取れている)。

## 5. 次のアクション

#39 側のプラン変更の記録(#39 の 0003)→ `task-reviewer` → push・PR 作成 → `ci-result` を確認。
