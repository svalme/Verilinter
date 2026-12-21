"""A module the walk's cap left incomplete is marked in its stored slice, and an edit to it takes the whole run."""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from src.pkg.analysis.assignments.width_sites import WidthSiteFamily
from src.pkg.analysis_store import AnalysisStore
from src.pkg.combos.cache import combos_for_set
from src.pkg.elaboration import width_walker
from src.pkg.elaboration.combos.slices import decode_slice, encode_slice
from src.pkg.rules.stage2.combination_facts import wanted_of
from src.pkg.pipeline.workers import lint_single_tree
from src.pkg.parser.parse import parse_file
from src.pkg.rules.width_and_signedness.assignment_stage2 import sites_of_payloads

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


def _sites(path: Path) -> list:
    return sites_of_payloads(lint_single_tree(str(path), parse_file(path), site_families={WidthSiteFamily.ASSIGNMENT}).width_sites)


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_a_module_that_reached_the_cap_is_marked_and_keeps_its_parameter_free_expressions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(width_walker, "_MAX_BODIES_PER_MODULE", 20)
    path = tmp_path / "t.sv"
    path.write_text(CAPPED, encoding="utf-8")
    sites = _sites(path)
    record = combos_for_set(None, [path], {str(path): _digest(path)}, [], None, None, wanted_of(sites)).record
    limited = [found for key, found in record.modules.items() if key.name == "t"][0]
    assert limited.limited
    assert limited.parameter_free  # `four` and `eight` declare a fixed width
    unmarked = [found for key, found in record.modules.items() if key.name == "top2"][0]
    assert not unmarked.limited and not unmarked.parameter_free


def test_the_mark_survives_the_stored_form(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(width_walker, "_MAX_BODIES_PER_MODULE", 20)
    path = tmp_path / "t.sv"
    path.write_text(CAPPED, encoding="utf-8")
    record = combos_for_set(None, [path], {str(path): _digest(path)}, [], None, None, wanted_of(_sites(path))).record
    payload, _ = encode_slice(record.modules)
    again = decode_slice(payload)
    assert {key.name: (found.limited, found.parameter_free) for key, found in again.items()} == {
        key.name: (found.limited, found.parameter_free) for key, found in record.modules.items()
    }


MANY = """module t #(parameter int unsigned N = 1)(output logic y);
  logic [N-1:0] wide;
  logic [3:0] four;
  logic [7:0] eight;
  assign four = eight;
  assign y = wide[0];
endmodule
module top2 (output logic y);
  for (genvar i = 1; i < 40; i++) begin : g
    t #(.N(i)) u (.y());
  end
endmodule
"""


def test_an_edit_to_a_module_that_reached_the_cap_takes_the_whole_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(width_walker, "_MAX_BODIES_PER_MODULE", 20)
    path = tmp_path / "t.sv"
    path.write_text(MANY, encoding="utf-8")
    store = AnalysisStore(tmp_path / "s.sqlite")
    first = combos_for_set(store, [path], {str(path): _digest(path)}, [], None, None, wanted_of(_sites(path)))
    assert [found.limited for key, found in first.record.modules.items() if key.name == "t"] == [True]
    path.write_text(MANY.replace("assign four = eight;", "assign four = eight[3:0];"), encoding="utf-8")
    edited = combos_for_set(store, [path], {str(path): _digest(path)}, [], None, None, wanted_of(_sites(path)))
    assert edited.tier.name == "WHOLE_SET"
