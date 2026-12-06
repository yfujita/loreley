# 0010 PR #79 のレビュー(ユーザーが持ち込んだ外部レビュー)への対応

作成: 2026-12-05 / 工程: レビュー対応。対象 PR #79(レビュー対象コミット 580df38)。

## 1. 指摘の確認と対応

| 区分 | 指摘 | 確かめた事実 | 対応 |
| --- | --- | --- | --- |
| Important | A の「ホストへ公開するのは `web` だけ」は不正確(OpenSearch 9200・Indexer 8000 も公開) | `deploy/compose/compose.yaml` の `ports`: opensearch `127.0.0.1:${OPENSEARCH_HOST_PORT:-9200}:9200`、indexer `127.0.0.1:${INDEXER_HOST_PORT:-8000}:8000`、web `127.0.0.1:${WEB_HOST_PORT:-8090}:80`、crawler・api は ports なし。compose 冒頭の注は「Admin View と Admin API のホスト側の入口は web に一本化する」と対象を限定している | **適切。直した**。v0.5 で足した 3 か所(2.3 の BAPI-P-14 の段落、8 章、10.3 の BAPI-P-14)を「Admin API・Admin View のホスト側の入口は `web` だけ(OpenSearch・Indexer は別に 127.0.0.1 へ公開している)」に。2.1・BAPI-P-19 に同種の記述はない(grep)。HO-54 の依頼文(v0.4 の当時の記録)は変えない。改訂履歴に追記 |
| Suggestion | HO-55 の状態欄を「対応済み(実装部分。`ComponentId` の説明文の更新は HO-60 に移管)」に | 状態欄は「対応済み」+ 末尾に「説明文は HO-60 で」だった | **適切。直した**(状態欄の先頭の書き方に) |
| Suggestion | README の `web` 判定「200」の記述も後続の対象に | `apps/api/README.md:113`(「200 で normal」)、`deploy/compose/README.md:129`(「同じ `/admin/` の 200」)。実装は 2xx | **適切。#54 では直さず**(README は設計書でなく、プランの範囲外)、#39 の 0003 の引き継ぎに追記。#39 の範囲か別 Issue かは再開時にユーザーに確認 |
| 判断 | HO-34・36・37・40・41 は別 Issue にまとめる(HO 全体の棚卸し)ことを推奨 | PR 本文でユーザーに判断を依頼していた論点。レビューはユーザーが持ち込んだもの | 推奨は別 Issue。ユーザーの明示的な決定はまだなので、**Issue は作らず**、決定を待つ(STATUS の「ユーザー判断待ち」) |

## 2. 再レビューについて

修正は 4 か所の語句の訂正と状態欄の書き方で、事実は compose で確かめた。表の列数の走査は 0 件。document-reviewer の再実施はしない(外部レビューの Important は 1 件で、その修正の範囲が語句だけのため)。

## 3. 次のアクション

push(PR #79 に反映)→ `ci-result` を確認 → ユーザーがマージ。HO の棚卸し Issue の起票はユーザーの決定を待つ。
