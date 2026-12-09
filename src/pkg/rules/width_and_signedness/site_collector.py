"""Collects the assignment width-check sites of one file during its walk, to be judged against the elaborated design."""
from __future__ import annotations

from ...analysis.assignments.assignment_records import assignment_record
from ...analysis.assignments.width_sites import AssignmentWidthSite, assignment_width_site
from ...source_keys.keys import ModuleKey, module_key


class WidthSiteCollector:
    """Collects the assignment sites of one file during its walk, in the order the walk meets them.

    The walk calls `observe` for each node. A node that is not an assignment adds nothing, and the record of an assignment
    is the one the rules already read from the module cache, so the collector does no walk of its own.
    """

    def __init__(self) -> None:
        self._sites: list[AssignmentWidthSite] = []
        self._frame: object | None = None  # the module frame of the last site, and the key of its module
        self._module: ModuleKey | None = None

    def observe(self, vnode: object, ctx: object) -> None:
        record = assignment_record(ctx, vnode)
        if record is None:
            return
        manager = vnode.tree.sourceManager
        site = assignment_width_site(record, manager, self._module_of(ctx, manager))
        if site is not None:
            self._sites.append(site)

    def _module_of(self, ctx: object, manager: object) -> ModuleKey | None:
        frame = ctx.module_frame
        if frame is None:
            return None
        if frame is not self._frame:  # a module's sites follow one another, so its key is made once
            self._frame, self._module = frame, module_key(manager, frame.module_raw)
        return self._module

    def payloads(self) -> list[dict]:
        """The sites as plain data, sorted by position so the order does not depend on the walk."""
        ordered = sorted(self._sites, key=lambda site: site.order)
        return [site.to_payload() for site in ordered]
