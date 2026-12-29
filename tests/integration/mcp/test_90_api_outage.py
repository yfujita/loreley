"""`api` の停止中は Tool がエラーを返し、`mcp` は healthy のままで、`api` が戻れば回復する。"""

import os

import pytest

from conftest import Corpus
from support import (
    ALLOW_COMPOSE_CONTROL_ENV,
    McpUser,
    error_text,
    is_healthy,
    start_service_and_wait_healthy,
    stop_service,
)


@pytest.mark.skipif(
    os.environ.get(ALLOW_COMPOSE_CONTROL_ENV) != "1",
    reason=f"{ALLOW_COMPOSE_CONTROL_ENV}=1 でないため、コンテナの停止・起動は行わない",
)
def test_tools_fail_while_api_is_down_and_recover_afterwards(corpus: Corpus, user: McpUser) -> None:
    calls = [
        ("search_documents", {"query": "経費"}),
        ("get_document", {"document_id": corpus.expense_id}),
        ("list_sources", {}),
    ]

    stop_service("api")
    try:
        for name, arguments in calls:
            result = user.call_tool(name, arguments)
            assert result.is_error is True
            assert "The search service could not complete the request." in error_text(result)
        assert is_healthy("mcp")
    finally:
        start_service_and_wait_healthy("api")

    user.wait_until_ready()
    for name, arguments in calls:
        user.call_successfully(name, arguments)
