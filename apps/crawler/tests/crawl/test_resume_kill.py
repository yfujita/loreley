"""停止の総当たり(crawl-state の 11章)。

状態ストア・Indexer・`loreley-jobs` の操作の k 回目の直前で、プロセスを落としたことにして(後始末を
通らない)、TTL より長い時間の後に再開する。すべての k で、中断しない実行と同じ結果になること
(欠落・重複・誤削除がないこと)を確かめる。結果は新規にやり直しても同じになるので、実行の記録が
残る位置で止めた場合は再開したこと(登録済みの文書を登録し直さないこと)も確かめる。再開したジョブを
さらに止める組み合わせも行う。
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

from loreley_crawler.connectors.filesystem import FileSystemConnectorType, FileSystemSettings
from loreley_crawler.connectors.interface import ConnectorError, DocumentRef, ErrorCategory
from loreley_crawler.connectors.registry import WEB
from loreley_crawler.crawl_state import DocumentStatus
from loreley_crawler.documents import DocumentsSettings
from loreley_crawler.infrastructure.indexer_client import FailureType
from tests.connectors.filesystem.support import write_file
from tests.connectors.web.site_support import connector_type as web_connector_type
from tests.connectors.web.site_support import html, redirect, reply, site
from tests.crawl.resume_support import World
from tests.crawl.support import document_id_of
from tests.fakes.fake_connector import FETCH, FakeConnector, FakeConnectorType, fetched_document
from tests.fakes.fake_fs_ops import OPEN, SCANDIR, ScriptedFsOps
from tests.fakes.fake_indexer_client import REGISTER_DOCUMENTS
from tests.fakes.session_stream import Completed
from tests.jobs.support import SOURCE_ID

MAX_RAW_BYTES = 200
BATCH_WRITES = {"add_targets", "add_documents", "settle_targets", "settle_documents"}

WorldFactory = Callable[[], World]


# --- FS ---


@contextmanager
def fs_worlds(tmp_path: Path) -> Iterator[WorldFactory]:
    root = tmp_path / "root"
    for name in ("a.txt", "b.txt", "rejected.txt", "one/c.txt", "one/d.txt", "one/deep/e.txt"):
        write_file(root, name, name.encode())
    write_file(root, "two/f.txt", b"two/f.txt")
    write_file(root, "two/big.txt", b"x" * (MAX_RAW_BYTES + 1))
    write_file(root, "two/unreadable.txt")
    write_file(root, "locked/hidden.txt")

    def build() -> World:
        fs = ScriptedFsOps()
        fs.behavior.inject(
            OPEN, PermissionError(13, "denied"), key=str(root / "two/unreadable.txt"), times=None
        )
        fs.behavior.inject(
            SCANDIR, PermissionError(13, "denied"), key=str(root / "locked"), times=None
        )
        world = World(
            FileSystemConnectorType(
                fs, FileSystemSettings(), sleep=lambda _secs: None, random_source=lambda: 0.0
            ),
            DocumentsSettings(max_raw_bytes=MAX_RAW_BYTES),
            connector_config={"root": str(root)},
        )
        world.indexer.registration_failures["rejected.txt"] = FailureType.DOCUMENT_REJECTED
        # ソースから消えた文書は削除され、取れなかった文書の以前の版は残る。
        for name in ("gone.txt", "two/unreadable.txt", "two/big.txt"):
            world.seed_indexed(name, document_id_of(name))
        return world

    yield build


# --- Web ---


@contextmanager
def web_worlds(tmp_path: Path) -> Iterator[WorldFactory]:
    pages = {
        "/": html("/a", "/b", "/moved", "/big", "/broken", "/rejected"),
        "/a": html("/a/1", "/a/2", "/b"),
        "/a/1": html("/"),
        "/a/2": html("/a/3"),
        "/a/3": html(),
        "/b": html("/a"),
        "/moved": redirect("/target"),
        "/target": html("/a/1"),
        "/big": reply("x" * (MAX_RAW_BYTES * 4)),
        "/broken": reply(status="403 Forbidden"),
        "/rejected": html(),
    }
    with site(pages) as web_site:

        def build() -> World:
            world = World(
                web_connector_type(),
                DocumentsSettings(max_raw_bytes=MAX_RAW_BYTES * 2),
                connector_key=WEB,
                connector_config={"start_urls": [web_site.url("/")]},
            )
            world.indexer.registration_failures[web_site.url("/rejected")] = (
                FailureType.DOCUMENT_REJECTED
            )
            for path in ("/gone", "/big"):
                url = web_site.url(path)
                world.seed_indexed(url, document_id_of(url))
            return world

        yield build


# --- 台本の Connector(実物の Connector では作りにくい識別子エラー) ---


@contextmanager
def scripted_worlds(tmp_path: Path) -> Iterator[WorldFactory]:
    names = ("a", "b", "/invalid", "c", "big", "d", "unreadable", "e", "/also-invalid", "f")
    documents = {name: fetched_document(name.encode(), title=name) for name in names}
    documents["big"] = fetched_document(b"x" * (MAX_RAW_BYTES + 1))

    def build() -> World:
        refs = [DocumentRef(external_id=name, locator=name) for name in names]
        connector = FakeConnector([*refs, Completed()], documents)
        connector.behavior.inject(
            FETCH,
            ConnectorError.of(ErrorCategory.FETCH_PERMISSION_DENIED, "denied"),
            key="unreadable",
            times=None,
        )
        world = World(FakeConnectorType(connector), DocumentsSettings(max_raw_bytes=MAX_RAW_BYTES))
        for name in ("gone", "big", "unreadable"):
            world.seed_indexed(name, document_id_of(name))
        return world

    yield build


# --- 連続の上限より多いスキップ ---


@contextmanager
def retry_worlds(tmp_path: Path) -> Iterator[WorldFactory]:
    """連続の上限(3)以上の失敗(取得の失敗と登録の拒否)を、成功と交互に置く。調べ直すと失敗
    だけが並ぶので、再試行を数えると再開が失敗し続ける(crawl-state の 5.6)。
    """
    # 段階ごとに、まとめて調べ直すことになる並び(登録の拒否の間に取得の失敗があると、取得の
    # 成功で段階の件数が戻り、上限に届かない)。
    unreadable = ("x1", "x2", "x3")
    rejected = ("r1", "r2", "r3")
    succeeding = ("a", "b", "c", "d", "e", "f", "g")
    names = ("a", "x1", "b", "x2", "c", "x3", "d", "big", "r1", "e", "r2", "f", "r3", "g")
    documents = {name: fetched_document(name.encode(), title=name) for name in names}
    documents["big"] = fetched_document(b"x" * (MAX_RAW_BYTES + 1))
    assert set(names) == {*unreadable, *rejected, *succeeding, "big"}

    def build() -> World:
        refs = [DocumentRef(external_id=name, locator=name) for name in names]
        connector = FakeConnector([*refs, Completed()], documents)
        for name in unreadable:
            connector.behavior.inject(
                FETCH,
                ConnectorError.of(ErrorCategory.FETCH_PERMISSION_DENIED, "denied"),
                key=name,
                times=None,
            )
        world = World(FakeConnectorType(connector), DocumentsSettings(max_raw_bytes=MAX_RAW_BYTES))
        world.settings = replace(world.settings, consecutive_skip_limit=3)
        for name in rejected:
            world.indexer.registration_failures[name] = FailureType.DOCUMENT_REJECTED
        for name in ("gone", "big", "x1"):
            world.seed_indexed(name, document_id_of(name))
        return world

    yield build


WORLDS = {
    "file_system": fs_worlds,
    "web": web_worlds,
    "scripted": scripted_worlds,
    "retries": retry_worlds,
}


# --- 比較 ---


@dataclass(frozen=True)
class Outcome:
    status: str
    index: dict[str, bytes]
    enumerated_count: int
    skipped_ids: tuple[str, ...]
    oversize_ids: tuple[str, ...]
    deleted_ids: frozenset[str]
    num_registered: int
    registration: tuple[int, ...]
    document_record_ids: tuple[str, ...]
    num_enumeration_skips: int


def outcome_of(world: World) -> Outcome:
    """最後のジョブが終えた時点の結果。掃除をして、状態が残らないことも確かめる。"""
    judgements = world.indexer.judgements
    assert judgements, "no finish notice"
    assert {j.verdict for j in judgements} == {"deleted"}, judgements
    last = judgements[-1]
    job = world.job_body()
    registration = job["registration"]
    assert registration["partial"] is False
    world.cleaner()(lambda: False)
    while world.cleaner()(lambda: False):
        pass
    assert not world.has_state()
    return Outcome(
        status=job["status"],
        index={i: d.content for i, d in world.indexer.index.items()},
        enumerated_count=last.enumerated_count,
        skipped_ids=last.skipped_ids,
        oversize_ids=last.oversize_ids,
        deleted_ids=frozenset(i for j in judgements for i in j.deleted_ids),
        num_registered=sum(
            registration[name] for name in ("created_count", "updated_count", "unchanged_count")
        ),
        registration=tuple(
            registration[name]
            for name in (
                "enumerated_count",
                "skipped_count",
                "oversize_count",
                "error_count",
                "invalid_id_count",
            )
        ),
        document_record_ids=tuple(world.document_record_ids()),
        num_enumeration_skips=sum(
            warning["count"]
            for warning in job.get("warnings", [])
            if warning["code"] == "enumeration_errors_skipped"
        ),
    )


def uninterrupted(build: WorldFactory) -> tuple[Outcome, list[str]]:
    """中断しない実行の結果と、そのときの操作の並び。"""
    world = build()
    world.fuse.arm(None)
    assert world.run_attempt(stop_at=10**9, resume=False)
    operations = list(world.fuse.operations)
    return outcome_of(world), operations


# --- テスト ---


@pytest.mark.parametrize("kind", WORLDS)
def test_the_reference_run_covers_the_cases(kind: str, tmp_path: Path) -> None:
    with WORLDS[kind](tmp_path) as build:
        expected, operations = uninterrupted(build)

    # 識別子エラーがあると部分成功になる。
    assert expected.status == ("partially_succeeded" if kind == "scripted" else "succeeded")
    assert (expected.registration[-1] == 2) == (kind == "scripted")  # invalid_id_count
    # 取得の失敗と登録の拒否(スキップ)、原本サイズ超過、期限切れの削除を含む。
    assert len(expected.skipped_ids) >= 1 and len(expected.oversize_ids) == 1
    assert len(expected.deleted_ids) == 1
    assert expected.num_registered >= 6
    assert BATCH_WRITES | {"report_last_seen", "finish_crawl", "remove_run"} <= set(operations)


def registered_document_ids(world: World) -> set[str]:
    """クロール状態で、登録済みになっている文書。"""
    return {
        stored.document.document_id
        for stored in world.state.documents.values()
        if stored.status is DocumentStatus.REGISTERED
    }


def document_ids_sent_by(world: World, job_id: str) -> set[str]:
    """`job_id` のジョブが登録を要請した文書。"""
    return {
        document_id_of(document.external_id)
        for call in world.indexer.calls_of(REGISTER_DOCUMENTS)
        if call.arguments["crawl_id"] == job_id
        for document in call.arguments["documents"]
    }


@pytest.mark.parametrize("kind", WORLDS)
def test_stopping_before_any_operation_and_resuming_matches(kind: str, tmp_path: Path) -> None:
    with WORLDS[kind](tmp_path) as build:
        expected, operations = uninterrupted(build)
        # 操作の番号は 1 から。この区間で止めたら、実行の記録がなければならない。
        first_save = operations.index("save_run") + 1
        finish_notice = operations.index("finish_crawl") + 1
        num_skipped_refetches = 0
        for stop_at, operation in enumerate(operations, start=1):
            # まとめ書きは、半分だけ反映して落ちた場合も。
            for partial in (False, True) if operation in BATCH_WRITES else (False,):
                world = build()
                where = f"stop_at={stop_at} operation={operation} partial={partial}"
                # 基準の実行と同じ指定にして、操作の並びをそろえる。
                is_finished = world.run_attempt(stop_at=stop_at, partial=partial, resume=False)
                assert not is_finished, where
                has_record = SOURCE_ID in world.state.runs
                if first_save < stop_at <= finish_notice:
                    assert has_record, where
                registered = registered_document_ids(world)
                world.interrupt_for()
                assert world.run_attempt(), where
                mode = world.job_body()["resume"]["mode"]
                assert mode == ("resumed" if has_record else "new"), where
                if has_record:
                    assert not registered & document_ids_sent_by(world, world.last_job_id), where
                    num_skipped_refetches += len(registered)
                assert outcome_of(world) == expected, where
        assert num_skipped_refetches > 0


@pytest.mark.parametrize("kind", WORLDS)
@pytest.mark.parametrize("first_fraction", [0.25, 0.5, 0.8])
def test_stopping_the_resumed_job_again_matches(
    kind: str, first_fraction: float, tmp_path: Path
) -> None:
    with WORLDS[kind](tmp_path) as build:
        expected, operations = uninterrupted(build)
        first_stop = int(len(operations) * first_fraction)
        second_stop = 0
        while True:
            second_stop += 1
            world = build()
            assert not world.run_attempt(stop_at=first_stop)
            world.interrupt_for()
            if world.run_attempt(stop_at=second_stop):
                break  # 再開したジョブの、すべての操作の前で止め終えた。
            world.interrupt_for()
            where = f"first_stop={first_stop} second_stop={second_stop}"
            assert world.run_attempt(), where
            assert outcome_of(world) == expected, where
        assert second_stop > 10
