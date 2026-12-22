"""The index-width sites of assignments, recorded from one file's syntax for a later judgment.

A site is one assignment-like construct that selects one element of an unpacked array with a bit select, on its target or in
its right side. It keeps what is local to the file: where the assignment is, and for each such select which array it
reads (the place of the array's declarator), which dimension the select indexes, and the shape of the index. The size of the
array and the width of the index come from the elaborated design when the site is judged, so a module that other files
instantiate with other parameters is judged on each instance.

An assignment with no such select is not recorded.
"""
from __future__ import annotations

from dataclasses import dataclass

from ...source_keys.keys import ModuleKey, SourcePosition
from ...source_keys.payloads import module_from_payload, module_to_payload, position_from_payload, position_to_payload
from ..assignments.width_sites import WidthSiteFamily
from ..expressions.width_shapes.leaves import leaves_of
from ..expressions.width_shapes.model import ExprShape, Leaf, shape_from_payload, shape_to_payload


@dataclass(frozen=True)
class IndexSelect:
    """One bit select of an unpacked array: the array, the dimension it indexes (outermost is 0) and the index."""

    array: tuple[str, int, int]  # the normalized path, line and column of the array's declarator
    dimension: int
    index: ExprShape
    names_parameter: bool  # the declared dimensions name something, so their sizes can change from one instance to another

    def leaves(self) -> list[Leaf]:
        """Every leaf the judgment of this select looks up: the leaves of its index."""
        return leaves_of(self.index)


@dataclass(frozen=True)
class IndexWidthSite:
    """One assignment-like construct with at least one index select, ready to be judged against an elaborated design."""

    position: SourcePosition
    module: ModuleKey | None
    selects: tuple[IndexSelect, ...]

    @property
    def order(self) -> tuple[str, int, tuple[str, int, int, int]]:
        """Where the site sorts among the sites of one file, so their order does not depend on the walk."""
        return (self.position.path, self.position.offset, self.position.origin or ("", 0, 0, 0))

    def leaves(self) -> list[Leaf]:
        """Every leaf the judgment of the site looks up: the leaves of the index of each select."""
        return [leaf for select in self.selects for leaf in select.leaves()]

    def to_payload(self) -> dict:
        return {
            "family": WidthSiteFamily.INDEX,
            **position_to_payload(self.position),
            "module": None if self.module is None else module_to_payload(self.module),
            "selects": [
                {
                    "array": list(select.array),
                    "dimension": select.dimension,
                    "index": shape_to_payload(select.index),
                    "names_parameter": select.names_parameter,
                }
                for select in self.selects
            ],
        }

    @classmethod
    def from_payload(cls, payload: dict) -> "IndexWidthSite":
        """Rebuild a site from `to_payload` data. Raises ValueError for another family or a malformed payload."""
        try:
            if WidthSiteFamily(payload["family"]) is not WidthSiteFamily.INDEX:
                raise ValueError("not an index site")
            module = payload["module"]
            selects = tuple(
                IndexSelect(
                    (str(item["array"][0]), int(item["array"][1]), int(item["array"][2])),
                    int(item["dimension"]),
                    shape_from_payload(item["index"]),
                    bool(item["names_parameter"]),
                )
                for item in payload["selects"]
            )
            return cls(
                position_from_payload(payload),
                None if module is None else module_from_payload(module),
                selects,
            )
        except (KeyError, TypeError, ValueError, IndexError) as error:
            raise ValueError(f"index width site payload is malformed: {error}") from error
