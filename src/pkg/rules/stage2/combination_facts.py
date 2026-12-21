"""The facts of one module combination in one generate scope, as the lookup a judgment reads.

Stage 3e stores, for each combination of a module and each generate scope of it, the width, signedness and constant of
every expression a site names. A judgment asks for a leaf of a site; this module turns the leaf into the key the stored
entries use and returns the entry. An entry that holds nothing known (two answers for one key) answers None.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Protocol

from ...analysis.transfers.leaf_facts import LeafFact
from ...analysis.call_arguments.call_argument_sites import CallArgumentSite
from ...analysis.port_connections.port_connection_sites import PortConnectionSite
from ...analysis.expressions.width_shapes.model import Leaf
from ...elaboration.combos.slices import Wanted
from ...elaboration.combos.model import Combination, ExpressionKey, ModuleCombinations
from ...source_keys.keys import ModuleKey, SourceKey


class Site(Protocol):
    """What `wanted_of` reads from a site of any family."""

    module: ModuleKey | None

    def leaves(self) -> list[Leaf]: ...


def leaf_key(leaf: Leaf) -> ExpressionKey:
    """The key under which Stage 3e stores the expression a leaf stands for."""
    return SourceKey(leaf.path, leaf.span[0], leaf.span[1], leaf.call_site), leaf.is_name


def wanted_of(*families: Iterable[Site]) -> Wanted:
    """The expressions Stage 2 looks up, by module: every leaf each site says its judgment reads (`leaves()`), and the key of the
    instance of each port connection and of each call argument. A module with a site is in the answer even when the site has no leaf: its combinations say
    where the compiler rejected a width or an index. Each argument is the sites of one family."""
    wanted: Wanted = {}
    for family in families:
        for site in family:
            if site.module is None:
                continue
            keys = wanted.setdefault(site.module, set())
            keys.update(leaf_key(leaf) for leaf in site.leaves())
            if isinstance(site, PortConnectionSite):
                keys.add(leaf_key(site.instance))  # the ports of the instance are recorded under its name
            elif isinstance(site, CallArgumentSite):
                keys.add(leaf_key(site.argument))  # the formal of the argument is recorded under its text
    return wanted


def users_of_combinations(found: ModuleCombinations) -> dict[int, list[str]]:
    """The instance paths that use each combination of a module, by the index of the combination."""
    users: dict[int, list[str]] = {}
    for path, index in found.instances.items():
        users.setdefault(index, []).append(path)
    return users


def scopes_holding(combination: Combination, leaves: list[Leaf]) -> list[str]:
    """The generate scopes of `combination` in which at least one of `leaves` has an entry, in a fixed order. The leaves of
    one site are written in one scope, so these are the scopes the site was elaborated in."""
    keys = [leaf_key(leaf) for leaf in leaves]
    return [scope for scope in sorted(combination.scopes) if any(key in combination.scopes[scope] for key in keys)]


def facts_of(combination: Combination, scope: str) -> Callable[[Leaf], LeafFact | None]:
    """The fact lookup of `combination` in `scope`."""
    entries = combination.scopes.get(scope, {})

    def fact(leaf: Leaf) -> LeafFact | None:
        entry = entries.get(leaf_key(leaf))
        return None if entry is None else LeafFact(*entry)

    return fact
