"""Collects the Stage 2 check sites of one file during its walk, to be judged against the elaborated design.

The families are assignments, comparisons, shifts, indexes, selects, part widths, divisions and modulos, case items,
port connections and call arguments. Each is collected only when a rule that needs it is selected."""
from __future__ import annotations

from ..analysis.assignments.assignment_records import assignment_record
from ..analysis.expressions.site_guards import guards_above
from ..analysis.assignments.width_sites import AssignmentWidthSite, assignment_width_site
from ..analysis.comparisons.comparison_sites import ComparisonWidthSite
from ..analysis.indexing.index_sites import IndexWidthSite
from ..analysis.case_coverage.case_items import CaseItemsSite
from ..analysis.operators.div_mod_sites import DivModSite
from ..analysis.call_arguments.call_argument_sites import CallArgumentSite
from ..analysis.port_connections.port_connection_sites import PortConnectionSite
from ..analysis.indexing.part_select_width_sites import PartSelectWidthSite
from ..analysis.indexing.select_sites import SelectWidthSite
from ..analysis.shifts.shift_sites import ShiftWidthSite
from ..parser.syntax import comparison_operands, is_case_statement
from ..parser.syntax import is_divide_or_mod_expression, is_hierarchy_instantiation, is_indexed_part_select, is_invocation_expression, is_shift_expression
from ..source_keys.keys import ModuleKey, module_key
from ..rules.arrays_and_indexing.index_site_collection import index_width_site
from ..rules.conditional_and_case_statements.case_item_site_collection import case_items_site
from ..rules.operators_and_expressions.div_mod_site_collection import div_mod_site
from ..rules.arrays_and_indexing.part_select_width_collection import part_select_width_site
from ..rules.arrays_and_indexing.select_site_collection import is_select_of_name, select_width_site
from ..rules.width_and_signedness.comparison_site_collection import comparison_width_site
from ..rules.width_and_signedness.call_argument_site_collection import call_argument_sites
from ..rules.width_and_signedness.port_connection_site_collection import port_connection_sites
from ..rules.width_and_signedness.shift_site_collection import shift_width_site


class WidthSiteCollector:
    """Collects the sites of one file during its walk, in the order the walk meets them.

    The walk calls `observe` for each node. A node that is not a site adds nothing, and the record of an assignment
    is the one the rules already read from the module cache, so the collector does no walk of its own. Comparison sites
    are collected only when `comparisons` is set, and shift sites only when `shifts` is set, so a run that no such rule judges pays
    nothing for them.
    """

    def __init__(self, assignments: bool = True, comparisons: bool = False, shifts: bool = False, indexes: bool = False, selects: bool = False, part_widths: bool = False, div_mods: bool = False, case_items: bool = False, port_connections: bool = False, call_arguments: bool = False) -> None:
        self._assignments = assignments
        self._comparisons = comparisons
        self._shifts = shifts
        self._indexes = indexes
        self._selects = selects
        self._part_widths = part_widths
        self._div_mods = div_mods
        self._case_items = case_items
        self._port_connections = port_connections
        self._call_arguments = call_arguments
        self._sites: list[AssignmentWidthSite] = []
        self._comparison_sites: list[ComparisonWidthSite] = []
        self._shift_sites: list[ShiftWidthSite] = []
        self._index_sites: list[IndexWidthSite] = []
        self._select_sites: list[SelectWidthSite] = []
        self._part_width_sites: list[PartSelectWidthSite] = []
        self._div_mod_sites: list[DivModSite] = []
        self._case_item_sites: list[CaseItemsSite] = []
        self._port_connection_sites: list[PortConnectionSite] = []
        self._call_argument_sites: list[CallArgumentSite] = []
        self._frame: object | None = None  # the module frame of the last site, and the key of its module
        self._module: ModuleKey | None = None

    def observe(self, vnode: object, ctx: object) -> None:
        if self._assignments or self._indexes:
            record = assignment_record(ctx, vnode)
            if record is not None:
                manager = vnode.tree.sourceManager
                if self._assignments:
                    site = assignment_width_site(record, manager, self._module_of(ctx, manager), guards_above(ctx, manager))
                    if site is not None:
                        self._sites.append(site)
                if self._indexes:
                    indexed = index_width_site(record, ctx, manager, self._module_of(ctx, manager))
                    if indexed is not None:
                        self._index_sites.append(indexed)
                return
        if self._comparisons and comparison_operands(vnode.raw) is not None:
            manager = vnode.tree.sourceManager
            comparison = comparison_width_site(vnode, ctx, manager, self._module_of(ctx, manager))
            if comparison is not None:
                self._comparison_sites.append(comparison)
                return
        if self._shifts and is_shift_expression(vnode.raw):
            manager = vnode.tree.sourceManager
            shift = shift_width_site(vnode, manager, self._module_of(ctx, manager))
            if shift is not None:
                self._shift_sites.append(shift)
        if self._selects and is_select_of_name(vnode.raw):
            manager = vnode.tree.sourceManager
            selected = select_width_site(vnode, ctx, manager, self._module_of(ctx, manager))
            if selected is not None:
                self._select_sites.append(selected)
        if self._div_mods and is_divide_or_mod_expression(vnode.raw):
            manager = vnode.tree.sourceManager
            division = div_mod_site(vnode, manager, self._module_of(ctx, manager))
            if division is not None:
                self._div_mod_sites.append(division)
        if self._part_widths and is_indexed_part_select(vnode.raw):
            manager = vnode.tree.sourceManager
            part = part_select_width_site(vnode, manager, self._module_of(ctx, manager))
            if part is not None:
                self._part_width_sites.append(part)
        if self._port_connections and is_hierarchy_instantiation(vnode.raw):
            manager = vnode.tree.sourceManager
            self._port_connection_sites.extend(port_connection_sites(vnode, manager, self._module_of(ctx, manager)))
        if self._call_arguments and is_invocation_expression(vnode.raw):
            manager = vnode.tree.sourceManager
            self._call_argument_sites.extend(call_argument_sites(vnode, ctx, manager, self._module_of(ctx, manager)))
        if self._case_items and is_case_statement(vnode.raw):
            manager = vnode.tree.sourceManager
            items = case_items_site(vnode, manager, self._module_of(ctx, manager))
            if items is not None:
                self._case_item_sites.append(items)

    def _module_of(self, ctx: object, manager: object) -> ModuleKey | None:
        frame = ctx.module_frame
        if frame is None:
            return None
        if frame is not self._frame:  # a module's sites follow one another, so its key is made once
            self._frame, self._module = frame, module_key(manager, frame.module_raw)
        return self._module

    def payloads(self) -> list[dict]:
        """The sites as plain data, assignments, comparisons, shifts, then the rest, each family sorted by position so the order does not depend on the
        walk."""
        payloads = [site.to_payload() for site in sorted(self._sites, key=lambda site: site.order)]
        payloads.extend(site.to_payload() for site in sorted(self._comparison_sites, key=lambda site: site.order))
        payloads.extend(site.to_payload() for site in sorted(self._shift_sites, key=lambda site: site.order))
        payloads.extend(site.to_payload() for site in sorted(self._index_sites, key=lambda site: site.order))
        payloads.extend(site.to_payload() for site in sorted(self._select_sites, key=lambda site: site.order))
        payloads.extend(site.to_payload() for site in sorted(self._part_width_sites, key=lambda site: site.order))
        payloads.extend(site.to_payload() for site in sorted(self._div_mod_sites, key=lambda site: site.order))
        payloads.extend(site.to_payload() for site in sorted(self._case_item_sites, key=lambda site: site.order))
        payloads.extend(site.to_payload() for site in sorted(self._port_connection_sites, key=lambda site: site.order))
        payloads.extend(site.to_payload() for site in sorted(self._call_argument_sites, key=lambda site: site.order))
        return payloads
