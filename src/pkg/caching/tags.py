"""The names of cache entries, each owned by one module.

An entry of a `NodeCache` is keyed by a tag and a node. Two modules that choose the same tag for different questions would
read each other's answers, with no error. A tag is therefore created with `cache_tag(name, __name__)`, which records the module
that owns the name and raises when another module asks for the same one. A tag that a module builds from its own (a suffix for
a scope or a mode) starts with a registered name and a colon, so it cannot collide with a name that was registered whole."""
from __future__ import annotations

_OWNERS: dict[str, str] = {}


def cache_tag(name: str, owner: str) -> str:
    """Register `name` as a cache tag of the module `owner` and return it.

    The same module may register a name again (a module that is imported twice); a different module may not. A name is not empty and
    holds no colon: the colon starts a suffix that the owner adds."""
    if not name or ":" in name:
        raise ValueError(f"A cache tag is a non-empty name without a colon, not {name!r}")
    known = _OWNERS.setdefault(name, owner)
    if known != owner:
        raise ValueError(f"The cache tag {name!r} belongs to {known}; {owner} cannot register it too")
    return name


def registered_tags() -> dict[str, str]:
    """Every registered tag and the module that owns it (a copy)."""
    return dict(_OWNERS)


_QUERY_OWNERS: dict[str, str] = {}


def query_key(name: str, owner: str) -> str:
    """Register `name` as the key of a walk-context question of the module `owner` and return it.

    `Context.nearest`, `collect`, `collect_above` and `fold` keep their answers in one dict per context, by key, and the
    four store answers of different shapes (a node, a tuple, a folded value). Two modules that chose the same key would
    read each other's answers, so a key is registered like a cache tag: the same module may register a name again, another
    module may not. These keys are separate from the cache tags: they name a question asked of the walk's ancestors."""
    if not name:
        raise ValueError("A context query key is not empty")
    known = _QUERY_OWNERS.setdefault(name, owner)
    if known != owner:
        raise ValueError(f"The context query key {name!r} belongs to {known}; {owner} cannot register it too")
    return name


def registered_query_keys() -> dict[str, str]:
    """Every registered context query key and the module that owns it (a copy)."""
    return dict(_QUERY_OWNERS)
