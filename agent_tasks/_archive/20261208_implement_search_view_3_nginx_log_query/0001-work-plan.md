# 作業プラン: web(Nginx)のログに検索語を残さない(Issue #99)

- 作成日: 2026-12-17
- 状態: **ユーザーの承認待ち**(8 章の 3 項目)
- 作成: `planner`(本文)、メインエージェント(1 章の事前確認と保存)

## 1. 事前確認で分かったこと(メインエージェントが実機で確認)

本番と同じ `nginx:1.30.8-alpine`(`apps/web/Dockerfile` のダイジェスト)の使い捨てコンテナで確かめた。コンテナとネットワーク(`lr-logprobe-*`)は確認後に削除した。

**現行の `default.conf` では、アクセスログだけでなくエラーログにも `q` が出る。** 公式 `nginx.conf` の `error_log` は notice レベルで、出力は Docker のログに入る。`request:`・`upstream:`・`referrer:` の欄に検索語が載る。要件と HO-93 はアクセスログしか挙げていない。

| 出たケース | レベル |
| --- | --- |
| api の名前解決の失敗、接続の失敗・タイムアウト | error |
| 本文超過の 413 | error |
| try_files の内部リダイレクトの循環(ファイルを置かない確認環境で発生) | error |
| **大きい応答の一時ファイルへのバッファ(正常系でも起きる)** | warn |

次の方式では、試したケース(大きい応答、api 停止時の 504、500、壊れたリクエスト行、absolute-form、クエリ内の空白)で検索語が出なかった。

- http コンテキスト: `map $request_uri $log_path { ~^(?<p>[^?]*) $p; }` と、`"$request_method $log_path $server_protocol"`・`$upstream_status` を使う `log_format`(`$request`・`$args`・`$http_referer` を含めない)
- server: `access_log /var/log/nginx/access.log <形式名>;` と `error_log /dev/null emerg;`

`$uri` ではなく `$request_uri` を使うのは、内部リダイレクトで `index.html` に変わらず、デコードもされないため。

## 2. 方針(推奨案。承認時に確定)

- E1: クエリはすべての location で一律に記録しない(Admin API の `rerun_of`・`source_id`・`status` なども)。パスは残す(`document_id` は SHA-256、`source_id`・`job_id` は識別子)。タスク 4 が足す `/search/` にもそのまま効く。
- E2: Referer はログに出さない。`Referrer-Policy` ヘッダーは足さない。
- E3: server で `error_log /dev/null emerg;` にし、リクエストに関わるエラーログを出さない。診断はアクセスログのステータスと `upstream_status`、`api` のログで行う。起動時・設定の誤りは main の `error_log` に残る。
- E4: ログに残す項目は、クライアントアドレス、時刻、メソッド・パス・プロトコル、`$status`、`$body_bytes_sent`、`$http_user_agent`、`$upstream_status`(`$request_time` は任意)。
- E5: `default.conf` のコメントに、location に `access_log`・`error_log` を書かないこと(server の指定を上書きする)と理由を書く。
- E6: 設計書は版を上げず、同じ版の中で更新する(A v0.9、E v0.7)。
- E7: Search API の設計書は改訂しない(Search View の設計タスクの決定)。
- E8: `docs/v0.x/test-results/` は更新しない。結合テストの README の件数・シナリオ表は更新する。
- E9: Dockerfile と compose は変えない。CI も変えない(api の結合テストは `apps/web` の変更で実行される)。

## 3. 影響範囲

| ファイル | 変更 |
| --- | --- |
| `apps/web/nginx/default.conf` | server の外に `map`・`log_format`、server に `access_log`・`error_log`、コメント。location は変えない |
| `tests/integration/api/test_89_web_logs.py`(新規。名前は目安) | 確認テスト |
| `tests/integration/api/support.py` | `web` の URL 定数(`LORELEY_IT_WEB_URL`)を追加。`ApiLogReader` を `web` のログも読めるようにする(既存の呼び出しの振る舞いは変えない) |
| `scripts/run-api-integration-test.sh` | `LORELEY_IT_WEB_URL` を固定して export。冒頭コメントを直す |
| `tests/integration/api/README.md` | 目的・ポート・環境変数・シナリオ表・件数 |
| `docs/v0.x/system-design/api/api-base-design-v0.9.md` | HO-93 を対応済み、HO-97 の状態欄に #99 の完了、冒頭に更新の記録 |
| `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.7.md` | 3.3 に「ログ」を追加、3.3 (4) に注記、冒頭に更新の記録 |
| `deploy/compose/README.md` | `web` のログの扱い、502 の調べ方を修正 |

## 4. 実装フェーズ

調査フェーズは置かない(R2 と 1 章で解消済み)。

### P1: Nginx の設定(`code-implementer`)

2 章の E1〜E5 のとおりに変える。`nginx -t` を api 未起動の使い捨てコンテナで通す。

### P2: 確認テスト(`code-implementer`。P1 の後)

`test_90`(障害系)より前に動くファイル名にする。

1. 実行ごとに一意な値を作る: 秘密の印(ASCII)、日本語を含む印(エンコードして送る)、一意な `User-Agent`。
2. すべてのリクエストに、その `User-Agent` と、`?q=<印>` を持つ `Referer` を付けて `web`(127.0.0.1:8090)へ送る。
   - `GET /api/search/v1/documents?q=…`(ASCII と日本語)
   - `GET /search/?q=…`(現行は 404。ステータスは問わない)
   - `GET /admin/?q=…`(内部リダイレクト)
   - `GET /api/admin/v1/jobs?source_id=<印>&status=running`
   - `POST /api/admin/v1/sources?q=…` に 2 MiB 超の本文(413。エラーログの抑止の確認)
3. `docker compose logs web` を、件数がそろうまで上限付きでポーリングする。
4. 期待:
   - 空振り防止: 一意な `User-Agent` を含む行が、送った件数と同じ。パス・ステータス・`upstream_status` が出ている。
   - 漏れがない: `web` のログ全体に印が出ない(日本語はデコード形・エンコード形の大文字小文字)。該当行に `?q=`・`source_id=` がない。

### P3: 設計書と README の追従(`document-writer`。P2 の後)

3 章のとおり。新しい設計判断は書き足さない。

### P4: ローカルの検証(メインエージェント)

1. `nginx -t`。
2. `scripts/run-api-integration-test.sh -k "test_01 or test_89"`。設定を一時的に戻すと新テストが失敗することも一度確かめ、戻す。
3. 実バックエンドのスモーク(`scripts/run-admin-real-backend-test.sh`)。
4. 結合テストの全件は PR の CI に任せる。ポート 9200 が使用中なら、止めずにユーザーに報告する。

## 5. レビューフェーズ

比較基準は実装開始時点のコミット SHA(P1 の着手時に記録)。

| レビュアー | 対象 |
| --- | --- |
| `code-reviewer` | `default.conf`、`support.py`、script、新テスト |
| `test-reviewer` | 新テストと `support.py`(空振りしないか、検出力、待ちの上限)。変異確認中は結合テストを回さない |
| `document-reviewer` | 設計書 2 本と README 2 本 |
| `web-ui-reviewer` | 省略(画面は変わらない) |

Critical / Important は直して再レビューする。

## 6. PR と CI(P6)

PR 本文に `Closes #99`、エラーログの扱い、確認方法を書く。`ci-result` の成功を確かめる。マージはユーザー。

## 7. タスクレビュー(P7)

`task-reviewer` を実施する(セキュリティに関わり、要件の範囲をエラーログに広げるため)。

## 8. 承認時に確認する項目(ユーザー判断待ち)

1. **エラーログの扱い(E3)**
   - A(推奨): 一切出さない。502・504 の原因は `web` のログからは分からなくなる(ステータスと `upstream_status`、`api` のログで調べる)。
   - B: `crit` 以上は出す。crit の行にもリクエスト行が付くので、まれに検索語が残りうる。
   - C: エラーログは対象外。正常系の warn でも検索語が残る。
2. **残す範囲(E1・E2)**: クエリは一律に落とし、パスは残し、Referer は出さない。
3. **設計書の更新の仕方(E6)**: 版を上げず、同じ版の中で更新する。

## 9. リスクと対策

| リスク | 対策 |
| --- | --- |
| タスク 4 が location に `access_log`・`error_log` を書いて上書きする | コメント(E5)。テストが `/search/` を含むので CI で検出できる |
| `web` 側で障害の原因が見えにくくなる | `upstream_status` と `api` のログ。README のトラブルシュートを直す |
| ログの反映遅れでテストが不安定になる | 件数を上限付きでポーリングしてから判定する |

ロールバックは PR の revert(データの移行はない)。

## 10. 未対応・申し送り

- Search API の設計書(SAA v0.2)と Search View のフロントエンド設計 v0.1 には、HO-93 を「未対応」とする記述が残る(E7)。次の改版で直す。
- Issue #99 の本文はアクセスログだけを挙げる。エラーログに広げたことは PR 本文に書く。
