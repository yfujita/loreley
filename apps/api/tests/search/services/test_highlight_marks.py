"""ハイライトの目印を作る関数(SC 5.2・13.1。SD' 4.5)。"""

import re

from loreley_api.search.services.highlight_marks import new_highlight_marks

START_PATTERN = re.compile(r"\ue000([0-9a-f]{16})")
END_PATTERN = re.compile(r"\ue001([0-9a-f]{16})")


def test_the_start_and_the_end_are_private_use_characters_and_the_same_16_hex_digits() -> None:
    marks = new_highlight_marks()

    start = START_PATTERN.fullmatch(marks.start)
    end = END_PATTERN.fullmatch(marks.end)
    assert start is not None
    assert end is not None
    assert start.group(1) == end.group(1)


def test_every_call_makes_different_marks() -> None:
    nonces = {new_highlight_marks().start for _ in range(100)}

    assert len(nonces) == 100


def test_the_start_and_the_end_are_different_strings() -> None:
    marks = new_highlight_marks()

    assert marks.start != marks.end
    assert marks.start not in marks.end
    assert marks.end not in marks.start
