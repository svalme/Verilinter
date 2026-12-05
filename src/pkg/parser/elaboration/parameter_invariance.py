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

  4. Flow across instances:
     A name read only in the override of a child instance's parameter (`child #(P * 2)`) is width-affecting only
     if that child parameter is. The child's answer is the same question about another definition, so the
     analysis is a least fixpoint over the definitions of one compilation (`ParameterFlow`); a cycle of overrides
     that reaches no width position never enters the set. A child that is not found, a target that cannot be
     resolved, and a name that is also a member of a hierarchical reference keep the name width-affecting.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Callable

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


@dataclass
class _OverrideSite:
    """One parameter override of a child instance: `child #(.W(expr))` or `child #(expr)`."""

    child: str
    target: str | None  # the child parameter named, or None for a positional override
    position: int  # index among the overrides, used when `target` is None
    names: frozenset[str]  # the names read in the override expression


@dataclass
class _DefinitionFacts:
    overridable: tuple[str, ...]  # parameters an instantiation may override, in declaration order
    always: frozenset[str]  # type parameters and untyped parameters
    direct: frozenset[str]  # names read outside declaration initializers and outside override sites
    dependencies: dict[str, set[str]]  # declared name -> names in its initializer
    sites: list[_OverrideSite]
    hierarchical: frozenset[str]  # member names of hierarchical references


def _is_token(node: object) -> bool:
    return isinstance(node, sl.Token)


def _declared_parameters(syntax: object) -> tuple[tuple[str, ...], frozenset[str]]:
    """The overridable parameters of a definition in declaration order, and those that are always width-affecting.

    The parameter port list decides when there is one; otherwise the parameters declared in the body. A declaration
    with no keyword continues the keyword before it, and a `localparam` is not overridable."""
    port_list = getattr(getattr(syntax, "header", None), "parameters", None)
    if port_list is not None:
        declarations = [d for d in port_list.declarations if not _is_token(d)]
    else:
        declarations = [
            member.parameter
            for member in getattr(syntax, "members", None) or []
            if getattr(member, "kind", None) == sl.SyntaxKind.ParameterDeclarationStatement
        ]
    overridable: list[str] = []
    always: set[str] = set()
    local = False
    for declaration in declarations:
        keyword = str(getattr(getattr(declaration, "keyword", None), "valueText", "") or "")
        if keyword == "localparam":
            local = True
        elif keyword == "parameter":
            local = False
        if local:
            continue
        is_type = declaration.kind == sl.SyntaxKind.TypeParameterDeclaration
        type_syntax = None if is_type else getattr(declaration, "type", None)
        untyped = (
            type_syntax is not None
            and type_syntax.kind == sl.SyntaxKind.ImplicitType
            and not getattr(type_syntax, "dimensions", None)
        )
        for declarator in declaration.declarators:
            if _is_token(declarator):
                continue
            name = str(declarator.name.valueText)
            overridable.append(name)
            if is_type or untyped:
                always.add(name)
    return tuple(overridable), frozenset(always)


def overridable_parameter_names(syntax: object) -> tuple[str, ...]:
    """The parameters of a module definition that an instance may override, in declaration order. A position in an
    ordered override (`#(10, logic, 20)`) names the parameter at that place in this list, a type parameter included."""
    return _declared_parameters(syntax)[0]


def _override_site(override: object, child: str, position: int, counts: Counter[str]) -> _OverrideSite:
    name = getattr(override, "name", None)
    named = override.kind == sl.SyntaxKind.NamedParamAssignment and name is not None
    return _OverrideSite(child, str(name.valueText) if named else None, position, frozenset(counts))


def _definition_facts(syntax: object) -> _DefinitionFacts:
    overridable, always = _declared_parameters(syntax)
    total: Counter[str] = Counter()
    in_initializers: Counter[str] = Counter()
    in_overrides: Counter[str] = Counter()
    dependencies: dict[str, set[str]] = {}
    sites: list[_OverrideSite] = []
    hierarchical: set[str] = set()

    def inspect(node: object) -> None:
        kind = getattr(node, "kind", None)
        if kind == sl.SyntaxKind.IdentifierName:
            total[str(node.identifier.valueText)] += 1
        elif kind == sl.SyntaxKind.Declarator:
            initializer_counts = _identifier_counts(getattr(node, "initializer", None))
            in_initializers.update(initializer_counts)
            dependencies.setdefault(str(node.name.valueText), set()).update(initializer_counts)
        elif kind == sl.SyntaxKind.HierarchyInstantiation:
            assignment = getattr(node, "parameters", None)
            if assignment is None:
                return
            child = str(getattr(getattr(node, "type", None), "valueText", "") or "")
            position = 0
            for override in assignment.parameters:
                if _is_token(override):
                    continue
                counts = _identifier_counts(getattr(override, "expr", None))
                in_overrides.update(counts)
                sites.append(_override_site(override, child, position, counts))
                position += 1
        elif kind == sl.SyntaxKind.ScopedName:
            separator = getattr(node, "separator", None)
            right = getattr(node, "right", None)
            is_member = getattr(separator, "kind", None) == sl.TokenKind.Dot
            if is_member and getattr(right, "kind", None) == sl.SyntaxKind.IdentifierName:
                hierarchical.add(str(right.identifier.valueText))

    syntax.visit(inspect)
    direct = frozenset(name for name, count in total.items() if count > in_initializers[name] + in_overrides[name])
    return _DefinitionFacts(overridable, always, direct, dependencies, sites, frozenset(hierarchical))


def _close(needed: set[str], dependencies: dict[str, set[str]]) -> None:
    """Add the names in the initializers of every needed declared name, until nothing is added (a chain is at most as
    long as the declarations)."""
    for _ in range(len(dependencies) + 1):
        before = len(needed)
        for name, references in dependencies.items():
            if name in needed:
                needed |= references
        if len(needed) == before:
            break


DefinitionKey = tuple[int, int]


def _key_of(definition: object) -> DefinitionKey:
    location = definition.location
    return (location.buffer.id, location.offset)


def _overridable_names(parameters: tuple[object, ...]) -> set[str]:
    return {p.name for p in parameters if not getattr(p, "isLocalParam", False)}


class ParameterFlow:
    """Which parameters of each definition can change an expression width, solved across the instances of one
    compilation. Built once per build and asked once per instance body."""

    def __init__(
        self,
        facts: dict[DefinitionKey, _DefinitionFacts],
        resolve: Callable[[str], DefinitionKey | None],
    ) -> None:
        self._facts = facts
        self._resolve = resolve
        self._hierarchical: frozenset[str] = frozenset().union(*(f.hierarchical for f in facts.values()))
        self._width: dict[DefinitionKey, set[str]] = {key: self._initial(f) for key, f in facts.items()}
        self._solve()

    @classmethod
    def from_compilation(cls, compilation: sl.Compilation, scope: object) -> "ParameterFlow":
        """The analysis of every definition of `compilation`. `scope` is where a child module is looked up by name."""
        facts: dict[DefinitionKey, _DefinitionFacts] = {}
        for definition in compilation.getDefinitions():
            syntax = getattr(definition, "syntax", None)
            if syntax is not None:
                facts[_key_of(definition)] = _definition_facts(syntax)
        found: dict[str, DefinitionKey | None] = {}

        def resolve(name: str) -> DefinitionKey | None:
            if name not in found:
                result = compilation.tryGetDefinition(name, scope).definition if name else None
                found[name] = _key_of(result) if result is not None else None
            return found[name]

        return cls(facts, resolve)

    @classmethod
    def of_one_definition(cls, syntax: object) -> "ParameterFlow":
        """The analysis of a single definition with every override site unresolved: the answer when no child is seen."""
        return cls({(0, 0): _definition_facts(syntax)}, lambda _name: None)

    def width_affecting(self, definition: object, parameters: tuple[object, ...]) -> frozenset[str]:
        """The overridable parameters of `definition` that can alter an expression width. A definition the analysis
        did not read answers with every overridable parameter."""
        overridable = _overridable_names(parameters)
        width = self._width.get(_key_of(definition))
        return frozenset(overridable if width is None else width & overridable)

    def of_the_one_definition(self, parameters: tuple[object, ...]) -> frozenset[str]:
        return frozenset(self._width[(0, 0)] & _overridable_names(parameters))

    def _initial(self, facts: _DefinitionFacts) -> set[str]:
        needed = set(facts.direct) | set(facts.always)
        needed |= self._hierarchical & set(facts.overridable)
        _close(needed, facts.dependencies)
        return needed

    def _solve(self) -> None:
        # a round that changes anything adds a name, so the number of names bounds the rounds
        bound = sum(len(f.overridable) + len(f.dependencies) + len(f.direct) + 1 for f in self._facts.values()) + 1
        for _ in range(bound):
            changed = False
            for key, facts in self._facts.items():
                needed = self._width[key]
                before = len(needed)
                for site in facts.sites:
                    if self._site_needs_names(site):
                        needed |= site.names
                _close(needed, facts.dependencies)
                changed = changed or len(needed) != before
            if not changed:
                break

    def _site_needs_names(self, site: _OverrideSite) -> bool:
        """True when the names in the override must count: the child parameter is width-affecting, or it cannot be told."""
        child_key = self._resolve(site.child)
        child = self._facts.get(child_key) if child_key is not None else None
        if child is None:
            return True
        if site.target is not None:
            target = site.target
        elif site.position < len(child.overridable):
            target = child.overridable[site.position]
        else:
            return True
        if target not in child.overridable:
            return True
        return target in self._width[child_key]


def find_width_affecting_parameters(
    definition_syntax: object,
    parameters: tuple[object, ...],
) -> frozenset[str]:
    """Return the subset of overridable parameter names that can alter expression widths in this module.

    Type parameters and untyped parameters are always considered width-affecting. Typed value parameters are
    width-affecting if they are read (directly or transitively through declared names) anywhere but in a
    declaration initializer. Local parameters cannot be overridden from outside, so they are excluded. A name read in
    the override of a child instance counts, because this entry reads one definition and sees no child; the analysis
    that follows overrides into children is `ParameterFlow`.
    """
    if definition_syntax is None:
        return frozenset(_overridable_names(parameters))
    return ParameterFlow.of_one_definition(definition_syntax).of_the_one_definition(parameters)
