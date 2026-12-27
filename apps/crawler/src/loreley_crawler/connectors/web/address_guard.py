"""名前解決と、接続先のアドレスの検査(Web 設計書 4.2・7.4。CW-K-17・23・29、CW-P-41・46)。

ホストは 1 回だけ解決し、得たアドレスを**すべて**検査する。接続する側は、ここが返したアドレスに
直接接続する(解決を 2 回しない。DNS の再束縛を防ぐ)。
"""

import socket
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv4Network, IPv6Address, IPv6Network, ip_address

from loreley_crawler.connectors.interface import RESOURCE_EXHAUSTED_ERRNOS
from loreley_crawler.connectors.web.settings import IpNetwork, WebSettings

type IpAddress = IPv4Address | IPv6Address
type AddrInfo = tuple[object, object, object, str, tuple]
type Resolve = Callable[[str, int], Sequence[AddrInfo]]

# 固定の拒否範囲。設定で外せない(CW-K-23)。プライベート IP は拒否しない(CW-K-12)。
_DENIED_IPV4 = tuple(
    IPv4Network(network)
    for network in (
        "127.0.0.0/8",  # ループバック
        "169.254.0.0/16",  # リンクローカル(クラウドのメタデータ)
        "0.0.0.0/8",  # Linux では 0.0.0.0 が自分自身に届く
        "100.64.0.0/10",  # 共有アドレス(100.100.100.200 はメタデータ)
        "224.0.0.0/4",  # マルチキャスト
        "255.255.255.255/32",  # ブロードキャスト
        "168.63.129.16/32",  # Azure の virtual public IP
        "192.0.0.0/24",  # IETF Protocol Assignments(192.0.0.192 は旧 Oracle のメタデータ)
    )
)
_DENIED_IPV6 = tuple(
    IPv6Network(network)
    for network in (
        "::1/128",  # ループバック
        "::/128",  # 未指定
        "fe80::/10",  # リンクローカル
        "ff00::/8",  # マルチキャスト
        "fd00:ec2::254/128",  # AWS のメタデータ
        "fd20:ce::254/128",  # GCP のメタデータ
        "fd00:c1::a9fe:a9fe/128",  # OCI のメタデータ
        # 次の 3 つは、埋め込まれた IPv4 の取り出しを誤りうるので、範囲ごと拒否する(CW-P-41)。
        "64:ff9b:1::/48",  # ローカル用の NAT64
        "2001::/32",  # Teredo
        "::/96",  # IPv4 互換(廃止)
    )
)
_NAT64_WELL_KNOWN = IPv6Network("64:ff9b::/96")


class AddressDenied(Exception):
    """解決したアドレスに、接続を拒否する範囲のものがある。"""


class ResolutionFailed(Exception):
    """名前を解決できない。`reason` は型名などで、ホスト名を含まない。

    `is_resource_exhausted` は、ホストではなく Crawler の側の資源が足りないとき。
    """

    def __init__(self, reason: str, *, is_resource_exhausted: bool = False) -> None:
        super().__init__(reason)
        self.reason = reason
        self.is_resource_exhausted = is_resource_exhausted


class PendingDnsThreads:
    """`getaddrinfo` が戻っていないスレッドの数。

    スレッドは要求の期限や Connector の `close` の後も残るので、プロセス全体で 1 つの
    `PROCESS_PENDING_DNS_THREADS` を共有する(Connector ごとに数えると、クロールのたびに増えうる)。
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._count = 0

    @property
    def count(self) -> int:
        with self._lock:
            return self._count

    def try_add(self, *, limit: int) -> bool:
        with self._lock:
            if self._count >= limit:
                return False
            self._count += 1
            return True

    def remove(self) -> None:
        with self._lock:
            self._count -= 1


PROCESS_PENDING_DNS_THREADS = PendingDnsThreads()


def _getaddrinfo(host: str, port: int) -> Sequence[AddrInfo]:
    return socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)


@dataclass(frozen=True)
class WebNet:
    """通信の部品の差し替え口(設計 12.4 の `web_net`)。本番は既定のまま使う。

    `allow_loopback` はテスト用の HTTP サーバ(127.0.0.1)に接続するためのもので、環境変数や
    `connector_config` からは指定できない。緩めるのはループバックだけ(`denied_networks` は効く)。
    """

    resolve: Resolve = _getaddrinfo
    allow_loopback: bool = False
    pending_dns_threads: PendingDnsThreads = field(
        default_factory=lambda: PROCESS_PENDING_DNS_THREADS
    )


class AddressGuard:
    def __init__(self, settings: WebSettings, net: WebNet) -> None:
        self._dns_timeout_secs = settings.dns_timeout_seconds
        self._max_pending_dns_threads = settings.max_pending_dns_threads
        self._denied_networks = settings.denied_networks
        self._net = net

    def resolve(self, host: str, port: int, *, remaining_secs: float) -> tuple[IpAddress, ...]:
        """接続してよいアドレスを、OS が返した順に返す。

        1 つでも拒否の範囲に当たれば `AddressDenied`(許可と拒否が混在する解決結果で、許可の側に
        接続できてしまわないようにする)。
        """
        literal = _parse_ip_literal(host)
        addresses = (literal,) if literal is not None else self._lookup(host, port, remaining_secs)
        if any(self._is_denied(address) for address in addresses):
            raise AddressDenied
        return addresses

    def _lookup(self, host: str, port: int, remaining_secs: float) -> tuple[IpAddress, ...]:
        timeout_secs = min(self._dns_timeout_secs, remaining_secs)
        if timeout_secs <= 0:
            raise ResolutionFailed("名前解決の期限切れ")
        pending = self._net.pending_dns_threads
        if not pending.try_add(limit=self._max_pending_dns_threads):
            raise ResolutionFailed(
                "名前解決のスレッドが上限に達している", is_resource_exhausted=True
            )

        answers: list[Sequence[AddrInfo] | Exception] = []
        done = threading.Event()
        resolve = self._net.resolve

        def lookup() -> None:
            try:
                answers.append(resolve(host, port))
            except Exception as error:
                answers.append(error)
            finally:
                pending.remove()
                done.set()

        # `ThreadPoolExecutor` は使わない。そのスレッドは、`getaddrinfo` が戻るまでプロセスの
        # 終了を待たせる(CW-U-23)。
        thread = threading.Thread(target=lookup, name="web-dns", daemon=True)
        try:
            thread.start()
        except RuntimeError:
            pending.remove()
            raise ResolutionFailed(
                "名前解決のスレッドを開始できない", is_resource_exhausted=True
            ) from None

        if not done.wait(timeout_secs):
            raise ResolutionFailed("名前解決の期限切れ")
        answer = answers[0]
        if isinstance(answer, Exception):
            raise ResolutionFailed(
                type(answer).__name__, is_resource_exhausted=_is_out_of_resources(answer)
            )
        addresses = tuple(dict.fromkeys(ip_address(info[4][0]) for info in answer))
        if not addresses:
            raise ResolutionFailed("解決結果が空")
        return addresses

    def _is_denied(self, address: IpAddress) -> bool:
        if self._is_denied_as_is(address):
            return True
        embedded = _embedded_ipv4(address)
        return embedded is not None and self._is_denied_as_is(embedded)

    def _is_denied_as_is(self, address: IpAddress) -> bool:
        if _is_in(address, self._denied_networks):
            return True
        if self._net.allow_loopback and address.is_loopback:
            return False
        return _is_in(address, _DENIED_IPV4 if address.version == 4 else _DENIED_IPV6)


def _is_out_of_resources(error: Exception) -> bool:
    # `gaierror` の `errno` は `EAI_*` の値で、OS の errno と数値が重なりうるので、分けて比べる。
    if isinstance(error, socket.gaierror):
        return error.errno == socket.EAI_MEMORY
    if isinstance(error, MemoryError):
        return True
    return isinstance(error, OSError) and error.errno in RESOURCE_EXHAUSTED_ERRNOS


def _parse_ip_literal(host: str) -> IpAddress | None:
    # `127.1` や `2130706433` のような表記はここでは解釈せず、`getaddrinfo` の結果を検査する。
    try:
        return ip_address(host)
    except ValueError:
        return None


def _embedded_ipv4(address: IpAddress) -> IPv4Address | None:
    """IPv4 の宛先に届く IPv6(射影・6to4・NAT64 の既知の接頭辞)から、その IPv4 を取り出す。"""
    if not isinstance(address, IPv6Address):
        return None
    if address in _NAT64_WELL_KNOWN:
        return IPv4Address(int(address) & 0xFFFF_FFFF)
    return address.ipv4_mapped or address.sixtofour


def _is_in(address: IpAddress, networks: Sequence[IpNetwork]) -> bool:
    return any(address in network for network in networks)
