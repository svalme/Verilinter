"""The port connections that a whole-set run of the combinations makes are the ones the connections-only run would store."""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from src.pkg import pipeline_cache
from src.pkg.analysis_store import AnalysisStore
from src.pkg.combos_cache import ElaborationTier, combos_for_set
from src.pkg.elaboration import width_walker
from src.pkg.elaboration.width_payload import to_payload
from src.pkg.elaboration.width_walker import build_elaborated_widths
from src.pkg.rules.width_and_signedness.combination_facts import wanted_of
from tests.support.width_site_helpers import sites_of, write

CHILD = "module child #(parameter int N = 4)(input logic [N-1:0] a, output logic [3:0] c);\n  logic [N-1:0] mem [0:N];\n  assign c = a;\nendmodule\n"
TOP = "module top; logic [7:0] a8; logic [3:0] c8, c4; logic [3:0] a4;\n  child #(.N(8)) u(.a(a8), .c(c8));\n  child #(.N(4)) v(.a(a4), .c(c4));\nendmodule\n"


def made(tmp_path: Path):
    paths = [write(tmp_path, "child.sv", CHILD), write(tmp_path, "top.sv", TOP)]
    hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    wanted = wanted_of([site for path in paths for site in sites_of(path)])
    return paths, hashes, wanted


def test_the_connections_of_a_whole_set_run_equal_the_connections_only_record(tmp_path: Path) -> None:
    paths, hashes, wanted = made(tmp_path)
    result = combos_for_set(AnalysisStore(tmp_path / "s.sqlite"), paths, hashes, [], None, None, wanted)
    assert result.tier is ElaborationTier.WHOLE_SET and result.widths is not None
    assert to_payload(result.widths) == to_payload(build_elaborated_widths(paths, with_expressions=False))


def test_a_run_that_wants_every_expression_does_not_hand_out_a_record_that_holds_them(tmp_path: Path) -> None:
    paths, hashes, _ = made(tmp_path)
    result = combos_for_set(AnalysisStore(tmp_path / "s.sqlite"), paths, hashes, [], None, None, None)
    assert result.widths is None


def test_the_known_connections_are_stored_and_the_set_is_not_compiled_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    paths, hashes, wanted = made(tmp_path)
    store = AnalysisStore(tmp_path / "s.sqlite")
    known = combos_for_set(store, paths, hashes, [], None, None, wanted).widths
    monkeypatch.setattr(pipeline_cache, "build_elaborated_widths", lambda *args, **kwargs: pytest.fail("compiled the set again"))
    records = [{"file_path": str(path), "file_hash": hashes[str(path)]} for path in paths]
    widths = pipeline_cache.load_or_build_elaborated_widths(store, paths, records, [], None, None, True, known=known)
    assert widths is known
    again = pipeline_cache.load_or_build_elaborated_widths(store, paths, records, [], None, None, True)  # now stored: read back
    assert to_payload(again) == to_payload(known)



CAPPED = """module t #(parameter int unsigned N = 1)(output logic y);
  logic [N-1:0] wide;
  logic [3:0] four;
  logic [7:0] eight;
  assign four = eight;
  assign y = wide[0];
  if (N != 0) begin : g
    t #(.N(N * 2)) l (.y(y));
    t #(.N(N * 2 + 1)) r (.y(y));
  end
endmodule
module top2 (output logic y);
  t #(.N(1)) u (.y(y));
endmodule
"""


def test_the_connections_of_a_set_that_reached_the_body_cap_equal_the_connections_only_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(width_walker, "_MAX_BODIES_PER_MODULE", 20)
    path = write(tmp_path, "t.sv", CAPPED)
    hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest()}
    result = combos_for_set(None, [path], hashes, [], None, None, wanted_of(sites_of(path)))
    only = build_elaborated_widths([path], with_expressions=False)
    assert result.widths is not None and only.limited_modules
    assert to_payload(result.widths) == to_payload(only)
