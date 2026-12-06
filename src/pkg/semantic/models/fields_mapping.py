"""The read-only mapping access of the instance records: one base class over the fields a record lists."""
from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any, ClassVar


class FieldsMapping(Mapping[str, Any]):
    """A record that reads like a mapping over the attribute names listed in `_FIELDS`.

    A subclass lists its stored fields in `_FIELDS`. Attributes that are not listed (a syntax node or a scope kept
    while a file is walked) are not part of the mapping. `get` returns the default for an unknown key and for a stored
    `None` when a default is passed.
    """

    _FIELDS: ClassVar[tuple[str, ...]]

    def __getitem__(self, key: str) -> Any:
        if key in self._FIELDS:
            return getattr(self, key)
        raise KeyError(key)

    def __iter__(self) -> Iterator[str]:
        return iter(self._FIELDS)

    def __len__(self) -> int:
        return len(self._FIELDS)

    def get(self, key: str, default: Any = None) -> Any:
        if key in self._FIELDS:
            val = getattr(self, key)
            return default if val is None and default is not None else val
        return default
