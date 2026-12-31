"""起動中の Crawler のコンテナの操作(ログの取得、強制終了と起動)。

対象は、結合テストの compose プロジェクト `loreley-it` の `crawler` サービスだけ(開発用のスタックや
無関係なコンテナを、ラベルの絞り込みで対象から外す)。
"""

import subprocess

import httpx

from support import CRAWLER_URL, poll_until

_PROJECT_LABEL = "label=com.docker.compose.project=loreley-it"
_SERVICE_LABEL = "label=com.docker.compose.service=crawler"
# 起動時の回復を終えて接続を受け付けるまで(healthcheck の start_period と同じ)。
_START_TIMEOUT_SECONDS = 180.0
_START_POLL_INTERVAL_SECONDS = 0.5


def _run_docker(*arguments: str) -> str:
    result = subprocess.run(
        ["docker", *arguments], capture_output=True, text=True, timeout=60, check=True
    )
    return result.stdout + result.stderr


def _container_id() -> str:
    """停止中・一時停止中を含めた、Crawler のコンテナの ID。"""
    listed = _run_docker("ps", "-a", "-q", "--filter", _PROJECT_LABEL, "--filter", _SERVICE_LABEL)
    container_id = listed.strip()
    assert container_id and "\n" not in container_id, (
        f"exactly one crawler container of loreley-it must exist: {listed!r}"
    )
    return container_id


def _state_of(container_id: str, field: str) -> str:
    return _run_docker("inspect", "--format", f"{{{{.State.{field}}}}}", container_id).strip()


def fetch_crawler_logs() -> str:
    """Crawler のコンテナのログ(標準出力と標準エラー出力)。"""
    return _run_docker("logs", _container_id())


def pause_crawler() -> None:
    """Crawler の全プロセスを凍結する。途中の状態を、進まないうちに確かめるために使う。"""
    _run_docker("pause", _container_id())


def kill_crawler() -> None:
    """Crawler を SIGKILL で止める(終了処理をさせない)。"""
    container_id = _container_id()
    _run_docker("kill", "--signal", "KILL", container_id)
    poll_until(
        lambda: _state_of(container_id, "Running"),
        lambda running: running == "false",
        timeout_secs=30.0,
        poll_interval_secs=0.2,
        what="the crawler container stopping after SIGKILL",
    )
    exit_code = _state_of(container_id, "ExitCode")
    assert exit_code == "137", f"the crawler must have been killed by SIGKILL: exit={exit_code}"


def start_crawler() -> None:
    """止まっている Crawler を起動し、接続を受け付けるまで待つ。"""
    _run_docker("start", _container_id())
    _wait_until_accepting()


def restore_crawler() -> None:
    """テストが途中で失敗しても、後のテストのために Crawler を動く状態に戻す。"""
    container_id = _container_id()
    if _state_of(container_id, "Paused") == "true":
        _run_docker("unpause", container_id)
    if _state_of(container_id, "Running") == "false":
        start_crawler()


def _wait_until_accepting() -> None:
    def fetch_health() -> str:
        try:
            return str(httpx.get(f"{CRAWLER_URL}/healthz", timeout=5.0).status_code)
        except httpx.HTTPError as error:
            return type(error).__name__

    poll_until(
        fetch_health,
        lambda health: health == "200",
        timeout_secs=_START_TIMEOUT_SECONDS,
        poll_interval_secs=_START_POLL_INTERVAL_SECONDS,
        what="the crawler accepting requests after the start",
    )
