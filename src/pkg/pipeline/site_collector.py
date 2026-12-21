"""Collects the Stage 2 check sites of one file during its walk, to be judged against the elaborated design.

The families are listed in `site_families.py`. Each is collected only when a rule that needs it is selected."""
from __future__ import annotations

from collections.abc import Iterable

from ..analysis.assignments.width_sites import WidthSiteFamily
from .site_families import SITE_FAMILIES, SiteVisit


class WidthSiteCollector:
    """Collects the sites of one file during its walk, in the order the walk meets them.

    The walk calls `observe` for each node. A node that is not a site adds nothing, and the record of an assignment
    is the one the rules already read from the module cache, so the collector does no walk of its own. A family that is not
    asked for is not looked at, so a run that no rule of it judges pays nothing for it.
    """

    def __init__(self, families: Iterable[WidthSiteFamily]) -> None:
        asked = frozenset(families)
        self._specs = tuple(spec for spec in SITE_FAMILIES if spec.family in asked)
        self._sites: dict[WidthSiteFamily, list] = {spec.family: [] for spec in self._specs}
        self._visit = SiteVisit()

    def observe(self, vnode: object, ctx: object) -> None:
        visit = self._visit
        visit.at(vnode, ctx)
        for spec in self._specs:
            self._sites[spec.family].extend(spec.sites_at(visit))

    def payloads(self) -> list[dict]:
        """The sites as plain data, a family after another in the order of `SITE_FAMILIES`, each family sorted by position so
        the order does not depend on the walk."""
        return [
            site.to_payload()
            for spec in self._specs
            for site in sorted(self._sites[spec.family], key=lambda site: site.order)
        ]
