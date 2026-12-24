"""LLM の応答を待っている間の停止(arch 7.7「停止時」)。実際のスレッドと HTTP クライアントを使う。"""

import io
import threading
from collections.abc import Callable, Iterator
from contextlib import ExitStack
from dataclasses import dataclass

import pytest

from loreley_indexer.common.log_setup import configure_logging
from loreley_indexer.documents.summarization import (
    Summarization,
    SummarizationConfig,
    create_summarization,
    worker,
)
from loreley_indexer.infrastructure.llm import OpenAICompatibleConfig, OpenAICompatibleLlmClient
from loreley_indexer.infrastructure.opensearch import StoreJobsReader
from tests.documents.summarization.conftest import seed_pending
from tests.fakes.clock import FixedClock
from tests.fakes.in_memory_search_index import InMemorySearchIndex
from tests.fakes.in_memory_store import InMemoryStore
from tests.fakes.waiting import wait_until
from tests.infrastructure.llm.chat_stub import ChatReply, ChatStub, chat_stub, completion_body

pytestmark = pytest.mark.usefixtures("restore_logging")


@dataclass
class WaitingWorker:
    """1 件目の文書の応答を待っているワーカー。2 件目(`doc-2`)は依頼されたまま残る。"""

    summarization: Summarization
    client: OpenAICompatibleLlmClient
    thread: threading.Thread
    stub: ChatStub
    release: threading.Event
    stop_requested: threading.Event
    log: io.StringIO
    search_index: InMemorySearchIndex

    def status_of(self, document_id: str) -> str:
        return self.search_index.source_of(document_id)["summary_status"]

    def stop_in_background(self) -> threading.Thread:
        """停止を要求し、停止の要請が伝わってから戻る。"""
        stopper = threading.Thread(target=self.summarization.stop, daemon=True)
        stopper.start()
        assert self.stop_requested.wait(5)
        return stopper


def summary_thread() -> threading.Thread:
    [thread] = [t for t in threading.enumerate() if t.name == "summary-worker-0" and t.is_alive()]
    return thread


@pytest.fixture
def make_waiting_worker(
    config: SummarizationConfig,
    search_index: InMemorySearchIndex,
    jobs_store: InMemoryStore,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Callable[..., WaitingWorker]]:
    log = io.StringIO()
    configure_logging(level="DEBUG", secrets=[], stream=log)
    release = threading.Event()
    started: list[WaitingWorker] = []

    with ExitStack() as cleanup:

        def make(status: int = 200, timeout_seconds: float = 5.0) -> WaitingWorker:
            reply = ChatReply(status=status, body=completion_body("SENTINEL-SUMMARY"), hold=release)
            stub = cleanup.enter_context(chat_stub(lambda: reply))
            client = OpenAICompatibleLlmClient(
                OpenAICompatibleConfig(
                    base_url=stub.base_url,
                    model="m",
                    api_key="SENTINEL-API-KEY",
                    timeout_seconds=timeout_seconds,
                    max_completion_tokens=10,
                )
            )
            cleanup.callback(client.close)
            summarization = create_summarization(
                config,
                search_index=search_index,
                jobs=StoreJobsReader(jobs_store),
                llm=client,
                clock=FixedClock(),
            )
            stop_requested = threading.Event()
            close_requests = summarization.requests.close

            def close_and_signal() -> None:  # 停止の要請のイベントを立てた後に呼ばれる
                close_requests()
                stop_requested.set()

            monkeypatch.setattr(summarization.requests, "close", close_and_signal)
            for document_id in ("doc-1", "doc-2"):
                seed_pending(search_index, document_id, content="SENTINEL-BODY")
                summarization.requests.submit(document_id)
            summarization.workers.start()
            assert wait_until(lambda: stub.requests)
            waiting = WaitingWorker(
                summarization=summarization,
                client=client,
                thread=summary_thread(),
                stub=stub,
                release=release,
                stop_requested=stop_requested,
                log=log,
                search_index=search_index,
            )
            started.append(waiting)
            return waiting

        yield make

        # テストが途中で失敗しても、ワーカーのスレッドを残さない。
        release.set()
        for waiting in started:
            waiting.summarization.stop()
            waiting.thread.join(10)
            assert not waiting.thread.is_alive()


def test_a_response_that_arrives_while_stopping_is_written_and_nothing_else_is_called(
    make_waiting_worker,
) -> None:
    waiting: WaitingWorker = make_waiting_worker()
    stopper = waiting.stop_in_background()

    waiting.release.set()
    stopper.join(5)

    assert not waiting.thread.is_alive()
    assert waiting.status_of("doc-1") == "generated"
    assert waiting.status_of("doc-2") == "pending"
    assert len(waiting.stub.requests) == 1
    assert "SENTINEL" not in waiting.log.getvalue()


def test_a_failure_that_arrives_while_stopping_is_not_retried(make_waiting_worker) -> None:
    waiting: WaitingWorker = make_waiting_worker(status=500)
    stopper = waiting.stop_in_background()

    waiting.release.set()
    stopper.join(5)

    assert not waiting.thread.is_alive()
    assert waiting.status_of("doc-1") == "pending"
    assert waiting.status_of("doc-2") == "pending"
    assert len(waiting.stub.requests) == 1
    assert "status=500" in waiting.log.getvalue()
    assert "SENTINEL" not in waiting.log.getvalue()


def test_closing_the_client_after_the_stop_gave_up_waiting_leaves_the_document_pending(
    make_waiting_worker, monkeypatch: pytest.MonkeyPatch
) -> None:
    """停止の待ちを超えると、スレッドが応答を待ったままクライアントが閉じられる。

    閉じても読み込みはすぐには戻らない。データの到着かタイムアウトで失敗として戻る
    (失敗の種別は OS によって異なる)。
    """
    monkeypatch.setattr(worker, "STOP_JOIN_TIMEOUT_SECONDS", 0.05)
    waiting: WaitingWorker = make_waiting_worker(timeout_seconds=1.0)

    waiting.summarization.stop()
    assert waiting.thread.is_alive()
    waiting.client.close()
    waiting.release.set()
    waiting.thread.join(5)

    assert not waiting.thread.is_alive()
    assert waiting.status_of("doc-1") == "pending"
    assert waiting.status_of("doc-2") == "pending"
    assert len(waiting.stub.requests) == 1
    output = waiting.log.getvalue()
    assert "summary generation failed: document_id=doc-1" in output
    assert "summary processing failed" not in output  # 例外はワーカーまで漏れない
    assert "SENTINEL" not in output
    assert "Traceback" not in output
