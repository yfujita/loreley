"""Web Connector の数値(仮値。設定可能。Web 設計書 3.3。CW-P-32)。"""

from dataclasses import dataclass
from ipaddress import IPv4Network, IPv6Network
from pathlib import PurePosixPath

KIB = 1024
MIB = 1024 * KIB

# `<版>` は設計書が決めていない。イメージには `--no-install-project` でアプリを入れる(パッケージの
# メタデータがない)ので、`pyproject.toml` の版(0.1.0)の主・副だけを定数で持つ。
DEFAULT_USER_AGENT = "Loreley-Crawler/0.1"
USER_AGENT_MAX_CHARS = 200
DENIED_NETWORKS_MAX_COUNT = 100

# `DocumentsSettings.max_raw_bytes` の既定値(20 MiB)と同じ。`connectors` は `documents` に依存
# できない(R5)ので値を持つ。実際の値は `config.py` が Crawler の `max_raw_bytes` で上書きする
# (`max_body_bytes` に環境変数はない。設計書 3.3)。そろっていることは `tests/` が確かめる。
DEFAULT_MAX_BODY_BYTES = 20 * MIB

type IpNetwork = IPv4Network | IPv6Network


@dataclass(frozen=True)
class WebSettings:
    """`WebConnectorType` の生成時に渡す。環境変数は `LORELEY_CRAWLER_WEB_` + 項目名の大文字。

    範囲は設計書 3.3 の表のとおり。違反は `ValueError`(メッセージは項目名と数値だけで、値を
    載せない。`config.py` が `ConfigError` にする)。

    - `user_agent`: 送る `User-Agent`(印字できる ASCII。ヘッダに制御文字を入れない)
    - `connect_timeout_seconds`: TCP 接続の待ち(複数アドレスを試すときは合計)
    - `read_timeout_seconds`: 受信が止まってからの待ち(1 回の受信ごと)
    - `request_deadline_seconds`: 1 要求の全体の期限
    - `dns_timeout_seconds`: 名前解決の待ち
    - `max_body_bytes`: 列挙で読む HTML の上限(Crawler の `max_raw_bytes`)
    - `ca_bundle_path`: 社内 CA の証明書(PEM)。システムの信頼ストアに追加する
    - `denied_networks`: 追加で拒否するアドレス範囲
    - `require_self_in_denied_networks`: 自分のアドレスが `denied_networks` に入らなければ起動しない
      (`config.py` が起動時に検査する。同梱の compose が有効にする)
    - `max_pending_dns_threads`: 期限切れの後も残る名前解決のスレッドの上限(プロセス全体で数える)
    """

    user_agent: str = DEFAULT_USER_AGENT
    connect_timeout_seconds: int = 10
    read_timeout_seconds: int = 30
    request_deadline_seconds: int = 120
    dns_timeout_seconds: int = 10
    max_redirects: int = 5
    retry_max_attempts: int = 3
    retry_backoff_initial_seconds: float = 1
    retry_backoff_max_seconds: float = 30
    retry_after_max_seconds: int = 120
    enumeration_retry_budget: int = 100
    crawl_delay_max_seconds: int = 30
    max_body_bytes: int = DEFAULT_MAX_BODY_BYTES
    robots_max_bytes: int = 512 * KIB
    content_cache_max_bytes: int = 32 * MIB
    ca_bundle_path: str | None = None
    denied_networks: tuple[IpNetwork, ...] = ()
    require_self_in_denied_networks: bool = False
    max_pending_dns_threads: int = 4

    def __post_init__(self) -> None:
        _check_user_agent(self.user_agent)
        _check_int("connect_timeout_seconds", self.connect_timeout_seconds, 1, 60)
        _check_int("read_timeout_seconds", self.read_timeout_seconds, 1, 300)
        _check_int("request_deadline_seconds", self.request_deadline_seconds, 10, 600)
        _check_int("dns_timeout_seconds", self.dns_timeout_seconds, 1, 60)
        _check_int("max_redirects", self.max_redirects, 0, 10)
        _check_int("retry_max_attempts", self.retry_max_attempts, 1, 5)
        _check_number("retry_backoff_initial_seconds", self.retry_backoff_initial_seconds, 0.1, 10)
        _check_number("retry_backoff_max_seconds", self.retry_backoff_max_seconds, 1, 120)
        _check_int("retry_after_max_seconds", self.retry_after_max_seconds, 1, 3600)
        _check_int("enumeration_retry_budget", self.enumeration_retry_budget, 0, 10_000)
        _check_int("crawl_delay_max_seconds", self.crawl_delay_max_seconds, 1, 600)
        _check_int("max_body_bytes", self.max_body_bytes, 1, None)
        _check_int("robots_max_bytes", self.robots_max_bytes, 64 * KIB, 4 * MIB)
        _check_int("content_cache_max_bytes", self.content_cache_max_bytes, 0, 512 * MIB)
        _check_ca_bundle_path(self.ca_bundle_path)
        _check_denied_networks(self.denied_networks)
        _check_int("max_pending_dns_threads", self.max_pending_dns_threads, 1, 32)


def _check_user_agent(user_agent: object) -> None:
    message = f"user_agent must be 1 to {USER_AGENT_MAX_CHARS} printable ASCII characters"
    if not isinstance(user_agent, str):
        raise ValueError(message)
    if not 1 <= len(user_agent) <= USER_AGENT_MAX_CHARS:
        raise ValueError(message)
    if not all(0x20 <= ord(char) <= 0x7E for char in user_agent):
        raise ValueError(message)


def _check_int(name: str, value: object, minimum: int, maximum: int | None) -> None:
    # `bool` は `int` の子だが、設定値としては誤り。
    is_int = isinstance(value, int) and not isinstance(value, bool)
    if is_int and value >= minimum and (maximum is None or value <= maximum):
        return
    if maximum is None:
        raise ValueError(f"{name} must be at least {minimum}")
    raise ValueError(f"{name} must be an integer between {minimum} and {maximum}")


def _check_number(name: str, value: object, minimum: float, maximum: float) -> None:
    # NaN は比較がすべて偽になるので、範囲の検査で落ちる。
    is_number = isinstance(value, int | float) and not isinstance(value, bool)
    if is_number and minimum <= value <= maximum:
        return
    raise ValueError(f"{name} must be a number between {minimum} and {maximum}")


def _check_ca_bundle_path(path: object) -> None:
    if path is None:
        return
    if isinstance(path, str) and PurePosixPath(path).is_absolute():
        return
    raise ValueError("ca_bundle_path must be an absolute path")


def _check_denied_networks(networks: object) -> None:
    if not isinstance(networks, tuple):
        raise ValueError("denied_networks must be a tuple of networks")
    if len(networks) > DENIED_NETWORKS_MAX_COUNT:
        raise ValueError(f"denied_networks must have at most {DENIED_NETWORKS_MAX_COUNT} networks")
    if not all(isinstance(network, IPv4Network | IPv6Network) for network in networks):
        raise ValueError("denied_networks must be a tuple of networks")
