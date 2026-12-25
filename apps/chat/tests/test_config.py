import pytest

from loreley_chat.config import ConfigError, load_config

SENTINEL = "sentinel-value"
NAMES = (
    "HOST",
    "PORT",
    "LOG_LEVEL",
    "MCP_URL",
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
