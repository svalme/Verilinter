"""The facts of one module combination in one generate scope, as the lookup a judgment reads.

Stage 3e stores, for each combination of a module and each generate scope of it, the width, signedness and constant of
every expression a site names. A judgment asks for a leaf of a site; this module turns the leaf into the key the stored
entries use and returns the entry. An entry that holds nothing known (two answers for one key) answers None.
"""
from __future__ import annotations

from collections.abc import Callable

from ...analysis.assignments.width_judgment import LeafFact
from ...analysis.assignments.width_sites import AssignmentWidthSite
from ...analysis.comparisons.comparison_sites import ComparisonWidthSite
from ...analysis.indexing.index_sites import IndexWidthSite
from ...analysis.case_coverage.case_items import CaseItemsSite
from ...analysis.operators.div_mod_sites import DivModSite
from ...analysis.port_connections.port_connection_sites import PortConnectionSite
from ...analysis.indexing.part_select_width_sites import PartSelectWidthSite
from ...analysis.indexing.select_sites import SelectWidthSite
from ...analysis.shifts.shift_sites import ShiftWidthSite
from ...analysis.expressions.width_shape_leaves import condition_leaves_of, leaves_of
from ...analysis.expressions.width_shapes import Leaf
from ...elaboration.combos_slices import Wanted
from ...elaboration.module_combos import Combination, ExpressionKey, ModuleCombinations
from ...source_keys.keys import SourceKey


def leaf_key(leaf: Leaf) -> ExpressionKey:
    """The key under which Stage 3e stores the expression a leaf stands for."""
    return SourceKey(leaf.path, leaf.span[0], leaf.span[1], leaf.call_site), leaf.is_name


def _case_item_leaves(site: CaseItemsSite) -> list[Leaf]:
    """The leaves of a case items site, as the judgment looks them up."""
    leaves = [] if site.selector is None else leaves_of(site.selector)
    for item in site.items:
        leaves.append(item.text)
        leaves.extend(getattr(item, "names", ()))
        for shape in getattr(item, "shape", None), getattr(item, "low", None), getattr(item, "high", None):
            if shape is not None:
                leaves.extend(leaves_of(shape))
    return leaves


def wanted_of(
    sites: list[AssignmentWidthSite],
    shifts: list[ShiftWidthSite] = (),
    comparisons: list[ComparisonWidthSite] = (),
    indexes: list[IndexWidthSite] = (),
    selects: list[SelectWidthSite] = (),
    part_widths: list[PartSelectWidthSite] = (),
    div_mods: list[DivModSite] = (),
    case_items: list[CaseItemsSite] = (),
    port_connections: list[PortConnectionSite] = (),
) -> Wanted:
    """The expressions Stage 2 looks up, by module: the leaves of both sides of every assignment site and of the operand and
    the amount of every shift site and the selector of every case site and the operands of every comparison site in a module."""
    wanted: Wanted = {}
    for site in sites:
        if site.module is None:
            continue
        keys = wanted.setdefault(site.module, set())
        for shape in (site.lhs, site.rhs, site.capacity_rhs):
            keys.update(leaf_key(leaf) for leaf in leaves_of(shape))
            keys.update(leaf_key(leaf) for leaf in condition_leaves_of(shape))
        keys.update(leaf_key(guard.condition) for guard in site.guards)
    for shift in shifts:
        if shift.module is None:
            continue
        keys = wanted.setdefault(shift.module, set())
        for shape in (shift.operand, shift.amount):
            keys.update(leaf_key(leaf) for leaf in leaves_of(shape))
    for comparison in comparisons:
        if comparison.module is None:
            continue
        keys = wanted.setdefault(comparison.module, set())
        for operand in (comparison.left, comparison.right):
            keys.update(leaf_key(leaf) for leaf in leaves_of(operand.shape))
    for index_site in indexes:
        if index_site.module is None:
            continue
        keys = wanted.setdefault(index_site.module, set())
        for select in index_site.selects:
            keys.update(leaf_key(leaf) for leaf in leaves_of(select.index))
    for select_site in selects:
        if select_site.module is None:
            continue
        keys = wanted.setdefault(select_site.module, set())
        keys.add(leaf_key(select_site.base))
        keys.update(leaf_key(guard.condition) for guard in select_site.guards)
        for selector in select_site.selectors:
            for operand in selector.operands:
                keys.update(leaf_key(leaf) for leaf in leaves_of(operand))
    for items_site in case_items:
        if items_site.module is not None:
            wanted.setdefault(items_site.module, set()).update(leaf_key(leaf) for leaf in _case_item_leaves(items_site))
    for division in div_mods:
        if division.module is not None:
            wanted.setdefault(division.module, set()).update([leaf_key(division.text), *(leaf_key(leaf) for leaf in leaves_of(division.divisor))])
    for connection in port_connections:
        if connection.module is not None:
            keys = wanted.setdefault(connection.module, set())
            keys.add(leaf_key(connection.instance))  # the ports of the instance are recorded under its name
            for shape in (connection.expr, connection.capacity_expr):
                keys.update(leaf_key(leaf) for leaf in leaves_of(shape))
    for part_width in part_widths:
        if part_width.module is not None:
            wanted.setdefault(part_width.module, set())  # the module is walked: its combinations say where the compiler rejected a width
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
