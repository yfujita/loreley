"""全 Connector 実装が通る共通の契約テスト(interface 10章。CI-P-13)。

FS・Web の Connector と偽の Connector(`tests/fakes/fake_connector.py`)に、同じテストを流す。
偽の Connector が契約を守っていることで、`documents`・`crawl` のテストが偽の Connector に
頼れる。実装ごとの観点(エラー分類など)は `tests/connectors/filesystem/`・`web/` にある。

対応する観点: #5(`content_hash`・`size`)、#6(列挙の終端)、#9(取得)、#8(ストリーミング。
FS・Web)、#10・#11 の一部、#19(スキップの後の継続)。#1〜#4・#7・#20・#21 は `tests/documents/`。
"""

import gc
import hashlib
import weakref
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

from loreley_crawler.connectors.interface import (
    Connector,
    ConnectorError,
    DocumentRef,
    EnumerationSkip,
    ErrorCategory,
    ErrorScope,
)
from loreley_crawler.documents import DocumentFetcher, DocumentsSettings
from tests.connectors.filesystem.support import create_connector, drain, write_file
from tests.connectors.web import site_support as web_support
from tests.fakes.fake_connector import FakeConnector, enumeration_skip
from tests.fakes.fake_fs_ops import SCANDIR, ScriptedFsOps
from tests.fakes.session_stream import Completed, SessionStream, open_stream

CONTENTS = {"a.txt": b"alpha", "docs/b.md": b"# beta", "empty.txt": b""}


@dataclass(frozen=True)
class ContractSubject:
    name: str
    # `CONTENTS` の文書を列挙・取得できる Connector。
    create_connector: Callable[[], Connector]
    # 起点を読めず、列挙が失敗する(`Failed`)Connector。
    create_failing_connector: Callable[[], Connector]
    # `CONTENTS` の名前の文書の `external_id`。
    external_id: Callable[[str], str] = lambda name: name
    # 更新日時が分からない(None の)文書を返してよいか。
    may_omit_updated_at: bool = False

    def ref(self, name: str) -> DocumentRef:
        return DocumentRef(self.external_id(name), self.external_id(name))

    @property
    def contents(self) -> dict[str, bytes]:
        return {self.external_id(name): content for name, content in CONTENTS.items()}


def file_system_subject(tmp_path: Path) -> ContractSubject:
    for name, content in CONTENTS.items():
        write_file(tmp_path, name, content)

    def failing() -> Connector:
        fs = ScriptedFsOps()
        connector = create_connector(tmp_path, fs)
        fs.behavior.inject(SCANDIR, PermissionError(13, "denied"), key=str(tmp_path))
        return connector

    return ContractSubject("file_system", lambda: create_connector(tmp_path), failing)


def fake_subject() -> ContractSubject:
    failure = ConnectorError.of(ErrorCategory.ENUMERATION_INCOMPLETE, "unreadable")
    return ContractSubject(
        "fake",
        lambda: FakeConnector.of(CONTENTS),
        lambda: FakeConnector(
            [DocumentRef("a.txt", "a.txt"), failure],
            {"a.txt": FakeConnector.of(CONTENTS).documents["a.txt"]},
        ),
    )


def web_index(*names: str) -> web_support.Handler:
    """文書へのリンクを持つ起点。`noindex` なので、起点自身は文書にならない。"""
    return web_support.html(*names, head='<meta name="robots" content="noindex">')


def web_subject(web: web_support.Site, failing_web: web_support.Site) -> ContractSubject:
    return ContractSubject(
        "web",
        lambda: web_support.create_connector(web),
        lambda: web_support.create_connector(failing_web),
        external_id=lambda name: web.url(f"/{name}"),
        may_omit_updated_at=True,
    )


@pytest.fixture(params=["file_system", "fake", "web"])
def subject(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[ContractSubject]:
    if request.param == "file_system":
        yield file_system_subject(tmp_path)
        return
    if request.param == "fake":
        yield fake_subject()
        return

    pages = {
        f"/{name}": web_support.reply(content, content_type="text/plain")
        for name, content in CONTENTS.items()
    }
    failing_pages = {"/": web_support.error_status("403 Forbidden")}
    with (
        web_support.site({"/": web_index(*CONTENTS), **pages}) as web,
        web_support.site(failing_pages) as failing_web,
    ):
        yield web_subject(web, failing_web)


def external_ids(refs: list[DocumentRef]) -> set[str]:
    return {ref.external_id for ref in refs}


# --- #6 列挙の終端 ---


def test_the_enumeration_returns_every_document_and_then_completes(
    subject: ContractSubject,
) -> None:
    refs, terminal = drain(open_stream(subject.create_connector()))

    assert external_ids(refs) == set(subject.contents)
    assert terminal == Completed()


def test_next_after_completed_keeps_returning_completed(subject: ContractSubject) -> None:
    stream = open_stream(subject.create_connector())
    drain(stream)

    assert stream.next() == Completed()


def test_an_enumeration_that_cannot_list_everything_fails_instead_of_completing(
    subject: ContractSubject,
) -> None:
    stream = open_stream(subject.create_failing_connector())

    _, terminal = drain(stream)

    assert isinstance(terminal, ConnectorError)
    assert terminal.scope is ErrorScope.SOURCE
    # 失敗の後に続きを求めても、完了にはならない。
    with pytest.raises(ConnectorError):
        stream.next()


def test_closing_midway_never_turns_into_completion(subject: ContractSubject) -> None:
    stream = open_stream(subject.create_connector())
    first = stream.next()

    stream.close()

    assert isinstance(first, DocumentRef)
    with pytest.raises(RuntimeError):
        stream.next()


def test_the_connector_fetches_after_the_stream_is_closed_and_enumerates_again(
    subject: ContractSubject,
) -> None:
    connector = subject.create_connector()
    stream = open_stream(connector)
    ref = stream.next()
    stream.close()
    assert isinstance(ref, DocumentRef)

    assert connector.fetch(ref, 1024).content == subject.contents[ref.external_id]
    refs, terminal = drain(open_stream(connector))
    assert (external_ids(refs), terminal) == (set(subject.contents), Completed())


# --- #19 スキップの後の継続 ---


def fake_skipping_connector() -> Connector:
    return FakeConnector(
        [
            DocumentRef("a.txt", "a.txt"),
            enumeration_skip("docs"),
            DocumentRef("b", "b"),
            Completed(),
        ]
    )


def file_system_skipping_connector(tmp_path: Path) -> Connector:
    for name in ["a.txt", "b.txt", "docs/c.txt"]:
        write_file(tmp_path, name)
    fs = ScriptedFsOps()
    fs.behavior.inject(SCANDIR, PermissionError(13, "denied"), key=str(tmp_path / "docs"))
    return create_connector(tmp_path, fs)


# 起点以外の 1 件だけを列挙できず、ほかの文書(2 件)は列挙できる Connector。
@pytest.fixture(params=["file_system", "fake", "web"])
def skipping_connector(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[Connector]:
    if request.param == "file_system":
        yield file_system_skipping_connector(tmp_path)
        return
    if request.param == "fake":
        yield fake_skipping_connector()
        return

    pages = {
        "/": web_index("a.txt", "docs", "b.txt"),
        "/a.txt": web_support.reply(b"a", content_type="text/plain"),
        "/docs": web_support.error_status("403 Forbidden"),
        "/b.txt": web_support.reply(b"b", content_type="text/plain"),
    }
    with web_support.site(pages) as web:
        yield web_support.create_connector(web)


def test_the_enumeration_continues_after_a_skip_and_completes(
    skipping_connector: Connector,
) -> None:
    stream = open_stream(skipping_connector)
    items = []
    while (item := stream.next()) != Completed():
        items.append(item)

    skips = [item for item in items if isinstance(item, EnumerationSkip)]
    assert [skip.consecutive_count for skip in skips] == [1]
    assert len(items) == 3
    assert stream.next() == Completed()


# --- #9 取得 / #5 content_hash・size ---


def test_the_same_ref_can_be_fetched_twice(subject: ContractSubject) -> None:
    connector = subject.create_connector()
    refs, _ = drain(open_stream(connector))

    for ref in refs:
        first = connector.fetch(ref, 1024)
        second = connector.fetch(ref, 1024)
        assert first == second
        assert first.content == subject.contents[ref.external_id]


def test_content_hash_and_size_come_from_the_fetched_bytes(subject: ContractSubject) -> None:
    connector = subject.create_connector()
    fetcher = DocumentFetcher(connector, settings=DocumentsSettings(max_raw_bytes=1024))
    refs, _ = drain(open_stream(connector))

    for ref in refs:
        prepared = fetcher.fetch(ref)
        content = subject.contents[ref.external_id]
        assert prepared.content_hash == hashlib.sha256(content).hexdigest()
        assert prepared.size == len(content)


def test_a_document_over_the_limit_is_oversize(subject: ContractSubject) -> None:
    connector = subject.create_connector()
    ref = subject.ref("a.txt")

    assert connector.fetch(ref, len(CONTENTS["a.txt"])).content == CONTENTS["a.txt"]
    with pytest.raises(ConnectorError) as exc_info:
        connector.fetch(ref, len(CONTENTS["a.txt"]) - 1)

    assert exc_info.value.category is ErrorCategory.OVERSIZE


def test_the_metadata_has_the_required_fields(subject: ContractSubject) -> None:
    connector = subject.create_connector()

    metadata = connector.fetch(subject.ref("a.txt"), 1024).metadata

    assert metadata.title
    assert metadata.mime_type
    if metadata.source_updated_at is None:
        assert subject.may_omit_updated_at
    else:
        assert metadata.source_updated_at.utcoffset() is not None


# --- #8 ストリーミング ---


def num_refs_kept_after_draining(stream: SessionStream, *, expected_count: int) -> int:
    """列挙を終えた後も、参照が残っている `DocumentRef` の数。"""
    returned: list[weakref.ref[DocumentRef]] = []
    while True:
        item = stream.next()
        if isinstance(item, Completed):
            break
        returned.append(weakref.ref(item))
        del item

    gc.collect()
    gc.collect()

    assert len(returned) == expected_count
    return sum(1 for reference in returned if reference() is not None)


# 返した `DocumentRef` を Connector が溜め込んでいれば、件数に比例して残る。
def test_the_file_system_connector_does_not_keep_the_refs_it_returned(tmp_path: Path) -> None:
    for index in range(300):
        write_file(tmp_path, f"dir{index % 7}/{index}.txt")
    stream = open_stream(create_connector(tmp_path))

    assert num_refs_kept_after_draining(stream, expected_count=300) == 0


def test_the_web_connector_does_not_keep_the_refs_it_returned() -> None:
    names = [f"{index}.html" for index in range(100)]
    pages = {f"/{name}": web_support.html() for name in names}
    with web_support.site({"/": web_index(*names), **pages}) as web:
        stream = open_stream(web_support.create_connector(web))

        assert num_refs_kept_after_draining(stream, expected_count=100) == 0
