"""The families of Stage 2 sites, one entry each: how its sites are collected in a walk, rebuilt from payloads and judged.

A new family adds one `SiteFamilySpec` to `SITE_FAMILIES` and one member to `WidthSiteFamily`. The collector
(`site_collector.py`), the whole-set judgment (`stage2.py`) and the worker arguments read the list, so none of them names a
family."""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from ..analysis.assignments.assignment_records import assignment_record
from ..analysis.assignments.width_sites import WidthSiteFamily, assignment_width_site
from ..analysis.expressions.site_guards import guards_above
from ..parser.syntax import comparison_operands, is_case_statement
from ..parser import site_node_kinds as kinds
from ..parser.syntax import is_divide_or_mod_expression, is_hierarchy_instantiation, is_indexed_part_select, is_invocation_expression, is_shift_expression
from ..rules.arrays_and_indexing.index_site_collection import index_width_site
from ..rules.arrays_and_indexing.index_stage2 import index_sites_of_payloads, judge_index_sites
from ..rules.arrays_and_indexing.part_select_width_collection import part_select_width_site
from ..rules.arrays_and_indexing.part_select_width_stage2 import judge_part_select_width_sites, part_select_width_sites_of_payloads
from ..rules.arrays_and_indexing.select_site_collection import is_select_of_name, select_width_site
from ..rules.arrays_and_indexing.select_stage2 import judge_select_sites, select_sites_of_payloads
from ..rules.conditional_and_case_statements.case_item_site_collection import case_items_site
from ..rules.parameters_and_generate_logic.case_generate_items_stage2 import case_generate_sites_of_payloads, judge_case_generate_sites
from ..rules.parameters_and_generate_logic.case_generate_site_collection import case_generate_items_site
from ..rules.conditional_and_case_statements.case_items_stage2 import case_items_sites_of_payloads, judge_case_items_sites
from ..rules.operators_and_expressions.div_mod_site_collection import div_mod_site
from ..rules.operators_and_expressions.div_mod_stage2 import div_mod_sites_of_payloads, judge_div_mod_sites
from ..rules.width_and_signedness.assignment_stage2 import judge_sites, sites_of_payloads
from ..rules.width_and_signedness.call_argument_site_collection import call_argument_sites
from ..rules.width_and_signedness.call_argument_stage2 import call_argument_sites_of_payloads, judge_call_argument_sites
from ..rules.width_and_signedness.comparison_site_collection import comparison_width_site
from ..rules.width_and_signedness.comparison_stage2 import comparison_sites_of_payloads, judge_comparison_sites
from ..rules.width_and_signedness.port_connection_site_collection import port_connection_sites
from ..rules.width_and_signedness.port_connection_stage2 import judge_port_sites, port_connection_sites_of_payloads
from ..rules.width_and_signedness.shift_site_collection import shift_width_site
from ..rules.width_and_signedness.shift_stage2 import judge_shift_sites, shift_sites_of_payloads
from ..source_keys.keys import ModuleKey, module_key

_UNSET = object()


class SiteVisit:
    """The node the walk is at, with the facts several families read from it, each made once and only when a family asks.

    One visit lives as long as the collector of a file. `at` moves it to the next node."""

    def __init__(self) -> None:
        self.vnode: Any = None
        self.ctx: Any = None
        self._manager: Any = None
        self._record: Any = _UNSET
        self._frame: object | None = None  # the module frame of the last site, and the key of its module
        self._module: ModuleKey | None = None

    def at(self, vnode: object, ctx: object) -> None:
        self.vnode, self.ctx = vnode, ctx
        self._manager = None
        self._record = _UNSET

    @property
    def raw(self) -> Any:
        return self.vnode.raw

    @property
    def manager(self) -> Any:
        if self._manager is None:
            self._manager = self.vnode.tree.sourceManager
        return self._manager

    @property
    def record(self) -> Any:
        """The assignment record of the node (the one the rules read from the module cache), or None."""
        if self._record is _UNSET:
            self._record = assignment_record(self.ctx, self.vnode)
        return self._record

    @property
    def module(self) -> ModuleKey | None:
        frame = self.ctx.module_frame
        if frame is None:
            return None
        if frame is not self._frame:  # a module's sites follow one another, so its key is made once
            self._frame, self._module = frame, module_key(self.manager, frame.module_raw)
        return self._module


def _one(site: object | None) -> tuple[object, ...]:
    return () if site is None else (site,)


def _assignments(visit: SiteVisit) -> Iterable[object]:
    record = visit.record
    if record is None:
        return ()
    return _one(assignment_width_site(record, visit.manager, visit.module, guards_above(visit.ctx, visit.manager)))


def _comparisons(visit: SiteVisit) -> Iterable[object]:
    if comparison_operands(visit.raw) is None:
        return ()
    return _one(comparison_width_site(visit.vnode, visit.ctx, visit.manager, visit.module))


def _shifts(visit: SiteVisit) -> Iterable[object]:
    if not is_shift_expression(visit.raw):
        return ()
    return _one(shift_width_site(visit.vnode, visit.manager, visit.module))


def _indexes(visit: SiteVisit) -> Iterable[object]:
    record = visit.record
    if record is None:
        return ()
    return _one(index_width_site(record, visit.ctx, visit.manager, visit.module))


def _selects(visit: SiteVisit) -> Iterable[object]:
    if not is_select_of_name(visit.raw):
        return ()
    return _one(select_width_site(visit.vnode, visit.ctx, visit.manager, visit.module))


def _part_widths(visit: SiteVisit) -> Iterable[object]:
    if not is_indexed_part_select(visit.raw):
        return ()
    return _one(part_select_width_site(visit.vnode, visit.manager, visit.module))


def _div_mods(visit: SiteVisit) -> Iterable[object]:
    if not is_divide_or_mod_expression(visit.raw):
        return ()
    return _one(div_mod_site(visit.vnode, visit.manager, visit.module))


def _case_items(visit: SiteVisit) -> Iterable[object]:
    if not is_case_statement(visit.raw):
        return ()
    return _one(case_items_site(visit.vnode, visit.manager, visit.module))


def _case_generate_items(visit: SiteVisit) -> Iterable[object]:
    return _one(case_generate_items_site(visit.vnode, visit.manager, visit.module))


def _port_connections(visit: SiteVisit) -> Iterable[object]:
    if not is_hierarchy_instantiation(visit.raw):
        return ()
    return port_connection_sites(visit.vnode, visit.manager, visit.module)


def _call_arguments(visit: SiteVisit) -> Iterable[object]:
    if not is_invocation_expression(visit.raw):
        return ()
    return call_argument_sites(visit.vnode, visit.ctx, visit.manager, visit.module)


@dataclass(frozen=True)
class SiteFamilySpec:
    """What the pipeline does with one family of sites."""

    family: WidthSiteFamily
    sites_at: Callable[[SiteVisit], Iterable[object]]  # the sites at the node of a walk (none for most nodes)
    from_payloads: Callable[[list[dict]], list]  # the sites of this family among the stored payloads
    judge_family: Callable[[list, Any], list]  # the outcomes of the sites against the elaborated combinations
    # The syntax kinds of the nodes at which `sites_at` can return a site; at a node of any other kind it returns none, so the
    # collector does not ask. Every kind a family's own test accepts is here: a kind left out is a site lost, and
    # `tests/pipeline/test_site_collector_kinds.py` compares the collector with one that asks every family at every node.
    kinds: frozenset[object]


# The order is the order of the stored payloads of a file (`WidthSiteFamily`), which the per-file cache keeps.
SITE_FAMILIES: tuple[SiteFamilySpec, ...] = (
    SiteFamilySpec(WidthSiteFamily.ASSIGNMENT, _assignments, sites_of_payloads, judge_sites, kinds.ASSIGNMENT_RECORD_KINDS),
    SiteFamilySpec(
        WidthSiteFamily.COMPARISON, _comparisons, comparison_sites_of_payloads, judge_comparison_sites,
        kinds.COMPARISON_KINDS,
    ),
    SiteFamilySpec(WidthSiteFamily.SHIFT, _shifts, shift_sites_of_payloads, judge_shift_sites, kinds.SHIFT_KINDS),
    SiteFamilySpec(WidthSiteFamily.INDEX, _indexes, index_sites_of_payloads, judge_index_sites, kinds.ASSIGNMENT_RECORD_KINDS),
    SiteFamilySpec(
        WidthSiteFamily.SELECT, _selects, select_sites_of_payloads, judge_select_sites, kinds.SELECT_OF_NAME_KINDS
    ),
    SiteFamilySpec(
        WidthSiteFamily.PART_SELECT_WIDTH, _part_widths, part_select_width_sites_of_payloads, judge_part_select_width_sites,
        kinds.INDEXED_PART_SELECT_KINDS,
    ),
    SiteFamilySpec(
        WidthSiteFamily.DIV_MOD, _div_mods, div_mod_sites_of_payloads, judge_div_mod_sites,
        kinds.DIVIDE_OR_MOD_KINDS,
    ),
    SiteFamilySpec(
        WidthSiteFamily.CASE_ITEMS, _case_items, case_items_sites_of_payloads, judge_case_items_sites, kinds.CASE_STATEMENT_KINDS
    ),
    SiteFamilySpec(
        WidthSiteFamily.PORT_CONNECTION, _port_connections, port_connection_sites_of_payloads, judge_port_sites,
        kinds.HIERARCHY_INSTANTIATION_KINDS,
    ),
    SiteFamilySpec(
        WidthSiteFamily.CALL_ARGUMENT, _call_arguments, call_argument_sites_of_payloads, judge_call_argument_sites,
        kinds.INVOCATION_KINDS,
    ),
    SiteFamilySpec(
        WidthSiteFamily.CASE_GENERATE_ITEMS, _case_generate_items, case_generate_sites_of_payloads,
        judge_case_generate_sites, kinds.CASE_GENERATE_KINDS,
    ),
)

ALL_FAMILIES: frozenset[WidthSiteFamily] = frozenset(spec.family for spec in SITE_FAMILIES)
