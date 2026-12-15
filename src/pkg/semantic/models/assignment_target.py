from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..symbol import Symbol


class AssignmentTarget:
    """Represents a resolved target of an assignment construct.

    Unifies whole-symbol targets (`assign a = ...;`) with indexed, sliced, or
    part-selected targets (`assign a[i] = ...;`, `assign a[7:0] = ...;`). A concatenated
    left-hand side (`assign {a, b} = ...;`) has one target for each member. A target carries no
    width: the width of a write is the compiler's, judged per instance.

    `reference` is the syntax node of the written reference (`v[3:0]`, `s.a`), None when there is none.
    `write_region` is the part of the symbol written (see `semantic.write_region`); empty for the whole symbol.

    Delegates all other symbol attributes (declarations, uses, scope, etc.)
    transparently to `base_symbol` when `base_symbol` is present.
    """

    def __init__(
        self,
        base_symbol: Symbol | None = None,
        is_sliced: bool = False,
        selectors: list[object] | None = None,
        write_region: tuple[tuple[object, ...], ...] = (),
        reference: object | None = None,
    ) -> None:
        self.base_symbol = base_symbol
        self.is_sliced = is_sliced
        self.selectors = list(selectors or [])
        self.write_region = write_region
        self.reference = reference

    def __getattr__(self, name: str) -> object:
        if self.base_symbol is not None:
            return getattr(self.base_symbol, name)
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")

    def __repr__(self) -> str:
        name = getattr(self.base_symbol, "name", "<unnamed>")
        return f"AssignmentTarget({name}[...])" if self.is_sliced else f"AssignmentTarget({name})"
