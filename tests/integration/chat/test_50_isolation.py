"""ネットワークの分離(認証・認可設計書 v0.3 9.6)。`chat`・`mcp`・`web` から OpenSearch に、名前でも
IP でも届かない。

接続の失敗だけでは、相手が止まっていても通ってしまうので、同じ接続先に `api` からは届くことと、
失敗するコンテナから `api` には届くことを対照にする。
"""

import pytest

from support import container_id, docker

OPENSEARCH_PORT = 9200
API_PORT = 8080
BACKEND_NETWORK = "loreley-it_backend"
CONNECT_TIMEOUT_SECONDS = 3
# 別のネットワークへのパケットは、破棄されるか、経路がない。接続の拒否は、相手に届いているので含めない。
BLOCKED_RESULTS = {"timeout", "unreachable"}

# 引数はホストとポート。結果を 1 語で出す。
_PYTHON_PROBE = f"""
import errno, socket, sys
try:
    socket.create_connection((sys.argv[1], int(sys.argv[2])), {CONNECT_TIMEOUT_SECONDS}).close()
    print("connected")
except socket.gaierror:
    print("unresolved")
except TimeoutError:
    print("timeout")
except OSError as error:
    unreachable = error.errno in (errno.ENETUNREACH, errno.EHOSTUNREACH)
    print("unreachable" if unreachable else error)
"""
# `web` には Python がないので、busybox の wget の失敗の文から判定する。
_WGET_FAILURES = {
    "bad address": "unresolved",
    "download timed out": "timeout",
    "Network unreachable": "unreachable",
    "Host is unreachable": "unreachable",
}


def probe(service: str, host: str, port: int) -> str:
    """`service` のコンテナから `host:port` への接続を試し、結果を返す。"""
    if service != "web":
        return docker("exec", container_id(service), "python", "-c", _PYTHON_PROBE, host, str(port))
    output = docker(
        "exec",
        container_id(service),
        "sh",
        "-c",
        f'wget -T {CONNECT_TIMEOUT_SECONDS} -O /dev/null "$1" 2>&1 && echo connected || true',
        "sh",
        f"http://{host}:{port}/",
    )
    # HTTP のエラーの応答も、接続はできている。
    if output.endswith("connected") or "server returned error" in output:
        return "connected"
    return next((result for text, result in _WGET_FAILURES.items() if text in output), output)


def backend_address(service: str) -> str:
    template = f'{{{{(index .NetworkSettings.Networks "{BACKEND_NETWORK}").IPAddress}}}}'
    address = docker("inspect", "--format", template, container_id(service))
    assert address, f"{service} が {BACKEND_NETWORK} にいません"
    return address


def test_api_reaches_opensearch_by_name_and_address() -> None:
    address = backend_address("opensearch")

    assert probe("api", "opensearch", OPENSEARCH_PORT) == "connected"
    assert probe("api", address, OPENSEARCH_PORT) == "connected"


@pytest.mark.parametrize("service", ["chat", "mcp", "web"])
def test_a_frontend_service_cannot_reach_opensearch(service: str) -> None:
    address = backend_address("opensearch")

    assert probe(service, "api", API_PORT) == "connected"
    assert probe(service, "opensearch", OPENSEARCH_PORT) == "unresolved"
    assert probe(service, address, OPENSEARCH_PORT) in BLOCKED_RESULTS
