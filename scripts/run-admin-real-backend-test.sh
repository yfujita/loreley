#!/usr/bin/env bash
# 実バックエンドに接続した Admin View・Chat View のスモークテスト(Playwright。apps/web/tests/real-backend/)を、
# compose の起動 → 待機 → Playwright → 後始末まで一括で実行する。
#
# 使い方: scripts/run-admin-real-backend-test.sh [--keep] [Playwright の引数...]
#   例: scripts/run-admin-real-backend-test.sh                       # 全件
#       scripts/run-admin-real-backend-test.sh dashboard             # ファイル名で絞る(apps/web からの相対パスか、その一部)
#       scripts/run-admin-real-backend-test.sh -g "題名の一部"        # 題名で絞る
#       scripts/run-admin-real-backend-test.sh --keep                # 終了後もスタックと data/ を残す(失敗後の調査用)
#   ※ Playwright は apps/web をカレントにして、設定 tests/real-backend/playwright.config.ts で実行する。
#   ※ 実行条件を変える次の引数は使えない(ロックを取る前・スタックを起動する前に、終了コード 1 で止める)。
#       -c/--config(専用設定で実行する前提)、-j/--workers・--fully-parallel(テストは直列実行が前提)、
#       --pass-with-no-tests(テストが 1 件以上実行されたことを成功の条件にするため)
#   ※ 設定は、このスクリプトの実行中でないと(目印の環境変数と排他ロックで判定する)エラーで止まる。
#     `--keep` で残したスタックに Playwright を直接実行することはできない。再実行はこのスクリプトから行う。
#   ※ 事前に apps/web で `npm ci` と `npx playwright install chromium` を済ませておく。
#
# 終了コード:
#   Playwright の終了コード(0=全成功。1=失敗したテストがある、または設定・引数の誤り)
#   1  引数・事前確認の失敗、またはロックを取れなかった(Playwright の終了コードと重なるが、これらの失敗は標準エラー出力に出る)
#   10 スタックの起動失敗(待機の上限超過・コンテナの異常終了を含む)
#   11 Playwright は成功したが、後始末(`down -v`・data/ の削除・ロックの解除)に失敗した(テスト失敗のときは Playwright の終了コードを優先)
#   130/143 Ctrl-C(INT)/TERM で中断
#
# 環境変数:
#   LORELEY_IT_WAIT_TIMEOUT_SECS  起動後の待機の上限(秒)。既定 300
#   OPENSEARCH_VERSION など         deploy/compose/.env.example の変数は、そのまま compose に渡る。
#                                   ただし、下の「固定する値」(ポート・索引名・cron のタイムゾーン)は上書きされる。
#
# 固定する値(テストが前提にする):
#   公開 Origin と初期パスワード(どちらも空)・利用者とセッションの索引名(既定値)は、scripts/lib/it-common.sh が固定する。
#   ホスト側ポート 9203・8000・8001・8080・8090・8003(mcp)・8005(LLM のスタブ)、索引名 4 つ(既定値)、
#   LORELEY_CRON_TIMEZONE=Asia/Tokyo、mcp の許可する Origin・Host(compose の既定)、
#   Playwright の設定に渡す LORELEY_REAL_BACKEND_*(接続先 http://127.0.0.1:8090・文書の置き場所・
#   cron のタイムゾーン・このスクリプトの PID)。
#
# 設計上の注意:
#   - 起動・待機・排他ロック・事前確認・後始末は、結合テストと共通(scripts/lib/it-common.sh)。プロジェクト名
#     loreley-it・ポート・ロック(${TMPDIR:-/tmp}/loreley-it.lock)が結合テストと同じなので、同時には動かせない。
#     共通処理のログ名(results/pytest-*.log)と文言に「pytest」とあるのは、Playwright の出力のこと。
#   - ブラウザは `web`(Nginx)経由の http://127.0.0.1:8090/admin/ に接続する。準備用の Admin API の呼び出しも
#     web 経由(/api/admin/v1/)。
#   - Crawler が読む文書は tests/integration/admin-real-backend/data に置く(テストの fixture がデータソースごとに
#     作る)。Docker に root 所有で作らせないよう、起動前に共通処理が作り、終了時に削除する(--keep のときは残す)。
#   - 終了時の `down -v` と `rm -rf` が利用者のデータを消さないよう、事前確認で loreley-it の
#     コンテナ・名前付きボリューム・空でない data/ のどれかが残っていたら、何も消さずに中止する。
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
it_common="${script_dir}/lib/it-common.sh"
if [ ! -f "$it_common" ] || [ ! -r "$it_common" ]; then
  echo "Error: 共通ファイルが見つからないか、読めません: ${it_common}" >&2
  exit 1
fi
# shellcheck source=lib/it-common.sh
source "$it_common"

readonly OPENSEARCH_PORT=9203
readonly INDEXER_PORT=8000
readonly CRAWLER_PORT=8001
readonly API_PORT=8080
readonly WEB_PORT=8090
readonly MCP_PORT=8003
# tests/integration/admin-real-backend/compose.test.yaml の llm-stub の publish と同じ値。
readonly LLM_STUB_PORT=8005
# compose は deploy/compose/.env やシェルの環境変数でホスト側ポートを変えられる。ブラウザは 8090 に接続し、
# ポート確認は 7 つを見るので、ここで固定する(シェルの環境変数は .env より優先される)。
export OPENSEARCH_HOST_PORT="$OPENSEARCH_PORT"
export INDEXER_HOST_PORT="$INDEXER_PORT"
export CRAWLER_HOST_PORT="$CRAWLER_PORT"
export API_HOST_PORT="$API_PORT"
export WEB_HOST_PORT="$WEB_PORT"
export MCP_HOST_PORT="$MCP_PORT"
# chat は `mcp:8003` という Host で呼ぶ。.env の値で置き換わらないように、空にして compose の既定を使う。
export MCP_ALLOWED_ORIGINS=""
export MCP_ALLOWED_HOSTS=""
# 索引名も固定する。テストは OpenSearch 画面で `loreley-jobs` などの索引名を確かめる。
export LORELEY_JOBS_INDEX_NAME="loreley-jobs"
export LORELEY_SOURCES_INDEX_NAME="loreley-sources"
export LORELEY_DELETIONS_INDEX_NAME="loreley-deletions"
export LORELEY_SEARCH_INDEX_ALIAS="loreley-documents"
# cron のタイムゾーン。ブラウザのタイムゾーン(テストが指定する)と違う値にして、日時の表示を確かめる。
export LORELEY_CRON_TIMEZONE="Asia/Tokyo"

root_dir="$(cd "${script_dir}/.." && pwd)"
cd "$root_dir"

# Crawler に :ro で mount する検索対象のディレクトリ。compose には絶対パスで渡す
# (相対パスは compose ファイル(deploy/compose/)の位置が基準になり、意図した場所にならない)。
IT_DOCUMENTS_DIR="${root_dir}/tests/integration/admin-real-backend/data"
export CRAWLER_DOCUMENTS_DIR="$IT_DOCUMENTS_DIR"

# Playwright の設定(apps/web/tests/real-backend/playwright.config.ts)が読む値。設定は、接続先と文書の置き場所が
# このスクリプトの値に一致し、かつ RUNNER_PID が排他ロックの保持者であることを確かめてから動く
# (開発用のスタックや、--keep で残したスタックに誤って接続しないため)。
export LORELEY_REAL_BACKEND_BASE_URL="http://127.0.0.1:${WEB_PORT}"
export LORELEY_REAL_BACKEND_DOCUMENTS_DIR="$IT_DOCUMENTS_DIR"
export LORELEY_REAL_BACKEND_CRON_TIMEZONE="$LORELEY_CRON_TIMEZONE"
export LORELEY_REAL_BACKEND_RUNNER_PID="$$"

web_dir="${root_dir}/apps/web"

usage() {
  sed -n '2,/^set -euo pipefail$/p' "${BASH_SOURCE[0]}" | sed '$d' | sed 's/^# \{0,1\}//'
}

# ロックを取る前に確かめる(スタックを起動してから、テストを実行できないと分かるのを避ける)。
check_playwright_is_installed() {
  if ! command -v npx >/dev/null 2>&1; then
    error "npx が見つかりません。Node.js(apps/web/.nvmrc の版)をインストールして PATH に通してください。"
    return 1
  fi
  if [ ! -x "${web_dir}/node_modules/.bin/playwright" ]; then
    error "Playwright が見つかりません: ${web_dir}/node_modules/.bin/playwright"
    error "  apps/web で npm ci と npx playwright install chromium を実行してください。"
    return 1
  fi
}

# Playwright に渡す引数のうち、実行条件を変えるものを拒否する。テストはデータソースやジョブを共有する実スタックに
# 直列で接続し、専用設定(誤接続ガード・出力先)で動き、1 件以上実行されたことを成功の条件にする前提なので、
# それを崩す引数は受け付けない。`-j2`・`-cx.ts` のような連結と `--opt=値` の形も対象。
reject_overriding_playwright_args() {
  local arg reason
  for arg in "$@"; do
    case "$arg" in
      -c* | --config | --config=*)
        reason="設定は tests/real-backend/playwright.config.ts に固定している(誤接続ガードと出力先の分離のため)"
        ;;
      -j* | --workers | --workers=* | --fully-parallel | --fully-parallel=*)
        reason="テストは実スタックのデータを共有するため、直列実行(workers: 1)を前提にしている"
        ;;
      --pass-with-no-tests | --pass-with-no-tests=*)
        reason="テストが 1 件以上実行されたことを成功の条件にしている"
        ;;
      *)
        continue
        ;;
    esac
    error "この引数は使えません: ${arg}(${reason})"
    error "  使い方は --help を参照してください。"
    return 1
  done
}

# 設定ファイルと spec のパスが apps/web からの相対で書けるよう、apps/web をカレントにして実行する。
run_playwright() {
  (cd "$web_dir" && npx playwright test -c tests/real-backend/playwright.config.ts "$@")
}

IT_SCRIPT_NAME="run-admin-real-backend-test"
IT_COMPOSE_TEST_FILE="tests/integration/admin-real-backend/compose.test.yaml"
IT_PORTS=("OpenSearch:${OPENSEARCH_PORT}" "Indexer:${INDEXER_PORT}" "Crawler:${CRAWLER_PORT}" "api:${API_PORT}" "web:${WEB_PORT}" "mcp:${MCP_PORT}" "llm-stub:${LLM_STUB_PORT}")
IT_SERVICES=(opensearch opensearch-init indexer crawler api web mcp chat llm-stub)
IT_WAIT_CHECKS=("opensearch:healthy" "opensearch-init:exited_ok" "indexer:healthy" "crawler:healthy" "api:healthy" "web:healthy" "mcp:healthy" "chat:healthy" "llm-stub:healthy")
IT_RESULTS_DIR="tests/integration/admin-real-backend/results"
IT_REQUIRE_UV=false
# 共通処理(it-common.sh)の変数名は pytest_cmd だが、中身は Playwright の実行。
pytest_cmd=(run_playwright)

if ! reject_overriding_playwright_args "$@"; then
  exit "$EXIT_USAGE_OR_PREREQUISITE"
fi
parse_common_args "$@"
if ! check_playwright_is_installed; then
  exit "$EXIT_USAGE_OR_PREREQUISITE"
fi
run_integration_test
