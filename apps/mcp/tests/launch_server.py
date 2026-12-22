"""ログの出力を調べるテストで、別プロセスの `main` を起動する。失敗の注入は環境変数で指定する。

起動: `python -m tests.launch_server`
"""

import os
import socket

from pydantic import BaseModel

from loreley_mcp import limits, results, search_api

real_getaddrinfo = socket.getaddrinfo


def resolve_fake_host(host, *args, **kwargs):
    # Search API のホスト名に目印を入れられるように、そのホスト名だけループバックに向ける。
    name = host.decode() if isinstance(host, bytes) else host
    if name == os.environ["TEST_FAKE_HOST"]:
        host = "127.0.0.1"
    return real_getaddrinfo(host, *args, **kwargs)


class BrokenOutput(BaseModel):
    marker: str = "BROKEN-OUTPUT-MARKER"


real_build_list_sources_result = results.build_list_sources_result


def build_list_sources_result(sources, *, offset):
    if offset == 901:
        raise RuntimeError("INTERNAL-EXCEPTION-MARKER")
    if offset == 902:
        return BrokenOutput()
    return real_build_list_sources_result(sources, offset=offset)


def fail_to_open(_: str):
    raise RuntimeError("STARTUP-EXCEPTION-MARKER")


def main() -> None:
    socket.getaddrinfo = resolve_fake_host
    search_api.READ_TIMEOUT_SECONDS = 0.5
    # 回数は回復させず、何回目で拒否されるかをテストが決められるようにする。
    limits.CALLS_PER_SECOND = 0.0
    limits.BURST_CALLS = int(os.environ["TEST_BURST_CALLS"])
    results.build_list_sources_result = build_list_sources_result
    if os.environ.get("TEST_FAIL_STARTUP"):
        search_api.create_search_api_client = fail_to_open

    # 差し替えた後に読み込む(`server` は生成関数を読み込み時に取り込む)。
    from loreley_mcp.main import main as run_server

    run_server()


if __name__ == "__main__":
    main()
