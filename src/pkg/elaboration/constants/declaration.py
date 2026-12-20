"""What a module definition says about its parameters and localparams, the same in every instance.

An instance supplies values; the declaration says what kind of name it is, whether an instance can override it, whether its
type was written or comes from its value, and which other parameters its value is computed from. These facts come from the
syntax of the definition alone, so they can be kept per file. The value of a name in one instance is a different fact and
is not here.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from ..combos.parameter_invariance import declarator_dependencies, parameter_declarators
from ..type_origin import TypeOrigin


class ConstantKind(StrEnum):
    PARAMETER = "parameter"  # an instance may override it
    LOCALPARAM = "localparam"  # no instance can override it; its value may still follow a parameter
    TYPE_PARAMETER = "type_parameter"  # `parameter type T`: a type, not a number


@dataclass(frozen=True)
class ConstantDeclaration:
    """One parameter or localparam of a module definition."""

    name: str
    kind: ConstantKind
    type_origin: TypeOrigin | None  # None for a type parameter
    has_default: bool  # a `parameter int P` with no default must be given a value by every instance
    reads: frozenset[str]  # the names its initializer reads
    depends_on_parameters: frozenset[str]  # the overridable parameters its value follows, itself included when it is one
    reads_other_names: frozenset[str]  # names reached that this module does not declare (a package member, a function)

    @property
    def varies_by_instance(self) -> bool:
        """True when two instances can give it different values: it is overridable, or computed from something that is."""
        return bool(self.depends_on_parameters)

    @property
    def is_self_contained(self) -> bool:
        """True when its value is computed only from names this module declares, so the definition alone settles whether
        it varies by instance. A name read from outside (a package constant, a function call) can hide a dependence."""
        return not self.reads_other_names


def constant_declarations(module_syntax: object) -> dict[str, ConstantDeclaration]:
    """The parameters and localparams declared at the top of a module definition, by name.

    A declaration inside a generate block belongs to the block and is not listed. The dependence of a localparam follows
    the initializers of this module's declarations, so `localparam AW = $clog2(DEPTH)` depends on `DEPTH` and a localparam
    initialized with a literal depends on nothing."""
    declarators = parameter_declarators(module_syntax)
    dependencies = declarator_dependencies(module_syntax)
    overridable = {d.name for d in declarators if not d.is_local and not d.is_type}
    declared = {d.name for d in declarators}
    result: dict[str, ConstantDeclaration] = {}
    for d in declarators:
        reached, outside = _reach(d.name, dependencies, declared)
        if d.is_type:
            kind = ConstantKind.TYPE_PARAMETER
        else:
            kind = ConstantKind.LOCALPARAM if d.is_local else ConstantKind.PARAMETER
        origin = None if d.is_type else (TypeOrigin.FROM_VALUE if d.is_untyped else TypeOrigin.WRITTEN)
        result[d.name] = ConstantDeclaration(
            name=d.name,
            kind=kind,
            type_origin=origin,
            has_default=_has_default(d.declarator),
            reads=dependencies.get(d.name, frozenset()),
            depends_on_parameters=frozenset(reached & overridable | ({d.name} if d.name in overridable else set())),
            reads_other_names=frozenset(outside),
        )
    return result


def _has_default(declarator: object) -> bool:
    """True when the declaration gives the name a default (`= 3`, or `= logic` for a type parameter)."""
    return getattr(declarator, "initializer", None) is not None or getattr(declarator, "assignment", None) is not None


def _reach(name: str, dependencies: dict[str, frozenset[str]], declared: set[str]) -> tuple[set[str], set[str]]:
    """The declared names `name` is computed from, directly or through other declarations, and the names it reads that are
    not declared constants of the module. A chain is at most as long as the declarations."""
    reached: set[str] = set()
    outside: set[str] = set()
    pending = [name]
    seen = {name}
    while pending:
        current = pending.pop()
        for read in dependencies.get(current, frozenset()):
            if read in declared:
                reached.add(read)
                if read not in seen:
                    seen.add(read)
                    pending.append(read)
            else:
                outside.add(read)
    return reached, outside
