"""`address_guard`(Web 設計書 4.2・7.4・13.1)。名前解決は差し替える。"""

import os
import socket
import subprocess
import sys
import threading
import time
from ipaddress import ip_address, ip_network
from pathlib import Path

import pytest

from loreley_crawler.connectors.web.address_guard import (
    PROCESS_PENDING_DNS_THREADS,
    AddressDenied,
    AddressGuard,
    PendingDnsThreads,
    ResolutionFailed,
    WebNet,
)
from tests.connectors.web.transport_support import resolver, short_settings


def guard_for(*addresses: str, allow_loopback: bool = False, **settings: object) -> AddressGuard:
    net = WebNet(resolver({"site.test": addresses}), allow_loopback, PendingDnsThreads())
    return AddressGuard(short_settings(**settings), net)


def resolve(guard: AddressGuard, host: str = "site.test", remaining_secs: float = 5) -> list[str]:
    return [str(a) for a in guard.resolve(host, 80, remaining_secs=remaining_secs)]


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "127.255.255.254",
        "169.254.0.1",
        "169.254.169.254",
        "0.0.0.0",
        "0.255.255.255",
        "100.64.0.0",
        "100.100.100.200",
        "100.127.255.255",
        "224.0.0.1",
        "239.255.255.255",
        "255.255.255.255",
        "168.63.129.16",
        "192.0.0.0",
        "192.0.0.9",
        "192.0.0.192",
        "192.0.0.255",
        "::1",
        "::",
        "fe80::1",
        "fe80::1%1",
        "febf::1",
        "ff02::1",
        "fd00:ec2::254",
        "fd20:ce::254",
        "fd00:c1::a9fe:a9fe",
        # IPv4 射影・6to4・NAT64 に埋め込まれた、拒否する IPv4
        "::ffff:127.0.0.1",
        "::ffff:169.254.169.254",
        "2002:7f00:1::1",
        "2002:a9fe:a9fe::",
        "64:ff9b::127.0.0.1",
        "64:ff9b::a9fe:a9fe",
        # 埋め込みの取り出しをせず、範囲ごと拒否するもの
        "64:ff9b:1::1",
        "2001:0:4136:e378:8000:63bf:3fff:fdd2",
        "::10.0.0.1",
    ],
)
def test_denied_addresses(address: str) -> None:
    with pytest.raises(AddressDenied):
        resolve(guard_for(address))


@pytest.mark.parametrize(
    "address",
    [
        "10.0.0.1",
        "172.16.0.1",
        "192.168.1.1",
        "100.63.255.255",
        "100.128.0.0",
        "168.63.129.17",
        "192.0.1.0",
        "93.184.215.14",
        "fd00::1",
        "fd00:ec2::253",
        "fd12:3456::1",
        "2606:2800:21f::1",
        "::ffff:10.0.0.1",
        "2002:a00:1::1",
        "64:ff9b::10.0.0.1",
    ],
)
def test_private_and_public_addresses_are_allowed(address: str) -> None:
    assert resolve(guard_for(address)) == [str(ip_address(address))]


@pytest.mark.parametrize(
    ("network", "address"),
    [
        ("10.0.0.0/8", "10.1.2.3"),
        ("10.0.0.0/8", "::ffff:10.1.2.3"),
        ("10.0.0.0/8", "2002:a01:203::1"),
        ("10.0.0.0/8", "64:ff9b::10.1.2.3"),
        ("fd12::/16", "fd12::1"),
        ("2002::/16", "2002:a01:203::1"),
    ],
)
def test_denied_networks_apply_also_to_embedded_ipv4(network: str, address: str) -> None:
    guard = guard_for(address, denied_networks=(ip_network(network),))

    with pytest.raises(AddressDenied):
        resolve(guard)


def test_one_denied_address_denies_the_host() -> None:
    with pytest.raises(AddressDenied):
        resolve(guard_for("10.0.0.1", "127.0.0.1"))


@pytest.mark.parametrize("address", ["127.0.0.1", "::1", "::ffff:127.0.0.1"])
def test_loopback_can_be_allowed_for_tests(address: str) -> None:
    assert resolve(guard_for(address, allow_loopback=True))


@pytest.mark.parametrize("address", ["169.254.169.254", "0.0.0.0", "::", "fe80::1", "::10.0.0.1"])
def test_allowing_loopback_relaxes_nothing_else(address: str) -> None:
    with pytest.raises(AddressDenied):
        resolve(guard_for(address, allow_loopback=True))


def test_denied_networks_win_over_allowed_loopback() -> None:
    guard = guard_for(
        "127.0.0.1", allow_loopback=True, denied_networks=(ip_network("127.0.0.0/8"),)
    )

    with pytest.raises(AddressDenied):
        resolve(guard)


def test_loopback_is_denied_by_default() -> None:
    assert WebNet().allow_loopback is False


def test_keeps_the_resolver_order_without_duplicates() -> None:
    guard = guard_for("10.0.0.2", "fd00::1", "10.0.0.1", "10.0.0.2")

    assert resolve(guard) == ["10.0.0.2", "fd00::1", "10.0.0.1"]


def test_an_ip_literal_is_checked_without_resolving() -> None:
    def fail(host: str, port: int) -> list:
        raise AssertionError("resolved an IP literal")

    guard = AddressGuard(short_settings(), WebNet(fail, pending_dns_threads=PendingDnsThreads()))

    assert resolve(guard, "10.0.0.1") == ["10.0.0.1"]
    with pytest.raises(AddressDenied):
        resolve(guard, "127.0.0.1")


@pytest.mark.parametrize(
    ("error", "reason"),
    [(socket.gaierror(8, "nope"), "gaierror"), (UnicodeError("bad label"), "UnicodeError")],
)
def test_resolver_errors_are_reported_by_type_name(error: Exception, reason: str) -> None:
    def fail(host: str, port: int) -> list:
        raise error

    guard = AddressGuard(short_settings(), WebNet(fail, pending_dns_threads=PendingDnsThreads()))

    with pytest.raises(ResolutionFailed) as failure:
        resolve(guard)

    assert failure.value.reason == reason


def test_an_empty_answer_fails() -> None:
    with pytest.raises(ResolutionFailed):
        resolve(guard_for())


class HangingResolver:
    def __init__(self) -> None:
        self.release = threading.Event()
        self.num_calls = 0

    def __call__(self, host: str, port: int) -> list:
        self.num_calls += 1
        self.release.wait(5)
        return [(None, None, None, "", ("10.0.0.1", port))]


def wait_for_count(pending: PendingDnsThreads, count: int) -> None:
    deadline = time.monotonic() + 5
    while pending.count != count and time.monotonic() < deadline:
        time.sleep(0.01)
    assert pending.count == count


@pytest.mark.parametrize(
    ("dns_timeout_secs", "remaining_secs"), [(0.2, 5), (5, 0.2)], ids=["dns", "deadline"]
)
def test_resolution_is_bounded_by_the_shorter_wait(
    dns_timeout_secs: float, remaining_secs: float
) -> None:
    hanging = HangingResolver()
    pending = PendingDnsThreads()
    guard = AddressGuard(
        short_settings(dns_timeout_seconds=dns_timeout_secs),
        WebNet(hanging, pending_dns_threads=pending),
    )
    started_at = time.monotonic()

    with pytest.raises(ResolutionFailed):
        resolve(guard, remaining_secs=remaining_secs)

    assert 0.15 <= time.monotonic() - started_at < 1.2
    assert pending.count == 1
    hanging.release.set()
    wait_for_count(pending, 0)


def test_the_thread_limit_is_shared_between_guards_and_recovers() -> None:
    hanging = HangingResolver()
    pending = PendingDnsThreads()
    net = WebNet(hanging, pending_dns_threads=pending)
    settings = short_settings(dns_timeout_seconds=0.05, max_pending_dns_threads=2)
    first, second = AddressGuard(settings, net), AddressGuard(settings, net)

    for guard in (first, second):
        with pytest.raises(ResolutionFailed):
            resolve(guard)
    # 上限に達した後は、別の Connector(別の guard)でも新しいスレッドを始めない。
    with pytest.raises(ResolutionFailed, match="上限"):
        resolve(AddressGuard(settings, net))
    assert hanging.num_calls == 2

    hanging.release.set()
    wait_for_count(pending, 0)
    # 回復の確認は、高負荷でもスレッドの完了を待てる長さの guard で行う。
    recovered = AddressGuard(short_settings(max_pending_dns_threads=2), net)
    assert resolve(recovered) == ["10.0.0.1"]


def test_no_thread_is_started_after_the_deadline() -> None:
    hanging = HangingResolver()
    pending = PendingDnsThreads()
    guard = AddressGuard(short_settings(), WebNet(hanging, pending_dns_threads=pending))

    with pytest.raises(ResolutionFailed):
        resolve(guard, remaining_secs=0)

    assert (hanging.num_calls, pending.count) == (0, 0)


def test_the_default_counter_is_one_per_process() -> None:
    assert WebNet().pending_dns_threads is PROCESS_PENDING_DNS_THREADS
    assert WebNet().pending_dns_threads is WebNet().pending_dns_threads


def test_a_hanging_resolution_does_not_delay_process_exit() -> None:
    """CW-U-23: 戻らない `getaddrinfo` があっても、プロセスは終了できる。"""
    script = (
        "import time\n"
        "from loreley_crawler.connectors.web.address_guard import "
        "AddressGuard, ResolutionFailed, WebNet\n"
        "from loreley_crawler.connectors.web.settings import WebSettings\n"
        "guard = AddressGuard(WebSettings(dns_timeout_seconds=1), "
        "WebNet(lambda host, port: time.sleep(20)))\n"
        "try:\n"
        "    guard.resolve('slow.test', 80, remaining_secs=0.1)\n"
        "except ResolutionFailed:\n"
        "    print('gave up')\n"
    )
    source_root = Path(__file__).parents[3] / "src"

    completed = subprocess.run(
        [sys.executable, "-c", script],
        env=os.environ | {"PYTHONPATH": str(source_root)},
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert (completed.returncode, completed.stdout) == (0, "gave up\n")
