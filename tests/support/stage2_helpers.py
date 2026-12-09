"""Helpers for the tests of Stage 2: the sites of a file set, its module combinations and their judgment together."""
from __future__ import annotations

from pathlib import Path

from src.pkg.elaboration.width_walker import build_elaborated_widths
from src.pkg.rules.width_and_signedness.assignment_stage2 import SiteOutcome, judge_sites
from tests.support.width_site_helpers import sites_of


def outcomes_of(*paths: Path, include_dirs: list[str] | None = None) -> list[SiteOutcome]:
    """Every assignment site of `paths` judged against the combinations of their elaboration, in file and source order."""
    record = build_elaborated_widths(list(paths), include_dirs, with_combos=True).combos
    assert record is not None
    sites = [site for path in paths for site in sites_of(path, include_dirs)]
    return judge_sites(sites, record)


def outcome_in(outcomes: list[SiteOutcome], module: str, index: int = 0) -> SiteOutcome:
    """The `index`-th site written in the module named `module`."""
    return [outcome for outcome in outcomes if outcome.site.module is not None and outcome.site.module.name == module][index]
