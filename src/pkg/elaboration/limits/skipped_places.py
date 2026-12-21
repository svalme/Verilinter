"""The places the rules that judge each instance skipped because no elaborated instance holds them.

A site (a select, a comparison, an assignment and so on) in a module the design elaborates can still sit where no instance
reaches: in a generate branch the parameter values switch off. The judgment of such a site has the status `dead`. The language
does not elaborate such a branch, so no finding is made inside it; this module says how many places were left out, so the gap
is visible and not a silent skip.

A site outside every module (in a package, an interface or a class) has no module whose instances could judge it. Its judgment has
the status `no_module`; `places_outside_modules` collects those places, which the report lists as a kind of its own.

The places are listed in the analysis limits report (`cli/limits_text.py`), not among the findings. A module with no elaborated
instance at all is listed there as its own kind of gap, and so is a module whose walk the cap cut short; neither is counted here.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable

DEAD = "dead"  # the value of `SiteStatus.DEAD` in the stage 2 judgments of the site families
NO_MODULE = "no_module"  # the value of `SiteStatus.NO_MODULE`: the site is not in a module

SkippedPlace = tuple[str, str, int]  # the module's name, the normalized path of the file the site is in, and the site's line
PlaceOutsideModule = tuple[str, int]  # the normalized path of the file the site is in, and the site's line


def skipped_places(outcomes: Iterable[object], record: object) -> frozenset[SkippedPlace]:
    """The places of the sites in `outcomes` that are judged `dead` although their module is elaborated and complete (a module
    that was never built is listed as a module, not by its places). A design
    with no elaborated module at all (nothing could be compiled) says nothing about any one place."""
    elaborated = record.modules
    if not elaborated:
        return frozenset()
    found: set[SkippedPlace] = set()
    for outcome in outcomes:
        if outcome.status != DEAD:
            continue
        site = outcome.site
        module = elaborated.get(site.module) if site.module is not None else None
        if module is None or module.limited or module.never_built:
            continue
        found.add((site.module.name, site.position.path, site.position.line))
    return frozenset(found)


def places_outside_modules(outcomes: Iterable[object]) -> frozenset[PlaceOutsideModule]:
    """The places of the sites in `outcomes` that sit outside every module, so that no instance of a module could judge them."""
    return frozenset(
        (outcome.site.position.path, outcome.site.position.line) for outcome in outcomes if outcome.status == NO_MODULE
    )


def spelled_outside_places(places: Iterable[PlaceOutsideModule], file_of: Callable[[str], str]) -> tuple[PlaceOutsideModule, ...]:
    """`places` with the file spelled as the user gave it, in a fixed order."""
    return tuple(sorted((file_of(path), line) for path, line in places))


def spelled_places(places: Iterable[SkippedPlace], file_of: Callable[[str], str]) -> tuple[SkippedPlace, ...]:
    """`places` with the file spelled as the user gave it, in a fixed order."""
    return tuple(sorted((module, file_of(path), line) for module, path, line in places))
