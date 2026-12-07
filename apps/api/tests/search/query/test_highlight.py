"""ハイライトの設定(SC 5.2)。"""

from loreley_api.search.query.highlight import (
    HIGHLIGHT_FRAGMENT_SIZE,
    HIGHLIGHT_NO_MATCH_SIZE,
    HIGHLIGHT_NUMBER_OF_FRAGMENTS,
    highlight_settings,
)


def test_the_settings_are_the_ones_of_the_design() -> None:
    assert highlight_settings() == {
        "type": "unified",
        "fields": {"content": {}},
        "fragment_size": 150,
        "number_of_fragments": 3,
        "no_match_size": 150,
        "pre_tags": [""],
        "post_tags": [""],
    }


def test_the_numbers_match_the_provisional_values_of_the_contract_table() -> None:
    """S 2.7: `fragment_size` / `number_of_fragments` / `no_match_size` = 150 / 3 / 150。"""
    assert (HIGHLIGHT_FRAGMENT_SIZE, HIGHLIGHT_NUMBER_OF_FRAGMENTS, HIGHLIGHT_NO_MATCH_SIZE) == (
        150,
        3,
        150,
    )


def test_the_tags_are_empty_so_that_the_fragments_are_plain_strings() -> None:
    settings = highlight_settings()

    assert settings["pre_tags"] == [""]
    assert settings["post_tags"] == [""]


def test_the_options_that_the_design_rejects_are_not_set() -> None:
    """`encoder: html` は二重エンコード、`highlight_query` は逆効果、plain は大きな本文で 400。"""
    settings = highlight_settings()

    assert settings["type"] == "unified"
    for rejected in ("encoder", "highlight_query", "boundary_scanner", "fragmenter"):
        assert rejected not in settings


def test_only_the_body_text_is_highlighted() -> None:
    assert highlight_settings()["fields"] == {"content": {}}


def test_the_settings_are_a_new_dictionary_every_time() -> None:
    settings = highlight_settings()
    settings["fields"]["content"]["changed"] = True
    settings["pre_tags"].append("<em>")

    assert highlight_settings() == {
        "type": "unified",
        "fields": {"content": {}},
        "fragment_size": 150,
        "number_of_fragments": 3,
        "no_match_size": 150,
        "pre_tags": [""],
        "post_tags": [""],
    }
