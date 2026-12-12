"""The widths of the expressions of each module, one entry per distinct width-relevant parameter combination.

Stage 3e records, for every module definition, the combinations of width-affecting parameter values its instances take,
the width, sign and compile-time constant that each expression has under each combination (nested under the path of the
generate scope the expression is in), and which instances use which combination. A module whose widths depend on no
parameter has one combination however many instances it has. The record holds plain data only: reading it back needs
no compilation. The stored form, sliced by the file a module is declared in, is in `combos_slices.py`."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import NamedTuple

from ..source_keys.keys import ModuleKey, SourceKey
from ..vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason


class ExpressionEntry(NamedTuple):
    """What one expression is in one combination: its width, its signedness, the compile-time constant when it has one, and
    whether the type of a named constant came from its own value (a parameter with no type and no range: an override changes
    it, so nobody declared its width). `missing` says why there is no constant: it is None exactly when `constant` is not.
    `ranges` holds the packed dimensions of a named vector as (left, right), outermost first, read from its resolved type so a
    typedef gives what the written range does; it is empty for any other expression and for a name with no packed array."""

    width: int
    signed: bool
    constant: int | None
    from_value: bool
    missing: ConstantUnknownReason | None = None
    ranges: tuple[tuple[int, int], ...] = ()


ExpressionKey = tuple[SourceKey, bool]  # the key of the text, and whether the expression is a bare name: a name inside a member access or select has the range of the whole access


ArrayKey = tuple[str, int, int]  # the normalized path, line and column of the declarator of an array


@dataclass
class Combination:
    """One distinct assignment of the width-affecting parameters of a module, and the expressions under it."""

    params: tuple[tuple[str, str], ...]
    scopes: dict[str, dict[ExpressionKey, ExpressionEntry | None]] = field(default_factory=dict)
    # the unpacked dimension sizes (outermost first) each array of the module has under this combination; None when two
    # declarations at one place (a generate loop) gave different sizes
    arrays: dict[ArrayKey, tuple[int, ...] | None] = field(default_factory=dict)
    # where the compiler rejected the width of an indexed part select (`a[b +: w]`) in this combination: the place of the error,
    # inside the width written. The compiler makes the whole assignment invalid, so no entry holds the width's value.
    rejected_widths: set[SourceKey] = field(default_factory=set)

    def add_array(self, key: ArrayKey, sizes: tuple[int, ...]) -> None:
        """Record the sizes an array has in this combination. Two answers for one declaration that differ leave None."""
        if key not in self.arrays:
            self.arrays[key] = sizes
        elif self.arrays[key] != sizes:
            self.arrays[key] = None

    def add(self, scope: str, key: ExpressionKey, entry: ExpressionEntry | None) -> None:
        """Record what the expression at `key` is. Two answers for one key in one scope of one combination (a generate
        loop's control expression meets each value of its variable, text that means two things, a function body reached
        with two types) agree on the width, sign, packed ranges and origin of the type or they do not. If they agree, only the constant is dropped when it
        differs. If they do not, `None` is left: nothing is known."""
        entries = self.scopes.setdefault(scope, {})
        if key not in entries:
            entries[key] = entry
            return
        known = entries[key]
        if known is None or entry is None or (known.width, known.signed, known.from_value, known.ranges) != (entry.width, entry.signed, entry.from_value, entry.ranges):
            entries[key] = None
        elif known.constant != entry.constant:
            entries[key] = ExpressionEntry(known.width, known.signed, None, known.from_value, ConstantUnknownReason.CONFLICTING, known.ranges)


@dataclass
class ModuleCombinations:
    """The combinations of one module definition and the instances that use each."""

    combinations: list[Combination] = field(default_factory=list)
    instances: dict[str, int] = field(default_factory=dict)  # instance path -> index of its combination
    # The walk reached its cap on the bodies of this module (or of a module it takes its parameter values from), so the
    # combinations are those it walked and no more. The expressions among them whose width cannot depend on a parameter
    # are `parameter_free`: their width is the same in the bodies that were not walked.
    limited: bool = False
    # where the module is declared (normalized path, line, column) when the walk reached its cap on this module itself:
    # the place of its `ELABORATION_LIMIT` warning
    capped_at: tuple[str, int, int] | None = None
    parameter_free: set[ExpressionKey] = field(default_factory=set)


class ModuleCombosRecord:
    """The combinations of every module definition of a compiled file set, by the key of the module."""

    def __init__(self) -> None:
        self.modules: dict[ModuleKey, ModuleCombinations] = {}
        self.saw_outward_reference = False  # set when asked to watch: an expression names something outside its own instance
        self.watched_errors = 0  # set when asked to watch: compile errors located in the watched files
        # set when asked to compare: a module that names something outside its own instance had, with the same parameters,
        # other widths in another instance of the replay (the record holds one answer for each module and parameters)
        self.ancestor_collision = False
        self.names_outside_instance = False  # set when asked to watch: some body names something outside its own instance

    @property
    def limited_modules(self) -> set[tuple[str, str, int, int]]:
        """The modules the walk capped, as (name, path, line, column): what the cap warning is written from."""
        return {(key.name, *found.capped_at) for key, found in self.modules.items() if found.capped_at is not None}

    def module(self, key: ModuleKey) -> ModuleCombinations:
        return self.modules.setdefault(key, ModuleCombinations())
