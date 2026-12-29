"""本番用の compose(deploy/compose/compose.yaml)の、認証の設定と公開範囲を確かめる。

どちらも、欠けても起動と結合テスト(専用の上書き設定を重ねる)は成功するので、ファイルを直接読む。
標準ライブラリに YAML パーサがないので、行単位で読む(サービスは 2 スペース、キーは 4 スペースの
インデント)。書き方を変えて読めなくなったときは、このテストの読み方を直す。
"""

import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
COMPOSE_PATH = REPOSITORY_ROOT / "deploy" / "compose" / "compose.yaml"


def read_services(lines: list[str]) -> dict[str, dict[str, list[str]]]:
    """サービス名から、キー(`environment`・`ports` など)と、その下の行への対応を返す。"""
    services: dict[str, dict[str, list[str]]] = {}
    in_services = False
    for line in lines:
        code = line.split("#", 1)[0].rstrip()
        if not code:
            continue
        indent = len(code) - len(code.lstrip(" "))
        if indent == 0:
            in_services = code == "services:"
        elif not in_services:
            continue
        elif indent == 2:
            keys = services.setdefault(code.strip().removesuffix(":"), {})
        elif indent == 4:
            items = keys.setdefault(code.strip().split(":", 1)[0], [])
        else:
            items.append(code.strip())
    return services


SERVICES = read_services(COMPOSE_PATH.read_text(encoding="utf-8").splitlines())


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


if __name__ == "__main__":
    unittest.main()
