#!/usr/bin/env bash
# Chat API(chat)の結合テストを、compose の起動 → 待機 → pytest → 後始末まで一括で実行する。
#
# 使い方: scripts/run-chat-integration-test.sh [--keep] [pytest の引数...]
#   例: scripts/run-chat-integration-test.sh              # 全シナリオ
#       scripts/run-chat-integration-test.sh --keep       # 終了後もスタックを残す(デバッグ用)
#       scripts/run-chat-integration-test.sh -k test_10   # テストを絞る(-k。ファイル名の語でも絞れる)
#
# 終了コード:
#   pytest の終了コード(0=全成功。1〜5 は pytest の定義どおり)
#   1  引数・事前確認の失敗、またはロックを取れなかった(標準エラー出力に理由が出る)
#   10 スタックの起動失敗(待機の上限超過・コンテナの異常終了を含む)
#   11 pytest は成功したが、後始末(`down -v`・ロックの解除)に失敗した
#   130/143 Ctrl-C(INT)/TERM で中断
#
# 環境変数:
#   LORELEY_IT_WAIT_TIMEOUT_SECS  起動後の待機の上限(秒)。既定 300
#
# 固定する値(テストが前提にする):
#   公開 Origin と初期パスワード(どちらも空)・利用者とセッションの索引名(既定値)は、scripts/lib/it-common.sh が固定する。
#   ホスト側ポート 9203(OpenSearch)・8003(mcp)・8090(web)・8005(LLM のスタブ。compose.test.yaml)、
#   索引名 4 つ(既定値)、mcp の許可する Origin(空)と Host の追加(空。compose の既定の mcp:8003 になる)、
#   chat の LLM 設定(compose.test.yaml のスタブの値。.env の値は使わない)、
#   api・mcp・chat のログレベル(INFO。テストがログを読む)、
#   LORELEY_IT_ALLOW_COMPOSE_CONTROL=1(テストがコンテナを止めたり作り直したりしてよいことの許可)。
#
# 起動するのは opensearch・opensearch-init・api・mcp・chat・web・llm-stub。文書は、テストが OpenSearch に直接書く。
# 外部の LLM には通信しない。
# プロジェクト名は loreley-it で固定し、ほかの結合テストとは排他ロックで同時実行を拒否する
# (設計上の注意は scripts/run-api-integration-test.sh の冒頭)。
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
readonly MCP_PORT=8003
readonly WEB_PORT=8090
# compose.test.yaml の llm-stub の publish と同じ値。
readonly LLM_STUB_PORT=8005
# シェルの環境変数は deploy/compose/.env より優先されるので、ここで固定する。
export OPENSEARCH_HOST_PORT="$OPENSEARCH_PORT"
export MCP_HOST_PORT="$MCP_PORT"
export WEB_HOST_PORT="$WEB_PORT"
export MCP_ALLOWED_ORIGINS=""
export MCP_ALLOWED_HOSTS=""
export MCP_LOG_LEVEL="INFO"
export API_LOG_LEVEL="INFO"
export CHAT_LOG_LEVEL="INFO"
export LORELEY_JOBS_INDEX_NAME="loreley-jobs"
export LORELEY_SOURCES_INDEX_NAME="loreley-sources"
export LORELEY_DELETIONS_INDEX_NAME="loreley-deletions"
export LORELEY_SEARCH_INDEX_ALIAS="loreley-documents"
# テストの接続先も固定する(シェルに残った値で、別の環境の OpenSearch に書かないため)。
export LORELEY_IT_OPENSEARCH_URL="http://127.0.0.1:${OPENSEARCH_PORT}"
export LORELEY_IT_WEB_URL="http://127.0.0.1:${WEB_PORT}"
export LORELEY_IT_LLM_STUB_URL="http://127.0.0.1:${LLM_STUB_PORT}"
export LORELEY_IT_ALLOW_COMPOSE_CONTROL=1
# テストが `chat` を作り直すときに使う値が、シェルに残っていても使わない。
unset LORELEY_IT_CHAT_ENABLED LORELEY_IT_CHAT_LLM_MODEL

root_dir="$(cd "${script_dir}/.." && pwd)"
cd "$root_dir"

usage() {
  sed -n '2,/^set -euo pipefail$/p' "${BASH_SOURCE[0]}" | sed '$d' | sed 's/^# \{0,1\}//'
}

IT_SCRIPT_NAME="run-chat-integration-test"
IT_COMPOSE_TEST_FILE="tests/integration/chat/compose.test.yaml"
IT_PORTS=("OpenSearch:${OPENSEARCH_PORT}" "mcp:${MCP_PORT}" "web:${WEB_PORT}" "llm-stub:${LLM_STUB_PORT}")
IT_SERVICES=(opensearch opensearch-init api mcp chat web llm-stub)
IT_WAIT_CHECKS=("opensearch:healthy" "opensearch-init:exited_ok" "api:healthy" "mcp:healthy" "chat:healthy" "web:healthy" "llm-stub:healthy")
IT_DOCUMENTS_DIR=""
IT_RESULTS_DIR="tests/integration/chat/results"
IT_REQUIRE_UV=true
pytest_cmd=(uv run --project tests/integration/chat pytest tests/integration/chat -v -rP)

parse_common_args "$@"
run_integration_test
