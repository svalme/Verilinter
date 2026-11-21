"""Determines which parameters of a module definition can affect expression bit widths.

Parameters that are read only in the initializers of declarations nothing else reads cannot alter
expression widths inside the module. Instances of a
module whose width-affecting parameters are identical share the same internal widths,
allowing elaboration walks to safely skip redundant instances.

Mathematical Invariance Model:
  1. Parameter Set Partitioning:
     A module's overridable parameters P are partitioned into two disjoint sets:
       P = P_width U P_invariant
     Where P_invariant includes metadata (e.g. IDs, debug flags, recursion counters)
     that do not participate in types or sizing expressions.

  2. Dependency Graph (DAG) and Transitive Closure:
     Direct references D_direct are the names read anywhere except in a declaration's initializer.
     Local declarations induce directed edges:
       declarator_name -> referenced_identifiers
     The complete set of width-affecting identifiers is the transitive closure:
       Closure(D_direct) = D_direct U { ref | decl in Closure(D_direct) and ref in Deps(decl) }
     Because SystemVerilog localparameter dependencies are strictly acyclic (a DAG),
     the closure converges in at most |Localparams| rounds without unbounded while loops.

  3. Canonical Projection:
     P_width = Closure(D_direct) INTERSECT P_overridable
     If P_width is empty, the module is 100% width-invariant and walked exactly once.
"""
from __future__ import annotations

from collections import Counter

import pyslang as sl


def _identifier_counts(node: object) -> Counter[str]:
    """How often each name is read inside `node`, counting every occurrence in the syntax below it."""
    counts: Counter[str] = Counter()
    if node is None:
        return counts

    def visit(current: object) -> None:
        if getattr(current, "kind", None) == sl.SyntaxKind.IdentifierName:
            counts[str(current.identifier.valueText)] += 1

    node.visit(visit)
    return counts


def find_width_affecting_parameters(
    definition_syntax: object,
    parameters: tuple[object, ...],
) -> frozenset[str]:
    """Return the subset of overridable parameter names that can alter expression widths in this module.

    Type parameters and untyped parameters are always considered width-affecting.
    Typed value parameters are width-affecting if they are read (directly or
    transitively through declared names) anywhere but in an unused declaration's initializer.
    Local parameters cannot be overridden from outside, so they are excluded.
    """
    width_params: set[str] = set()
    overridable_param_names: set[str] = set()

    for parameter in parameters:
        if getattr(parameter, "isLocalParam", False):
            continue
        name = parameter.name
        overridable_param_names.add(name)
        if parameter.kind == sl.SymbolKind.TypeParameter:
            width_params.add(name)
            continue
        declared_type = getattr(parameter, "declaredType", None)
        type_syntax = getattr(declared_type, "typeSyntax", None) if declared_type else None
        if (
            type_syntax is not None
            and type_syntax.kind == sl.SyntaxKind.ImplicitType
            and not getattr(type_syntax, "dimensions", None)
        ):
            # Untyped overridable parameters take their width from the override value.
            width_params.add(name)

    if definition_syntax is None:
        return frozenset(overridable_param_names)

    # A name read anywhere except in the initializer of a declaration (a generate condition, a replication count,
    # a select, a dimension, a cast, a parameter override of a child) can change widths or which expressions exist.
    # A name read only in initializers matters only if the declared name does.
    total = _identifier_counts(definition_syntax)
    in_initializers: Counter[str] = Counter()
    declaration_dependencies: dict[str, set[str]] = {}

    def inspect_syntax(node: object) -> None:
        if getattr(node, "kind", None) != sl.SyntaxKind.Declarator:
            return
        initializer_counts = _identifier_counts(getattr(node, "initializer", None))
        in_initializers.update(initializer_counts)
        declaration_dependencies.setdefault(str(node.name.valueText), set()).update(initializer_counts)

    definition_syntax.visit(inspect_syntax)

    needed = {name for name, count in total.items() if count > in_initializers[name]}
    # Follow declared names to the names in their initializers; a chain is at most as long as the declarations.
    for _ in range(len(declaration_dependencies) + 1):
        before = len(needed)
        for name, references in declaration_dependencies.items():
            if name in needed:
                needed |= references
        if len(needed) == before:
            break

    width_params.update(needed & overridable_param_names)
    return frozenset(width_params)
