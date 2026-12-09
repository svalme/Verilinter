"""The combinations of a file set: a second run on unchanged files compiles nothing and judges the same."""
from __future__ import annotations

import hashlib
from pathlib import Path

from src.pkg.analysis_store import AnalysisStore
from src.pkg.combos_cache import CombosResult, ElaborationTier, combos_for_set
from src.pkg.rules.width_and_signedness.assignment_stage2 import AssignmentRule, judge_sites
from src.pkg.rules.width_and_signedness.combination_facts import wanted_of
from tests.support.width_site_helpers import sites_of, write

CHILD = "module child #(parameter int N = 4)(input logic [N-1:0] a, output logic [3:0] c);\n  assign c = a;\nendmodule\n"
TOP = "module top; logic [7:0] a8; logic [3:0] c8; child #(.N(8)) u(.a(a8), .c(c8)); endmodule\n"


def run(store: AnalysisStore | None, paths: list[Path], use_cache: bool = True) -> tuple[CombosResult, list[tuple[str, int]]]:
    hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    sites = [site for path in paths for site in sites_of(path)]
    result = combos_for_set(store, paths, hashes, [], None, None, wanted_of(sites), use_cache)
    outcomes = judge_sites(sites, result.record)
    failing = [(outcome.site.module.name, len(outcome.failing(AssignmentRule.TRUNCATION))) for outcome in outcomes if outcome.site.module]
    return result, failing


def test_a_second_run_on_unchanged_files_compiles_nothing_and_judges_the_same(tmp_path: Path) -> None:
    paths = [write(tmp_path, "child.sv", CHILD), write(tmp_path, "top.sv", TOP)]
    store = AnalysisStore(tmp_path / "s.sqlite")
    cold, cold_findings = run(store, paths)
    warm, warm_findings = run(store, paths)
    assert (cold.tier, cold.compilations) == (ElaborationTier.WHOLE_SET, 1)
    assert cold.rows_written == 2  # one slice for each file that declares a module
    assert (warm.tier, warm.compilations, warm.rows_written) == (ElaborationTier.CACHE_HIT, 0, 0)
    assert warm_findings == cold_findings and cold_findings == [("child", 1)]


def test_a_changed_file_is_elaborated_again_and_only_its_row_is_written(tmp_path: Path) -> None:
    paths = [write(tmp_path, "child.sv", CHILD), write(tmp_path, "top.sv", TOP)]
    store = AnalysisStore(tmp_path / "s.sqlite")
    run(store, paths)
    write(tmp_path, "top.sv", TOP + "// a comment\n")
    edited, _ = run(store, paths)
    assert (edited.tier, edited.compilations, edited.rows_written) == (ElaborationTier.SINGLE_FILE, 1, 1)
    write(tmp_path, "child.sv", CHILD.replace("[3:0] c", "[7:0] c"))
    changed, findings = run(store, paths)
    assert (changed.tier, changed.rows_written) == (ElaborationTier.WHOLE_SET, 1)  # a port changed: not a body edit
    assert findings == [("child", 0)]


def test_no_cache_compiles_every_time_and_no_store_stores_nothing(tmp_path: Path) -> None:
    paths = [write(tmp_path, "child.sv", CHILD), write(tmp_path, "top.sv", TOP)]
    store = AnalysisStore(tmp_path / "s.sqlite")
    run(store, paths)
    forced, _ = run(store, paths, use_cache=False)
    assert (forced.tier, forced.compilations) == (ElaborationTier.WHOLE_SET, 1)
    bare, findings = run(None, paths)
    assert (bare.tier, bare.compilations, bare.rows_written) == (ElaborationTier.WHOLE_SET, 1, 0)
    assert findings == [("child", 1)]


def test_an_unreadable_slice_row_means_the_set_is_rebuilt(tmp_path: Path) -> None:
    paths = [write(tmp_path, "child.sv", CHILD), write(tmp_path, "top.sv", TOP)]
    store = AnalysisStore(tmp_path / "s.sqlite")
    run(store, paths)
    conn = store.connection.connect()
    try:
        conn.execute("UPDATE cached_elaboration_files SET slice_json = '{\"paths\": 5}'")
        conn.commit()
    finally:
        conn.close()
    rebuilt, findings = run(store, paths)
    assert (rebuilt.tier, rebuilt.compilations) == (ElaborationTier.WHOLE_SET, 1)
    assert findings == [("child", 1)]


def test_recording_only_the_wanted_expressions_keeps_the_judgment(tmp_path: Path) -> None:
    from src.pkg.elaboration.width_walker import build_elaborated_widths

    paths = [write(tmp_path, "child.sv", CHILD), write(tmp_path, "top.sv", TOP)]
    sites = [site for path in paths for site in sites_of(path)]
    everything = build_elaborated_widths(paths, with_combos=True).combos
    only_wanted = build_elaborated_widths(paths, with_combos=True, wanted=wanted_of(sites)).combos

    def entry_count(record) -> int:
        return sum(len(entries) for found in record.modules.values() for combination in found.combinations for entries in combination.scopes.values())

    assert 0 < entry_count(only_wanted) < entry_count(everything)

    def verdicts(record) -> list:
        return [(outcome.site.position, [(v.params, v.scope, v.instances, v.judgment) for v in outcome.verdicts]) for outcome in judge_sites(sites, record)]

    assert verdicts(only_wanted) == verdicts(everything)
