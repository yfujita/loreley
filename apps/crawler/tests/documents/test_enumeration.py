"""列挙で Connector が返す値の確認(interface 3.3・5.3。architecture 4.6・7.7)。

重複・衝突・文書数の上限は、探索のループ(`tests/crawl/test_exploration.py`)で確かめる。
"""

import pytest

from loreley_crawler.connectors.interface import (
    DocumentRef,
    EnumerationSkip,
    EnumerationSkipReason,
    ErrorCategory,
    FoundTarget,
    TargetExplored,
    VisitedTarget,
)
from loreley_crawler.documents import (
    DocumentsSettings,
    EnumeratedDocument,
    InvalidExternalId,
    admit_document,
    check_exploration_item,
    compute_document_id,
)

SOURCE_ID = "src-fs"
LONE_SURROGATE = chr(0xDC80)


def ref(external_id: str) -> DocumentRef:
    return DocumentRef(external_id=external_id, locator=f"locator:{external_id}")


def admit(
    listed: DocumentRef, settings: DocumentsSettings | None = None
) -> EnumeratedDocument | InvalidExternalId:
    return admit_document(listed, source_id=SOURCE_ID, settings=settings or DocumentsSettings())


def test_a_document_gets_the_final_external_id_and_the_id_and_keeps_the_original_ref() -> None:
    listed = ref("docs/a.md")

    assert admit(listed) == EnumeratedDocument(
        compute_document_id(SOURCE_ID, "docs/a.md"), "docs/a.md", listed
    )


def test_the_final_form_is_what_the_document_id_is_computed_from() -> None:
    document = admit(ref("a\\b.txt"))

    assert isinstance(document, EnumeratedDocument)
    assert document.external_id == "a/b.txt"
    assert document.ref.external_id == "a\\b.txt"  # 元の参照は変えない(`fetch` に渡す)
    assert document.document_id == compute_document_id(SOURCE_ID, "a/b.txt")


# --- 識別子エラー ---


@pytest.mark.parametrize("external_id", ["/leading", ""])
def test_an_invalid_external_id_is_reported_instead_of_a_document(external_id: str) -> None:
    admitted = admit(ref(external_id))

    assert isinstance(admitted, InvalidExternalId)
    assert admitted.error.category is ErrorCategory.INVALID_EXTERNAL_ID


def test_the_invalid_id_is_shown_as_a_safe_truncated_display_string() -> None:
    invalid = admit(ref("/" + "x" * 300 + f"\n{LONE_SURROGATE}"))

    assert isinstance(invalid, InvalidExternalId)
    assert invalid.display_external_id == "/" + "x" * 199  # 200 文字に切り詰め
    assert "x" * 300 not in invalid.error.message  # 説明文は値を含まない


def test_the_display_string_escapes_control_characters_and_replaces_lone_surrogates() -> None:
    invalid = admit(ref(f"/a\nb{LONE_SURROGATE}"))

    assert isinstance(invalid, InvalidExternalId)
    assert invalid.display_external_id == "/a\\nb" + chr(0xFFFD)


def test_the_display_length_is_configurable() -> None:
    invalid = admit(ref("/abcdefghij"), DocumentsSettings(display_max_chars=4))

    assert isinstance(invalid, InvalidExternalId)
    assert invalid.display_external_id == "/abc"


def test_a_lone_surrogate_name_is_escaped_into_a_valid_id() -> None:
    document = admit(ref(f"a{LONE_SURROGATE}.txt"))

    assert isinstance(document, EnumeratedDocument)
    assert document.external_id == f"a{chr(0xFFFD)}uDC80.txt"
    document.external_id.encode("utf-8")  # Indexer に送れる(例外にならない)


def test_a_four_byte_character_is_kept_and_not_escaped_as_a_lone_surrogate() -> None:
    name = "メモ\U0001f600.txt"

    document = admit(ref(name))

    assert isinstance(document, EnumeratedDocument)
    assert document.external_id == name
    assert chr(0xFFFD) not in document.external_id
    assert document.document_id == compute_document_id(SOURCE_ID, name)


def test_a_source_id_with_nul_is_rejected() -> None:
    with pytest.raises(ValueError, match="NUL"):
        admit_document(ref("a"), source_id="a\x00b", settings=DocumentsSettings())


def test_the_settings_are_validated() -> None:
    for kwargs in (
        {"max_raw_bytes": -1},
        {"max_enumerated_documents": 0},
        {"display_max_chars": 0},
    ):
        with pytest.raises(ValueError):
            DocumentsSettings(**kwargs)
    assert DocumentsSettings().max_raw_bytes == 20 * 1024 * 1024
    assert DocumentsSettings().max_enumerated_documents == 500_000
    assert DocumentsSettings(max_raw_bytes=0).max_raw_bytes == 0


# --- 値の形の確認 ---


@pytest.mark.parametrize(
    "item",
    [
        DocumentRef("a", "a"),
        DocumentRef("a", "a", size_hint=3, display_name="docs/a.md"),
        EnumerationSkip(EnumerationSkipReason.OTHER, "m", "d", 1),
        EnumerationSkip(EnumerationSkipReason.OTHER, "m", "d", 0, is_retry=True),
        FoundTarget("a"),
        TargetExplored(),
        TargetExplored(
            visited=(VisitedTarget("a"), VisitedTarget("b", '["x"]')),
            counted=True,
            secret_url_excluded_count=2,
        ),
    ],
)
def test_the_values_of_the_contract_are_accepted(item: object) -> None:
    check_exploration_item(item)


@pytest.mark.parametrize(
    "item",
    [
        None,
        "a.txt",
        1,
        object(),
        DocumentRef(external_id=None, locator="x"),  # type: ignore[arg-type]
        DocumentRef("a", locator=""),
        DocumentRef("a", locator=1),  # type: ignore[arg-type]
        DocumentRef("a", "a", size_hint=True),
        DocumentRef("a", "a", size_hint="1"),  # type: ignore[arg-type]
        DocumentRef("a", "a", display_name=1),  # type: ignore[arg-type]
        DocumentRef("a", "a", display_name=b"a"),  # type: ignore[arg-type]
        EnumerationSkip("access_denied", "m", "d", 1),  # type: ignore[arg-type]
        EnumerationSkip(None, "m", "d", 1),  # type: ignore[arg-type]
        EnumerationSkip(EnumerationSkipReason.OTHER, None, "d", 1),  # type: ignore[arg-type]
        EnumerationSkip(EnumerationSkipReason.OTHER, "m", None, 1),  # type: ignore[arg-type]
        EnumerationSkip(EnumerationSkipReason.OTHER, "m", "d", 0),
        EnumerationSkip(EnumerationSkipReason.OTHER, "m", "d", -1),
        EnumerationSkip(EnumerationSkipReason.OTHER, "m", "d", True),
        EnumerationSkip(EnumerationSkipReason.OTHER, "m", "d", 1.0),  # type: ignore[arg-type]
        EnumerationSkip(EnumerationSkipReason.OTHER, "m", "d", -1, is_retry=True),
        EnumerationSkip(EnumerationSkipReason.OTHER, "m", "d", 1, is_retry=1),  # type: ignore[arg-type]
        FoundTarget(""),
        FoundTarget(1),  # type: ignore[arg-type]
        TargetExplored(visited=[]),  # type: ignore[arg-type]
        TargetExplored(visited=("a",)),  # type: ignore[arg-type]
        TargetExplored(visited=(VisitedTarget(""),)),
        TargetExplored(visited=(VisitedTarget("a", "非 ASCII"),)),
        TargetExplored(counted=1),  # type: ignore[arg-type]
        TargetExplored(secret_url_excluded_count=-1),
        TargetExplored(secret_url_excluded_count=True),
        TargetExplored(secret_url_excluded_count=1.0),  # type: ignore[arg-type]
    ],
)
def test_any_other_value_is_rejected(item: object) -> None:
    with pytest.raises(TypeError):
        check_exploration_item(item)
