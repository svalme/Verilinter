"""The items of a case statement, recorded from one file's syntax for a later judgment of duplicates and overlaps.

A site keeps what is local to the file: where the case is, how it compares an item with the selector, and each item as one of
three forms. A literal item is a bit pattern read from the text. A named or computed item is the shape of its expression, whose
value comes from the elaborated design when the site is judged, so a label that names a parameter is judged on each instance.
A range of a `case ... inside` is the shapes of its two bounds. An item with no pattern and no shape is left out.

The site also keeps which of the `full_case` and `parallel_case` pragmas the case is written with. A case with the `full_case`
pragma, no `default` and every item read keeps the shape of its selector, so the judgment can count
how many selector values the items cover in each instance.

Every item also keeps the text of its first expression as a leaf, which the compiler has an entry for exactly when the
instance elaborates the case.
"""
from __future__ import annotations

from dataclasses import dataclass

from ...source_keys.keys import ModuleKey, SourcePosition
from ...source_keys.payloads import module_from_payload, module_to_payload, position_from_payload, position_to_payload
from ...vocabulary.expressions.case_style import CaseStyle
from ..assignments.width_sites import WidthSiteFamily
from ..expressions.width_shapes.model import ExprShape, Leaf, shape_from_payload, shape_to_payload
from ..expressions.width_shapes.leaves import leaves_of


@dataclass(frozen=True)
class PatternItem:
    """A literal item: `bits` has one character per bit (`0`, `1`, `x`, `z`, `?`), most significant first."""

    text: Leaf
    width: int
    bits: str


@dataclass(frozen=True)
class ValueItem:
    """An item that names or computes a constant: its value in the instance is judged from `shape`."""

    text: Leaf
    shape: ExprShape
    names: tuple[Leaf, ...]  # every name the expression reads: it has a value only when each of them is a constant


@dataclass(frozen=True)
class RangeItem:
    """A range `[low:high]` of a `case ... inside`."""

    text: Leaf
    low: ExprShape
    high: ExprShape


CaseItem = PatternItem | ValueItem | RangeItem


@dataclass(frozen=True)
class CaseItemsSite:
    position: SourcePosition
    module: ModuleKey | None
    style: CaseStyle
    items: tuple[CaseItem, ...]  # in source order, the `default` item not among them
    full_case: bool = False  # the case is written with the `full_case` pragma
    parallel_case: bool = False  # the case is written with the `parallel_case` pragma
    selector: ExprShape | None = None  # the selector, kept when the coverage of the items can be judged

    @property
    def order(self) -> tuple[str, int, tuple[str, int, int, int]]:
        return (self.position.path, self.position.offset, self.position.origin or ("", 0, 0, 0))

    def leaves(self) -> list[Leaf]:
        """Every leaf the judgment of the site looks up: the selector, the text of every item and the parts of every shape."""
        leaves = [] if self.selector is None else leaves_of(self.selector)
        for item in self.items:
            leaves.append(item.text)
            if isinstance(item, ValueItem):
                leaves.extend([*leaves_of(item.shape), *item.names])
            elif isinstance(item, RangeItem):
                leaves.extend(leaves_of(item.low) + leaves_of(item.high))
        return leaves

    def to_payload(self) -> dict:
        return {
            "family": WidthSiteFamily.CASE_ITEMS,
            **position_to_payload(self.position),
            "module": None if self.module is None else module_to_payload(self.module),
            "style": str(self.style),
            "items": [_item_payload(item) for item in self.items],
            "full_case": self.full_case,
            "parallel_case": self.parallel_case,
            "selector": None if self.selector is None else shape_to_payload(self.selector),
        }

    @classmethod
    def from_payload(cls, payload: dict) -> "CaseItemsSite":
        """Raises ValueError for another family or a malformed payload."""
        try:
            if WidthSiteFamily(payload["family"]) is not WidthSiteFamily.CASE_ITEMS:
                raise ValueError("not a case items site")
            module = payload["module"]
            return cls(
                position_from_payload(payload),
                None if module is None else module_from_payload(module),
                CaseStyle(payload["style"]),
                tuple(_item_from_payload(item) for item in payload["items"]),
                bool(payload["full_case"]),
                bool(payload["parallel_case"]),
                None if payload["selector"] is None else shape_from_payload(payload["selector"]),
            )
        except (KeyError, TypeError, ValueError, IndexError) as error:
            raise ValueError(f"case items site payload is malformed: {error}") from error


def _leaf_payload(leaf: Leaf) -> list:
    return [leaf.path, list(leaf.span), leaf.call_site and list(leaf.call_site), leaf.is_name]


def _leaf_from_payload(payload: list) -> Leaf:
    path, span, call_site, is_name = payload
    return Leaf(str(path), (int(span[0]), int(span[1])), bool(is_name), None if call_site is None else (str(call_site[0]), int(call_site[1])))


def _item_payload(item: CaseItem) -> dict:
    if isinstance(item, PatternItem):
        return {"form": "pattern", "text": _leaf_payload(item.text), "width": item.width, "bits": item.bits}
    if isinstance(item, ValueItem):
        return {
            "form": "value",
            "text": _leaf_payload(item.text),
            "shape": shape_to_payload(item.shape),
            "names": [_leaf_payload(name) for name in item.names],
        }
    return {"form": "range", "text": _leaf_payload(item.text), "low": shape_to_payload(item.low), "high": shape_to_payload(item.high)}


def _item_from_payload(payload: dict) -> CaseItem:
    text = _leaf_from_payload(payload["text"])
    form = payload["form"]
    if form == "pattern":
        return PatternItem(text, int(payload["width"]), str(payload["bits"]))
    if form == "value":
        return ValueItem(text, shape_from_payload(payload["shape"]), tuple(_leaf_from_payload(name) for name in payload["names"]))
    if form == "range":
        return RangeItem(text, shape_from_payload(payload["low"]), shape_from_payload(payload["high"]))
    raise ValueError(f"unknown case item form {form!r}")
