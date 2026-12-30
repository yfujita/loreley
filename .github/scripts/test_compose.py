"""本番用の compose(deploy/compose/compose.yaml)の、認証の設定・公開範囲・ネットワークの分離を確かめる。

どれも、欠けても起動と結合テスト(専用の上書き設定を重ねる)は成功するので、ファイルを直接読む。
標準ライブラリに YAML パーサがないので、行単位で読む(サービスは 2 スペース、キーは 4 スペースの
インデント)。書き方を変えて読めなくなったときは、このテストの読み方を直す。
"""

import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
COMPOSE_PATH = REPOSITORY_ROOT / "deploy" / "compose" / "compose.yaml"


def read_section(lines: list[str], section: str) -> dict[str, dict[str, list[str]]]:
    """`services` などの直下の名前から、そのキーと、値(同じ行の値と、下の行)への対応を返す。"""
    entries: dict[str, dict[str, list[str]]] = {}
    in_section = False
    for line in lines:
        code = line.split("#", 1)[0].rstrip()
        if not code:
            continue
        indent = len(code) - len(code.lstrip(" "))
        if indent == 0:
            in_section = code == f"{section}:"
        elif not in_section:
            continue
        elif indent == 2:
            keys = entries.setdefault(code.strip().removesuffix(":"), {})
        elif indent == 4:
            key, _, value = code.strip().partition(":")
            items = keys.setdefault(key, [])
            if value.strip():
                items.append(value.strip())
        else:
            items.append(code.strip())
    return entries


COMPOSE_LINES = COMPOSE_PATH.read_text(encoding="utf-8").splitlines()
SERVICES = read_section(COMPOSE_LINES, "services")
NETWORKS = read_section(COMPOSE_LINES, "networks")

# 認証・認可設計書 9.6 の表。認証のないサービス(backend)と、侵害されうるサービス(frontend)の両方に
# 入るのは api だけ。
EXPECTED_NETWORKS_OF_SERVICES = {
    "opensearch": {"backend"},
    "opensearch-init": {"backend"},
    "indexer": {"backend"},
    "crawler": {"backend"},
    "api": {"backend", "frontend"},
    "web": {"frontend"},
    "chat": {"frontend"},
    "mcp": {"frontend"},
}
SUBNET_PREFIX = "- subnet: "


def subnet_of(network: str) -> str:
    (subnet,) = [
        line.removeprefix(SUBNET_PREFIX)
        for line in NETWORKS[network]["ipam"]
        if line.startswith(SUBNET_PREFIX)
    ]
    return subnet


class ComposeTest(unittest.TestCase):
    def test_every_service_is_read(self) -> None:
        self.assertEqual(
            set(SERVICES),
            {"opensearch", "opensearch-init", "indexer", "crawler", "api", "mcp", "chat", "web"},
        )

    def test_api_receives_the_public_origin_and_the_initial_admin_password(self) -> None:
        environment = SERVICES["api"]["environment"]

        self.assertIn("LORELEY_API_PUBLIC_ORIGIN: ${LORELEY_PUBLIC_ORIGIN:-}", environment)
        self.assertIn(
            "LORELEY_API_INITIAL_ADMIN_PASSWORD: ${LORELEY_INITIAL_ADMIN_PASSWORD:-}",
            environment,
        )

    def test_chat_receives_the_public_origin(self) -> None:
        self.assertIn(
            "LORELEY_CHAT_PUBLIC_ORIGIN: ${LORELEY_PUBLIC_ORIGIN:-}",
            SERVICES["chat"]["environment"],
        )

    def test_only_web_and_mcp_are_published(self) -> None:
        # OpenSearch と Indexer には認証がない。`network_mode: host` も、ホストに公開するのと同じになる。
        published = {
            name for name, keys in SERVICES.items() if keys.keys() & {"ports", "network_mode"}
        }

        self.assertEqual(published, {"web", "mcp"})

    def test_every_service_joins_exactly_its_networks(self) -> None:
        # `networks` のないサービスは、Compose が暗黙の default に入れる。空の集合にして失敗させる。
        joined = {
            name: {item.removeprefix("- ") for item in keys.get("networks", [])}
            for name, keys in SERVICES.items()
        }

        self.assertEqual(joined, EXPECTED_NETWORKS_OF_SERVICES)

    def test_only_the_two_networks_without_ipv6_are_defined(self) -> None:
        self.assertEqual(set(NETWORKS), {"backend", "frontend"})
        for name, keys in NETWORKS.items():
            # IPv6 が付くと、Crawler の拒否範囲(IPv4 のサブネット)の外のアドレスができる。
            self.assertEqual(keys["enable_ipv6"], ["false"], name)
            # `internal: true` は外部への接続を止め、`name` は 2 つを 1 つにまとめられる。
            self.assertEqual(set(keys), {"enable_ipv6", "ipam"}, name)

    def test_the_crawler_refuses_the_subnets_of_both_networks(self) -> None:
        prefix = "LORELEY_CRAWLER_WEB_DENIED_NETWORKS: "
        (denied,) = [
            line.removeprefix(prefix)
            for line in SERVICES["crawler"]["environment"]
            if line.startswith(prefix)
        ]

        self.assertNotEqual(subnet_of("backend"), subnet_of("frontend"))
        self.assertEqual(denied.split(","), [subnet_of("backend"), subnet_of("frontend")])

    def test_chat_and_mcp_cannot_send_raw_packets_or_gain_privileges(self) -> None:
        for name in ("chat", "mcp"):
            self.assertEqual(SERVICES[name].get("cap_drop"), ["- NET_RAW"], name)
            self.assertEqual(
                SERVICES[name].get("security_opt"), ["- no-new-privileges:true"], name
            )
            self.assertNotIn("cap_add", SERVICES[name], name)
            self.assertNotIn("privileged", SERVICES[name], name)


if __name__ == "__main__":
    unittest.main()
