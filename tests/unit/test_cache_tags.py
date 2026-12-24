"""`cache_tag` gives each cache tag one owner: a name asked for by a second module is refused."""
from __future__ import annotations

import pytest

from src.pkg.caching import tags
from src.pkg.caching.tags import cache_tag, query_key, registered_query_keys, registered_tags


@pytest.fixture
def clean_registry(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """An empty registry for one test; the real one is put back afterwards."""
    owners: dict[str, str] = {}
    monkeypatch.setattr(tags, "_OWNERS", owners)
    return owners


def test_a_registered_tag_is_returned_and_recorded_with_its_owner(clean_registry: dict[str, str]) -> None:
    assert cache_tag("one_question", "pkg.module_a") == "one_question"
    assert registered_tags() == {"one_question": "pkg.module_a"}


def test_the_same_module_may_register_a_tag_again(clean_registry: dict[str, str]) -> None:
    cache_tag("one_question", "pkg.module_a")

    assert cache_tag("one_question", "pkg.module_a") == "one_question"


def test_another_module_cannot_register_the_same_tag(clean_registry: dict[str, str]) -> None:
    cache_tag("one_question", "pkg.module_a")

    with pytest.raises(ValueError, match="belongs to pkg.module_a"):
        cache_tag("one_question", "pkg.module_b")


@pytest.mark.parametrize("name", ["", "with:colon", ":leading", "trailing:"])
def test_a_name_that_is_empty_or_holds_a_colon_is_refused(clean_registry: dict[str, str], name: str) -> None:
    with pytest.raises(ValueError, match="non-empty name without a colon"):
        cache_tag(name, "pkg.module_a")


def test_a_copy_of_the_registry_is_returned(clean_registry: dict[str, str]) -> None:
    cache_tag("one_question", "pkg.module_a")

    registered_tags().clear()

    assert registered_tags() == {"one_question": "pkg.module_a"}


def test_every_tag_of_the_package_has_one_owner_and_no_colon() -> None:
    import src.pkg.pipeline.engine  # noqa: F401  (importing the engine imports every module that registers a tag)

    owners = registered_tags()

    assert len(owners) >= 18
    assert all(name and ":" not in name for name in owners)


@pytest.fixture
def clean_query_registry(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    owners: dict[str, str] = {}
    monkeypatch.setattr(tags, "_QUERY_OWNERS", owners)
    return owners


def test_a_context_query_key_has_one_owner(clean_query_registry: dict[str, str]) -> None:
    assert query_key("nearest_block", "pkg.module_a") == "nearest_block"
    assert query_key("nearest_block", "pkg.module_a") == "nearest_block"
    assert registered_query_keys() == {"nearest_block": "pkg.module_a"}

    with pytest.raises(ValueError, match="belongs to pkg.module_a"):
        query_key("nearest_block", "pkg.module_b")


def test_a_context_query_key_and_a_cache_tag_of_one_name_do_not_collide(
    clean_registry: dict[str, str], clean_query_registry: dict[str, str]
) -> None:
    cache_tag("write_anchors", "pkg.module_a")

    assert query_key("write_anchors", "pkg.module_b") == "write_anchors"
