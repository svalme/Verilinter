"""The stored form of a source position and of a module identity, shared by every kind of width-check site."""
from __future__ import annotations

from .keys import ModuleKey, SourceKey, SourcePosition


def position_to_payload(position: SourcePosition) -> dict:
    """The `loc`, `origin` and `expansion` entries of a site payload."""
    return {
        "loc": [position.path, position.line, position.column, position.offset],
        "origin": None if position.origin is None else list(position.origin),
        "expansion": None if position.expansion is None else list(position.expansion),
    }


def position_from_payload(payload: dict) -> SourcePosition:
    """Rebuild a position from `position_to_payload` data. Raises KeyError, TypeError or ValueError for malformed data."""
    path, line, column, offset = payload["loc"]
    origin = payload["origin"]
    expansion = payload.get("expansion")
    return SourcePosition(
        str(path),
        int(line),
        int(column),
        int(offset),
        None if origin is None else (str(origin[0]), int(origin[1]), int(origin[2]), int(origin[3])),
        None if expansion is None else (str(expansion[0]), str(expansion[1]), int(expansion[2]), int(expansion[3])),
    )


def module_to_payload(module: ModuleKey) -> dict:
    key = module.key
    return {
        "name": module.name,
        "path": key.path,
        "span": [key.start, key.end],
        "call_site": None if key.call_site is None else list(key.call_site),
    }


def module_from_payload(payload: dict) -> ModuleKey:
    start, end = payload["span"]
    call_site = payload["call_site"]
    key = SourceKey(
        str(payload["path"]),
        int(start),
        int(end),
        None if call_site is None else (str(call_site[0]), int(call_site[1])),
    )
    return ModuleKey(str(payload["name"]), key)
