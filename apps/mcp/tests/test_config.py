import pytest

from loreley_mcp.config import ConfigError, load_config

SENTINEL = "sentinel-value"


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("HOST", "PORT", "LOG_LEVEL", "ALLOWED_ORIGINS", "ALLOWED_HOSTS"):
        monkeypatch.delenv(f"LORELEY_MCP_{name}", raising=False)
    monkeypatch.setenv("LORELEY_MCP_SEARCH_API_URL", "http://api:8080")


def test_defaults() -> None:
    config = load_config()

    assert (config.host, config.port, config.log_level) == ("127.0.0.1", 8003, "INFO")
    assert config.search_api_url == "http://api:8080"
    assert config.allowed_origins == ()
    assert config.allowed_hosts == ()


def test_the_log_level_is_case_insensitive(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LORELEY_MCP_LOG_LEVEL", "debug")

    assert load_config().log_level == "DEBUG"


def test_the_trailing_slash_of_the_search_api_url_is_removed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LORELEY_MCP_SEARCH_API_URL", "http://api:8080/")

    assert load_config().search_api_url == "http://api:8080"


def test_allowed_origins_are_split_and_stripped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "LORELEY_MCP_ALLOWED_ORIGINS",
        " http://localhost:* , https://app.example.test,http://[::1]:3000",
    )

    assert load_config().allowed_origins == (
        "http://localhost:*",
        "https://app.example.test",
        "http://[::1]:3000",
    )


def test_the_search_api_url_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LORELEY_MCP_SEARCH_API_URL")

    with pytest.raises(ConfigError, match="search_api_url: missing"):
        load_config()


@pytest.mark.parametrize(
    "url",
    [
        f"https://{SENTINEL}",
        f"http://{SENTINEL}/api",
        f"http://{SENTINEL}?a=1",
        f"http://{SENTINEL}#a",
        f"http://user:{SENTINEL}@api",
        f"http://{SENTINEL}:99999",
        f"http://{SENTINEL} ",
        "http://",
        "",
    ],
)
def test_an_invalid_search_api_url_fails_without_showing_the_value(
    monkeypatch: pytest.MonkeyPatch, url: str
) -> None:
    monkeypatch.setenv("LORELEY_MCP_SEARCH_API_URL", url)

    with pytest.raises(ConfigError, match="search_api_url: url_") as raised:
        load_config()

    assert SENTINEL not in str(raised.value)
    assert raised.value.__context__ is None


@pytest.mark.parametrize("host", ["", " ", "\t"])
def test_an_empty_host_fails(monkeypatch: pytest.MonkeyPatch, host: str) -> None:
    monkeypatch.setenv("LORELEY_MCP_HOST", host)

    with pytest.raises(ConfigError, match="host: host_empty"):
        load_config()


@pytest.mark.parametrize(
    "origins",
    [
        "*",
        f"{SENTINEL}",
        f"ftp://{SENTINEL}",
        f"http://{SENTINEL}/",
        f"http://{SENTINEL}/path",
        f"http://user@{SENTINEL}",
        f"http://{SENTINEL}:0",
        f"http://{SENTINEL}:65536",
        "http://*",
        f"http://{SENTINEL},",
    ],
)
def test_an_invalid_origin_fails_without_showing_the_value(
    monkeypatch: pytest.MonkeyPatch, origins: str
) -> None:
    monkeypatch.setenv("LORELEY_MCP_ALLOWED_ORIGINS", origins)

    with pytest.raises(ConfigError, match="allowed_origins: origin_format") as raised:
        load_config()

    assert SENTINEL not in str(raised.value)


@pytest.mark.parametrize("hosts", ["", " ", "\t"])
def test_blank_allowed_hosts_add_nothing(monkeypatch: pytest.MonkeyPatch, hosts: str) -> None:
    monkeypatch.setenv("LORELEY_MCP_ALLOWED_HOSTS", hosts)

    assert load_config().allowed_hosts == ()


def test_allowed_hosts_are_split_and_stripped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LORELEY_MCP_ALLOWED_HOSTS", " mcp:8003, [::1]:9000,localhost,a_b-c.test:* ")

    assert load_config().allowed_hosts == ("mcp:8003", "[::1]:9000", "localhost", "a_b-c.test:*")


@pytest.mark.parametrize(
    "hosts",
    [
        "*",
        "*:8003",
        f"*.{SENTINEL}",
        f"http://{SENTINEL}:8003",
        f"{SENTINEL}:8003/mcp",
        f"user@{SENTINEL}:8003",
        f"{SENTINEL}:0",
        f"{SENTINEL}:65536",
        f"{SENTINEL}:abc",
        f"{SENTINEL}:8003,",
        ",",
    ],
)
def test_an_invalid_allowed_host_fails_without_showing_the_value(
    monkeypatch: pytest.MonkeyPatch, hosts: str
) -> None:
    monkeypatch.setenv("LORELEY_MCP_ALLOWED_HOSTS", hosts)

    with pytest.raises(ConfigError, match="allowed_hosts: host_format") as raised:
        load_config()

    assert SENTINEL not in str(raised.value)
