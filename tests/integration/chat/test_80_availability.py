"""要求の大きさの上限と、Chat の設定の変更・無効・停止が、ほかの機能に影響しないこと。"""

from conftest import Corpus, requires_compose_control
from support import (
    LLM_HOST,
    LLM_MODEL,
    ChatUser,
    chat_status_is_reachable_with,
    container_id,
    docker,
    recreate_chat,
    stopped_service,
    stub_records,
    wait_healthy,
    wait_until,
)

QUESTION = "経費精算"
# Nginx が作り直した `chat` の新しいアドレスを引くまで(resolver の valid=10s)を含む上限。
STATUS_TIMEOUT_SECONDS = 30.0
ENABLED_STATUS = {"enabled": True, "llm_host": LLM_HOST, "llm_model": LLM_MODEL}


def wait_for_status(user: ChatUser, expected: dict) -> None:
    wait_until(
        lambda: chat_status_is_reachable_with(user, expected),
        f"状態が {expected} ",
        STATUS_TIMEOUT_SECONDS,
    )


def assert_search_works(corpus: Corpus, user: ChatUser) -> None:
    assert user.get("/search/").status_code == 200
    response = user.get("/api/search/v1/documents", q=QUESTION)
    assert response.status_code == 200
    assert corpus.expense_id in [item["document_id"] for item in response.json()["items"]]


def test_a_request_over_two_mebibytes_is_rejected(user: ChatUser) -> None:
    num_previous_records = len(stub_records())

    response = user.post_answer("a" * (2 * 1024 * 1024))

    assert response.status_code == 413
    assert len(stub_records()) == num_previous_records


@requires_compose_control
def test_the_previous_destination_is_refused_after_the_model_changes(
    corpus: Corpus, user: ChatUser
) -> None:
    num_previous_records = len(stub_records())
    try:
        recreate_chat({"LORELEY_IT_CHAT_LLM_MODEL": "loreley-it-stub-next"})
        wait_for_status(user, ENABLED_STATUS | {"llm_model": "loreley-it-stub-next"})

        response = user.post_answer(QUESTION)

        assert response.status_code == 409
        assert response.json()["error"]["code"] == "llm_destination_changed"
        assert len(stub_records()) == num_previous_records
    finally:
        recreate_chat({})
        wait_for_status(user, ENABLED_STATUS)


@requires_compose_control
def test_a_disabled_chat_calls_no_llm_and_leaves_the_search_working(
    corpus: Corpus, user: ChatUser
) -> None:
    num_previous_records = len(stub_records())
    disabled_status = {"enabled": False, "llm_host": None, "llm_model": None}
    try:
        recreate_chat({"LORELEY_IT_CHAT_ENABLED": "false"})
        wait_for_status(user, disabled_status)

        response = user.post_answer(QUESTION)

        assert response.status_code == 503
        assert response.json()["error"]["code"] == "chat_disabled"
        assert len(stub_records()) == num_previous_records
        assert_search_works(corpus, user)
    finally:
        recreate_chat({})
        wait_for_status(user, ENABLED_STATUS)


@requires_compose_control
def test_the_web_server_works_and_can_restart_while_chat_is_down(
    corpus: Corpus, user: ChatUser
) -> None:
    with stopped_service("chat"):
        # 停止の直後は、Nginx が覚えているアドレスへの接続が時間切れになり 504、名前が引けなくなれば 502。
        assert user.fetch_status().status_code in (502, 504)
        assert_search_works(corpus, user)

        docker("restart", container_id("web"))
        wait_healthy("web")

        assert_search_works(corpus, user)

    wait_for_status(user, ENABLED_STATUS)
