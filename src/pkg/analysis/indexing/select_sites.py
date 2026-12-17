"""The select sites of a file: a bit, part or indexed part select of a named vector, recorded from syntax for a later judgment.

A site keeps what is local to the file: where the select is, the leaf that stands for the named vector, how many leading
selectors pick an element of an unpacked array (they index no bit), and for each selector after them its form, the packed
dimension it indexes and the shapes of its constant parts. The range of each packed dimension and the value of each constant
come from the elaborated design when the site is judged, so a vector whose width names a parameter is judged on each instance.

A selector whose parts have no shape is left out of the site; the others keep their dimension number.
"""
from __future__ import annotations

from dataclasses import dataclass

from ...parser.syntax import SelectShape
from ...source_keys.keys import ModuleKey, SourcePosition
from ...source_keys.payloads import module_from_payload, module_to_payload, position_from_payload, position_to_payload
from ..assignments.width_sites import WidthSiteFamily
from ..expressions.width_shapes import ExprShape, Leaf, shape_from_payload, shape_to_payload


@dataclass(frozen=True)
class SelectSelector:
    """One `[...]` that indexes a packed dimension. `operands` are the index (a bit select), the two bounds (a part select) or
    the width (an indexed part select: its base is not read)."""

    dimension: int  # the packed dimension it indexes, outermost first, counted after the unpacked selectors
    shape: SelectShape
    operands: tuple[ExprShape, ...]


@dataclass(frozen=True)
class SelectGuard:
    """A condition the select sits under: the `if`, `?:`, `&&` or `||` whose arm holds it. `when` is the value the condition has when this
    arm is taken. When the condition is a constant in an instance that does not give it that value, the select is never
    reached there."""

    condition: Leaf
    when: bool


@dataclass(frozen=True)
class SelectWidthSite:
    """One select of a named vector, ready to be judged against an elaborated design."""

    position: SourcePosition
    module: ModuleKey | None
    base: Leaf  # what the selectors index: the named vector (the compiler gives the name the text of the whole select), or when
    # the signal is an unpacked array, the element the leading selectors pick (`arr[1]` in `arr[1][4]`)
    unpacked: int  # the leading selectors that pick an element of an unpacked array; they are not judged
    selectors: tuple[SelectSelector, ...]
    guards: tuple[SelectGuard, ...] = ()  # the conditions above the select, innermost first
    fixed_bounds: bool = False  # the vector's declared ranges and every constant part of the selectors are literals: a guard cannot make the index valid

    @property
    def order(self) -> tuple[str, int, tuple[str, int, int, int]]:
        """Where the site sorts among the sites of one file, so their order does not depend on the walk."""
        return (self.position.path, self.position.offset, self.position.origin or ("", 0, 0, 0))

    def to_payload(self) -> dict:
        return {
            "family": WidthSiteFamily.SELECT,
            **position_to_payload(self.position),
            "module": None if self.module is None else module_to_payload(self.module),
            "base": _leaf_payload(self.base),
            "unpacked": self.unpacked,
            "guards": [{"condition": _leaf_payload(item.condition), "when": item.when} for item in self.guards],
            "fixed_bounds": self.fixed_bounds,
            "selectors": [
                {"dimension": item.dimension, "shape": str(item.shape), "operands": [shape_to_payload(shape) for shape in item.operands]}
                for item in self.selectors
            ],
        }

    @classmethod
    def from_payload(cls, payload: dict) -> "SelectWidthSite":
        """Rebuild a site from `to_payload` data. Raises ValueError for another family or a malformed payload."""
        try:
            if WidthSiteFamily(payload["family"]) is not WidthSiteFamily.SELECT:
                raise ValueError("not a select site")
            module = payload["module"]
            base = _leaf_from_payload(payload["base"])
            selectors = tuple(
                SelectSelector(int(item["dimension"]), SelectShape(item["shape"]), tuple(shape_from_payload(shape) for shape in item["operands"]))
                for item in payload["selectors"]
            )
            return cls(
                position_from_payload(payload),
                None if module is None else module_from_payload(module),
                base,
                int(payload["unpacked"]),
                selectors,
                tuple(SelectGuard(_leaf_from_payload(item["condition"]), bool(item["when"])) for item in payload["guards"]),
                bool(payload["fixed_bounds"]),
            )
        except (KeyError, TypeError, ValueError, IndexError) as error:
            raise ValueError(f"select width site payload is malformed: {error}") from error


def _leaf_payload(leaf: Leaf) -> list:
    return [leaf.path, list(leaf.span), leaf.call_site and list(leaf.call_site), leaf.is_name]


def _leaf_from_payload(payload: list) -> Leaf:
    path, span, call_site, is_name = payload
    return Leaf(str(path), (int(span[0]), int(span[1])), bool(is_name), None if call_site is None else (str(call_site[0]), int(call_site[1])))
