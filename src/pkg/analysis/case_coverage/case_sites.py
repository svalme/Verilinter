"""The width-check sites of case statements that carry a `full_case` or `parallel_case` pragma.

A site keeps what is local to the file: where the case is, whether a `parallel_case` pragma sits on a case whose items overlap
(this needs no width), whether a `full_case` pragma is present, how many selector values the constant items cover, and the
shape of the selector. The width of the selector comes from the elaborated design when the site is judged, so a module that
other files instantiate with other parameters is judged on each instance.
"""
from __future__ import annotations

from dataclasses import dataclass

from ...source_keys.keys import ModuleKey, SourcePosition
from ...source_keys.payloads import module_from_payload, module_to_payload, position_from_payload, position_to_payload
from ..assignments.width_sites import WidthSiteFamily
from ..expressions.width_shapes import ExprShape, shape_from_payload, shape_to_payload


@dataclass(frozen=True)
class ItemCoverage:
    """What constant case items cover: `covered` is the sum of the sizes of the items (a wildcard bit doubles an item), and
    `widest` the widest item in bits. Recorded only when the case has no `default` and every item is a constant."""

    covered: int
    widest: int


@dataclass(frozen=True)
class CaseWidthSite:
    """One case statement with a pragma, ready to be judged against an elaborated design. `coverage` and `selector` are
    None when the `full_case` half cannot be judged in any instance (no pragma, a `default`, a non-constant item, or a selector
    with no shape)."""

    position: SourcePosition
    module: ModuleKey | None
    parallel_fails: bool  # a `parallel_case` pragma on a case with overlapping items
    coverage: ItemCoverage | None
    selector: ExprShape | None

    @property
    def order(self) -> tuple[str, int, tuple[str, int, int, int]]:
        return (self.position.path, self.position.offset, self.position.origin or ("", 0, 0, 0))

    def to_payload(self) -> dict:
        return {
            "family": WidthSiteFamily.CASE,
            **position_to_payload(self.position),
            "module": None if self.module is None else module_to_payload(self.module),
            "parallel_fails": self.parallel_fails,
            "coverage": None if self.coverage is None else [str(self.coverage.covered), self.coverage.widest],
            "selector": None if self.selector is None else shape_to_payload(self.selector),
        }

    @classmethod
    def from_payload(cls, payload: dict) -> "CaseWidthSite":
        """Rebuild a site from `to_payload` data. Raises ValueError for another family or a malformed payload."""
        try:
            if WidthSiteFamily(payload["family"]) is not WidthSiteFamily.CASE:
                raise ValueError("not a case site")
            module, coverage, selector = payload["module"], payload["coverage"], payload["selector"]
            return cls(
                position_from_payload(payload),
                None if module is None else module_from_payload(module),
                bool(payload["parallel_fails"]),
                None if coverage is None else ItemCoverage(int(coverage[0]), int(coverage[1])),
                None if selector is None else shape_from_payload(selector),
            )
        except (KeyError, TypeError, ValueError, IndexError) as error:
            raise ValueError(f"case width site payload is malformed: {error}") from error
