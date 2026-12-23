"""The widths of the expressions of each module, one entry per distinct width-relevant parameter combination.

Stage 3e records, for every module definition, the combinations of width-affecting parameter values its instances take,
the width, sign and compile-time constant that each expression has under each combination (nested under the path of the
generate scope the expression is in), and which instances use which combination. A module whose widths depend on no
parameter has one combination however many instances it has. The record holds plain data only: reading it back needs
no compilation. The stored form, sliced by the file a module is declared in, is in `combos/slices.py`."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import NamedTuple

from ...source_keys.generate_arm import GenerateArm
from ...source_keys.keys import ModuleKey, SourceKey
from ...vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason
from ...vocabulary.symbols.port_direction import PortDirection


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


class PortBinding(NamedTuple):
    """One port of an instance in one combination: what the child module declares for it, and, for a port the instance binds with
    `.*`, the expression the compiler connected. An explicit or ordered connection keeps no operand here: its expression is a leaf
    of the site, and the compiler's width for it is the port's own (an implicit conversion to the port type wraps it).

    `width` and `signed` are None for a port that is not an integral vector (a real, a string, an unpacked aggregate) and for an
    interface port. `is_type_parameter` says the port is declared with a type parameter of the child (`input data_t d`): the
    compiler resolved it for this instance, but a reader that compares ports across instances cannot. `child` is the module the
    instance is of, so a reader can ask whether that module was left incomplete by the walk's cap. `operand` is the entry of the
    connected expression with the conversion to the port type and the assignment of an output taken off; None when the compiler
    connected nothing, when the port takes its default, and for a port the instance does not bind with `.*`. `uses_default` says
    the compiler connected the default value the child declares for the port (a port left out of the list, a blank position, or a
    name `.*` did not find in the instantiating scope); an explicit empty connection `.p()` leaves the port open and uses none.
    `array_size` is the number of instances in the instance array this one belongs to (the product of its dimensions), 1 for
    an instance that is not an element of an array: each element gets a slice of a packed connection, so the connection is as
    wide as the port times this number. `four_state` and `operand_four_state` say whether the port and the operand can hold x and
    z (`logic`, `integer`) or only 0 and 1 (`bit`, `int`, `byte`): two vector types are equivalent only when both are 2-state or
    both 4-state. None where there is no integral type or no operand. `is_integral` is False for a port whose type is no integral vector
    (an unpacked array, a real, a string): it has no bit width to compare, and that is not an unknown width, which is a type the
    compiler could not resolve: that port says True and has no width."""

    port_name: str
    direction: PortDirection | None  # None for an interface port
    width: int | None
    signed: bool | None
    is_type_parameter: bool
    is_interface: bool
    child: ModuleKey | None
    operand: ExpressionEntry | None = None
    uses_default: bool = False
    array_size: int = 1
    four_state: bool | None = None
    operand_four_state: bool | None = None
    is_integral: bool = True


class ArgumentBinding(NamedTuple):
    """The formal argument a call passes one actual argument to, in one combination: what the called function or task declares
    for it. The actual is a leaf of its site, and the compiler's width for it is its own (an implicit conversion to the formal's
    type wraps an input, an assignment wraps an output).

    `width` and `signed` are None for a formal that is not an integral vector (a real, a string, an unpacked aggregate), which
    `is_integral` says: it has no bit width to compare, and that is not an unknown width. `direction` is the formal's: an input
    is assigned from the actual on entry, an output to the actual on return, an inout both ways. `formal_name` is the name the
    callee declares."""

    formal_name: str
    direction: PortDirection
    width: int | None
    signed: bool | None
    is_integral: bool = True


ExpressionKey = tuple[SourceKey, bool]  # the key of the text, and whether the expression is a bare name: a name inside a member access or select has the range of the whole access


ArrayKey = tuple[str, int, int]  # the normalized path, line and column of the declarator of an array


UNSET_PARAMETER_VALUE = "<unset>"  # how the compiler prints a parameter that has no default and was given no value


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
    # the ports of each instance, by generate scope and by the key of the instance's name, in the order the child declares them;
    # None when two declarations at one place (an instance array, a generate loop) gave different ports
    ports: dict[str, dict[ExpressionKey, tuple[PortBinding, ...] | None]] = field(default_factory=dict)

    # the formal argument each actual argument of a call is passed to, by generate scope and by the key of the actual's text; None
    # when two calls with the same text in one scope (a function body reached with two types) gave different formals
    arguments: dict[str, dict[ExpressionKey, ArgumentBinding | None]] = field(default_factory=dict)

    # each arm of a generate construct the compiler made a block for in this combination, and whether the combination elaborates it
    # (an arm of an `if` or `case` that its condition switches off, and anything inside one, is made and is not elaborated; a
    # loop's body is elaborated when it runs at least once). An arm with no entry is one the compiler made no block for, which
    # says nothing about it.
    arms: dict[GenerateArm, bool] = field(default_factory=dict)

    def add_arm(self, arm: GenerateArm, elaborated: bool) -> None:
        """Record an arm. The blocks that share one arm (the iterations of a loop) elaborate it when any of them does."""
        self.arms[arm] = self.arms.get(arm, False) or elaborated

    def add_argument(self, scope: str, key: ExpressionKey, binding: ArgumentBinding) -> None:
        """Record the formal the actual argument at `key` is passed to. Two answers that differ leave None: nothing is known."""
        found = self.arguments.setdefault(scope, {})
        if key not in found:
            found[key] = binding
        elif found[key] != binding:
            found[key] = None

    def add_ports(self, scope: str, key: ExpressionKey, bindings: tuple[PortBinding, ...]) -> None:
        """Record the ports of the instance named at `key`. Two answers that differ leave None: nothing is known."""
        found = self.ports.setdefault(scope, {})
        if key not in found:
            found[key] = bindings
        elif found[key] != bindings:
            found[key] = None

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
    # the place the analysis limits report names it at
    capped_at: tuple[str, int, int] | None = None
    parameter_free: set[ExpressionKey] = field(default_factory=set)

    @property
    def never_built(self) -> bool:
        """No combination of the module was built: every one has a parameter with no value (no default, and no instance gives it
        one) and recorded no expression. A module whose body was built is not this, even when one of its parameters has no
        value (a parameter whose default the compiler could not evaluate), and neither is a module whose sites all sit in
        generate branches no instance takes."""
        return bool(self.combinations) and all(
            not combination.scopes and any(value == UNSET_PARAMETER_VALUE for _, value in combination.params)
            for combination in self.combinations
        )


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
