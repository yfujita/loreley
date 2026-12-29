import pytest

from loreley_chat.config import ConfigError, load_config

SENTINEL = "sentinel-value"
NAMES = (
    "HOST",
    "PORT",
    "LOG_LEVEL",
    "MCP_URL",
    "AUTH_API_URL",
    "PUBLIC_ORIGIN",
    "ENABLED",
    "LLM_BASE_URL",
    "LLM_API_KEY",
    "LLM_MODEL",
    "LLM_REASONING_EFFORT",
    "LLM_MAX_CALLS",
)


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in NAMES:
        monkeypatch.delenv(f"LORELEY_CHAT_{name}", raising=False)
    monkeypatch.setenv("LORELEY_CHAT_MCP_URL", "http://mcp:8003/mcp")
    monkeypatch.setenv("LORELEY_CHAT_AUTH_API_URL", "http://api:8080")


def set_env(monkeypatch: pytest.MonkeyPatch, **values: str) -> None:
    for name, value in values.items():
        monkeypatch.setenv(f"LORELEY_CHAT_{name}", value)


def enable(monkeypatch: pytest.MonkeyPatch, **values: str) -> None:
    defaults = {
        "ENABLED": "true",
        "LLM_BASE_URL": "https://api.example.test/v1/",
        "LLM_MODEL": "m",
    }
    set_env(monkeypatch, **defaults | values)


def test_defaults_are_disabled() -> None:
    config = load_config()

    assert (config.host, config.port, config.log_level) == ("127.0.0.1", 8004, "INFO")
    assert config.mcp_url == "http://mcp:8003/mcp"
    assert (config.auth_api_url, config.public_origin) == ("http://api:8080", "")
    assert config.llm is None


def test_the_llm_settings_are_not_validated_while_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_env(monkeypatch, ENABLED="false", LLM_BASE_URL="not a url", LLM_API_KEY="鍵")

    assert load_config().llm is None


def test_the_enabled_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    enable(monkeypatch, LLM_API_KEY=SENTINEL, LLM_REASONING_EFFORT="low", LLM_MAX_CALLS="3")

    llm = load_config().llm

    assert llm is not None
    assert (llm.base_url, llm.model, llm.api_key) == (
        "https://api.example.test/v1",
        "m",
        SENTINEL,
    )
    assert (llm.reasoning_effort, llm.max_calls, llm.host) == ("low", 3, "api.example.test")
    assert SENTINEL not in repr(load_config())


def test_the_api_key_may_be_empty_and_the_host_keeps_the_port(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    enable(monkeypatch, LLM_BASE_URL="http://[::1]:11434/v1")

    llm = load_config().llm

    assert llm is not None
    assert (llm.api_key, llm.host, llm.max_calls) == ("", "[::1]:11434", 20)


@pytest.mark.parametrize(
    ("values", "error"),
    [
        ({"LLM_BASE_URL": ""}, "llm_base_url_missing"),
        ({"LLM_BASE_URL": f"ftp://{SENTINEL}"}, "llm_base_url_invalid"),
        ({"LLM_BASE_URL": f"http://user:{SENTINEL}@host/v1"}, "llm_base_url_invalid"),
        ({"LLM_BASE_URL": f"http://{SENTINEL}/v1?"}, "llm_base_url_invalid"),
        ({"LLM_BASE_URL": f"http://{SENTINEL}/v1#a"}, "llm_base_url_invalid"),
        ({"LLM_BASE_URL": f"http://{SENTINEL} /v1"}, "llm_base_url_invalid"),
        ({"LLM_BASE_URL": f"http://{SENTINEL}:0/v1"}, "llm_base_url_invalid"),
        ({"LLM_BASE_URL": "http://" + "a" * 64}, "llm_base_url_invalid"),
        ({"LLM_MODEL": " "}, "llm_model_missing"),
        ({"LLM_API_KEY": f"{SENTINEL} "}, "llm_api_key_invalid"),
        ({"LLM_API_KEY": f"{SENTINEL}鍵"}, "llm_api_key_invalid"),
        ({"LLM_MAX_CALLS": "2"}, "llm_max_calls"),
        ({"LLM_MAX_CALLS": "101"}, "llm_max_calls"),
    ],
)
def test_an_invalid_llm_setting_fails_without_showing_the_value(
    monkeypatch: pytest.MonkeyPatch, values: dict[str, str], error: str
) -> None:
    enable(monkeypatch, **values)

    with pytest.raises(ConfigError, match=error) as raised:
        load_config()

    assert SENTINEL not in str(raised.value)
    assert raised.value.__context__ is None


def test_the_mcp_url_is_required_even_while_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LORELEY_CHAT_MCP_URL")

    with pytest.raises(ConfigError, match="mcp_url: missing"):
        load_config()


@pytest.mark.parametrize(
    "url",
    [
        "",
        f"https://{SENTINEL}/mcp",
        f"http://{SENTINEL}",
        f"http://user@{SENTINEL}/mcp",
        f"http://{SENTINEL}/mcp?a=1",
        f"http://{SENTINEL}/mcp#a",
        f"http://{SENTINEL}/m cp",
        f"http://{SENTINEL}/mcp\n",
        f"http://{SENTINEL}:99999/mcp",
        "http:///mcp",
    ],
)
def test_an_invalid_mcp_url_fails_without_showing_the_value(
    monkeypatch: pytest.MonkeyPatch, url: str
) -> None:
    set_env(monkeypatch, MCP_URL=url)

    with pytest.raises(ConfigError, match="mcp_url: url_invalid") as raised:
        load_config()

    assert SENTINEL not in str(raised.value)


@pytest.mark.parametrize("host", ["", " "])
def test_an_empty_host_fails(monkeypatch: pytest.MonkeyPatch, host: str) -> None:
    set_env(monkeypatch, HOST=host)

    with pytest.raises(ConfigError, match="host: host_empty"):
        load_config()


def test_the_indexer_settings_are_not_inherited(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LORELEY_INDEXER_LLM_API_KEY", SENTINEL)
    enable(monkeypatch)

    llm = load_config().llm

    assert llm is not None
    assert llm.api_key == ""


def test_the_auth_api_url_is_required_even_while_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("LORELEY_CHAT_AUTH_API_URL")

    with pytest.raises(ConfigError, match="auth_api_url: missing"):
        load_config()


def test_the_trailing_slash_of_the_auth_api_url_is_removed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_env(monkeypatch, AUTH_API_URL="http://api:8080/")

    assert load_config().auth_api_url == "http://api:8080"


@pytest.mark.parametrize(
    "url",
    [
        "",
        f"https://{SENTINEL}",
        f"http://{SENTINEL}/api",
        f"http://user@{SENTINEL}",
        f"http://{SENTINEL}?a=1",
        f"http://{SENTINEL}#a",
        f"http://{SENTINEL} ",
        f"http://{SENTINEL}:99999",
        f"http://{SENTINEL}:0",
        "http://",
    ],
)
def test_an_invalid_auth_api_url_fails_without_showing_the_value(
    monkeypatch: pytest.MonkeyPatch, url: str
) -> None:
    set_env(monkeypatch, AUTH_API_URL=url)

    with pytest.raises(ConfigError, match="auth_api_url: url_invalid") as raised:
        load_config()

    assert SENTINEL not in str(raised.value)


# `api` の単体テストと同じ表(認証・認可設計書 9.1)。2 つの正規化は同じ結果になる必要がある。
@pytest.mark.parametrize(
    ("value", "normalized"),
    [
        ("", ""),
        ("https://loreley.example.com", "https://loreley.example.com"),
        ("HTTPS://Loreley.Example.com", "https://loreley.example.com"),
        ("https://loreley.example.com/", "https://loreley.example.com"),
        ("https://loreley.example.com:443", "https://loreley.example.com"),
        ("https://loreley.example.com:443/", "https://loreley.example.com"),
        ("https://loreley.example.com:8443", "https://loreley.example.com:8443"),
        ("https://xn--eckwd4c7c.example", "https://xn--eckwd4c7c.example"),
        ("https://192.0.2.1", "https://192.0.2.1"),
        ("https://[2001:DB8::1]:8443", "https://[2001:db8::1]:8443"),
        ("https://loreley.example.com:08443", "https://loreley.example.com:8443"),
    ],
)
def test_the_public_origin_is_normalized(
    monkeypatch: pytest.MonkeyPatch, value: str, normalized: str
) -> None:
    set_env(monkeypatch, PUBLIC_ORIGIN=value)

    assert load_config().public_origin == normalized


@pytest.mark.parametrize(
    "value",
    [
        "http://loreley.example.com",
        "loreley.example.com",
        "https://",
        "https:///",
        "https://:8443",
        "https://loreley.example.com//",
        "https://loreley.example.com/app",
        "https://loreley.example.com?a=1",
        "https://loreley.example.com?",
        "https://loreley.example.com#a",
        "https://user@loreley.example.com",
        "https://user:password@loreley.example.com",
        " https://loreley.example.com",
        "https://loreley.example.com ",
        "https://loreley example.com",
        "https://loreley.example.com\n",
        "https://loreley.example.com\t",
        "https://*.example.com",
        "https://[abc]",
        "https://[::1]x",
        "*",
        "https://loreley.example.com:0",
        "https://loreley.example.com:65536",
        "https://loreley.example.com:",
        "https://loreley.example.com:abc",
        "https://社内.example",
        # 小文字にすると ASCII の `k` になる文字(U+212A)。
        "https://\u212a.example",
    ],
)
def test_an_invalid_public_origin_is_a_config_error(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    set_env(monkeypatch, PUBLIC_ORIGIN=value)

    with pytest.raises(ConfigError, match="public_origin: origin_invalid"):
        load_config()
