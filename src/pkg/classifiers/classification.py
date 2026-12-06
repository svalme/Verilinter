"""The outcome of classifying a property of the code, and whether the code states it."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Generic, TypeVar

if TYPE_CHECKING:
    from ..vocabulary.findings.location import Expansion

T = TypeVar("T")


class Statedness(StrEnum):
    STATED = "stated"  # the code says it, at this place
    EXPANDED = "expanded"  # the code says it, in a macro body written elsewhere
    IMPLIED = "implied"  # the code does not say it, and what it does write (a sensitivity list, a shape) fixes it
    SILENT = "silent"  # the code says nothing about the property
    UNSEEN = "unseen"  # something this analysis cannot see may state it (an unresolved import, an unknown macro)


@dataclass(frozen=True)
class Classification(Generic[T]):
    status: Statedness
    value: T | None = None  # set for STATED, EXPANDED and IMPLIED, None otherwise
    evidence: frozenset[str] = frozenset()  # the names the value rests on
    expansion: Expansion | None = None  # for EXPANDED: the macro and the place in its body

    @property
    def is_stated(self) -> bool:
        return self.status in (Statedness.STATED, Statedness.EXPANDED)

    @property
    def is_implied(self) -> bool:
        return self.status is Statedness.IMPLIED

    @property
    def has_value(self) -> bool:
        """The classification carries a value: stated, or implied by what the code does write."""
        return self.is_stated or self.is_implied

    @classmethod
    def stated(cls, value: T, evidence: frozenset[str] = frozenset()) -> Classification[T]:
        return cls(Statedness.STATED, value, evidence)

    @classmethod
    def expanded(
        cls, value: T, evidence: frozenset[str], expansion: Expansion
    ) -> Classification[T]:
        return cls(Statedness.EXPANDED, value, evidence, expansion)

    @classmethod
    def implied(cls, value: T, evidence: frozenset[str] = frozenset()) -> Classification[T]:
        return cls(Statedness.IMPLIED, value, evidence)

    @classmethod
    def silent(cls) -> Classification[T]:
        return cls(Statedness.SILENT)
