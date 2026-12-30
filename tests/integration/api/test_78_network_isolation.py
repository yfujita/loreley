"""AIT-78: ネットワークの分離(認証・認可設計書 v0.3 9.6)。

目的:
    認証のない `indexer`・`crawler` に、`web` から名前でも IP でも届かないことを確かめる。
    接続の失敗だけでは、相手が止まっていても通ってしまうので、同じ接続先に `api` からは届くことと、
    `web` から `api` には届くことを対照にする。`chat`・`mcp` から OpenSearch への分離は chat の
    結合テストが、`indexer`・`crawler` への分離は `.github/scripts/test_compose.py` の静的検査が確かめる。

扱うシナリオ: AIT-78
"""

import subprocess

import pytest

from support import COMPOSE_PROJECT_NAME

API_PORT = 8080
BACKEND_NETWORK = "loreley-it_backend"
CONNECT_TIMEOUT_SECONDS = 3
DOCKER_TIMEOUT_SECONDS = 30.0
# `web` には Python がないので、busybox の wget の失敗の文から判定する。別のネットワークへのパケットは、
# 破棄されるか、経路がない。接続の拒否は、相手に届いているので含めない。
BLOCKED_MESSAGES = ("download timed out", "Network unreachable", "Host is unreachable")


def docker(*arguments: str) -> str:
    result = subprocess.run(
        ["docker", *arguments],
        capture_output=True,
        text=True,
        timeout=DOCKER_TIMEOUT_SECONDS,
        check=False,
    )
    assert result.returncode == 0, f"docker {' '.join(arguments)} failed: {result.stderr[-300:]}"
    return result.stdout.strip()


def container_id(service: str) -> str:
    (identifier,) = docker(
        "ps",
        "--filter",
        f"label=com.docker.compose.project={COMPOSE_PROJECT_NAME}",
        "--filter",
        f"label=com.docker.compose.service={service}",
        "--format",
        "{{.ID}}",
    ).split()
    return identifier


def backend_address(service: str) -> str:
    template = f'{{{{(index .NetworkSettings.Networks "{BACKEND_NETWORK}").IPAddress}}}}'
    address = docker("inspect", "--format", template, container_id(service))
    assert address, f"{service} が {BACKEND_NETWORK} にいません"
    return address


def wget_from_web(host: str, port: int) -> str:
    """`web` のコンテナから `/healthz` を読み、成功なら本文、失敗なら wget の失敗の文を返す。"""
    return docker(
        "exec",
        container_id("web"),
        "sh",
        "-c",
        f'wget -T {CONNECT_TIMEOUT_SECONDS} -O - "$1" 2>&1 || true',
        "sh",
        f"http://{host}:{port}/healthz",
    )


def status_from_api(host: str, port: int) -> str:
    script = (
        "import sys, urllib.request\n"
        f"print(urllib.request.urlopen(sys.argv[1], timeout={CONNECT_TIMEOUT_SECONDS}).status)"
    )
    return docker(
        "exec", container_id("api"), "python", "-c", script, f"http://{host}:{port}/healthz"
    )


@pytest.mark.parametrize(("service", "port"), [("indexer", 8000), ("crawler", 8001)])
def test_the_web_server_cannot_reach_a_backend_service(service: str, port: int) -> None:
    address = backend_address(service)

    assert status_from_api(service, port) == "200"
    assert status_from_api(address, port) == "200"
    assert '"status"' in wget_from_web("api", API_PORT)
    assert "bad address" in wget_from_web(service, port)
    by_address = wget_from_web(address, port)
    assert any(message in by_address for message in BLOCKED_MESSAGES), by_address
