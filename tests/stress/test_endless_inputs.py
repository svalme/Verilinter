"""An input that never ends gives a run that ends, with a result the user can see.

Each case feeds the pipeline a design whose elaboration, expansion or import would not end by itself:
slang or the pipeline must stop it, and a visible parser error or finding must say what happened."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.elaboration import width_walker
from src.pkg.engine import analyze
from tests.support.lint_harness import run_inline_lint_case
from tests.support.termination import terminates_within


ENDLESS_TREE = """
module top (output logic y);
  rec u (.y(y));
endmodule
module rec (output logic y);
  rec u_left (.y(y));
  rec u_right (.y(y));
  assign y = 1'b0;
endmodule
"""


def _codes(result) -> set[str]:
    return {d.get("code") for d in result.diagnostics}


def test_packages_that_import_each_other_end_without_a_parser_error() -> None:
    code = """
    package pkg_a;
      import pkg_b::*;
      localparam int A = 1;
    endpackage
    package pkg_b;
      import pkg_a::*;
      localparam int B = 2;
    endpackage
    module m_top import pkg_a::*; (output logic [31:0] y);
      assign y = A;
    endmodule
    """
    with terminates_within(budget_s=10):
        result = run_inline_lint_case({"pkg_cycle.sv": code}, allow_parse_errors=False)

    assert "PARSER_ERROR" not in _codes(result)


def test_macro_that_expands_to_itself_ends_with_a_parser_error() -> None:
    code = """
    `define SELF_MACRO(x) x + `SELF_MACRO(x)
    module m_macro (output logic y);
      assign y = `SELF_MACRO(1);
    endmodule
    """
    with terminates_within(budget_s=10):
        result = run_inline_lint_case({"macro_cycle.sv": code}, allow_parse_errors=True)

    assert "PARSER_ERROR" in _codes(result)


def test_two_macros_defined_by_each_other_end_with_a_parser_error() -> None:
    code = """
    `define PING `PONG
    `define PONG `PING
    module m_macro (output logic y);
      assign y = `PING;
    endmodule
    """
    with terminates_within(budget_s=10):
        result = run_inline_lint_case({"macro_pair.sv": code}, allow_parse_errors=True)

    assert "PARSER_ERROR" in _codes(result)


def test_file_that_includes_itself_ends_with_a_parser_error(tmp_path: Path) -> None:
    path = tmp_path / "self_include.sv"
    path.write_text('`include "self_include.sv"\nmodule m_inc (output logic y);\n  assign y = 1\'b0;\nendmodule\n', encoding="utf-8")

    # a file run stops at the parser error, so the expanded copies are never linted
    with terminates_within(budget_s=20):
        result = analyze([path], use_cache=False)

    assert "PARSER_ERROR" in _codes(result)


def test_two_files_that_include_each_other_end_with_a_parser_error(tmp_path: Path) -> None:
    first = tmp_path / "first_inc.sv"
    second = tmp_path / "second_inc.sv"
    first.write_text('`include "second_inc.sv"\nmodule m_first (output logic y);\n  assign y = 1\'b0;\nendmodule\n', encoding="utf-8")
    second.write_text('`include "first_inc.sv"\n', encoding="utf-8")

    # a file run stops at the parser error, so the expanded copies are never linted
    with terminates_within(budget_s=20):
        result = analyze([first], use_cache=False)

    assert "PARSER_ERROR" in _codes(result)


def test_parameters_that_refer_to_each_other_end() -> None:
    code = """
    module m_param_cycle #(
      parameter int P1 = P2 + 1,
      parameter int P2 = P1 + 1
    ) (output logic [31:0] y);
      assign y = P1;
    endmodule
    """
    with terminates_within(budget_s=10):
        result = run_inline_lint_case({"param_cycle.sv": code}, allow_parse_errors=True)

    assert result.diagnostics


def test_generate_loop_that_never_ends_is_stopped_and_still_linted() -> None:
    code = """
    module m_gen_endless (output logic y);
      for (genvar i = 0; i >= 0; i++) begin : g
        wire bit_w = 1'b0;
      end
      assign y = 1'b0;
    endmodule
    """
    with terminates_within(budget_s=20):
        result = run_inline_lint_case({"gen_endless.sv": code}, allow_parse_errors=True)

    assert result.for_code("NO_GENERATE_FOR")


def test_struct_that_contains_itself_ends() -> None:
    code = """
    typedef struct {
      node_t next;
      int val;
    } node_t;
    module m_typedef_cycle (output logic y);
      node_t n;
      assign y = n.val;
    endmodule
    """
    with terminates_within(budget_s=10):
        result = run_inline_lint_case({"typedef_cycle.sv": code}, allow_parse_errors=True)

    assert result.diagnostics


def test_modules_that_instantiate_each_other_under_a_real_top_are_reported() -> None:
    code = """
    module top (output logic y);
      mod_a u_a (.y(y));
    endmodule
    module mod_a (output logic y);
      mod_b u_b (.y(y));
    endmodule
    module mod_b (output logic y);
      mod_a u_a (.y(y));
    endmodule
    """
    with terminates_within(budget_s=20):
        result = run_inline_lint_case({"ring.sv": code}, allow_parse_errors=True)

    assert result.for_code("CIRCULAR_MODULE_INSTANTIATION")


def test_tree_that_instantiates_itself_twice_per_level_under_a_real_top_is_reported() -> None:
    code = """
    module top (output logic y);
      rec_tree u_root (.y(y));
    endmodule
    module rec_tree (output logic y);
      rec_tree u_left (.y(y));
      rec_tree u_right (.y(y));
      assign y = 1'b0;
    endmodule
    """
    with terminates_within(budget_s=30):
        result = run_inline_lint_case({"tree.sv": code}, allow_parse_errors=True)

    assert result.for_code("CIRCULAR_MODULE_INSTANTIATION")


def _endless_pair(tmp_path: Path) -> Path:
    path = tmp_path / "pair.sv"
    path.write_text(ENDLESS_TREE, encoding="utf-8")
    return path


@pytest.mark.parametrize("jobs", [1, 2])
def test_endless_tree_ends_through_the_file_entry_point(tmp_path: Path, jobs: int) -> None:
    path = _endless_pair(tmp_path)

    with terminates_within(budget_s=60):
        result = analyze([path], jobs=jobs, use_cache=False)

    assert any(d.get("code") == "CIRCULAR_MODULE_INSTANTIATION" for d in result.diagnostics)


def test_endless_tree_ends_twice_with_the_same_store(tmp_path: Path) -> None:
    path = _endless_pair(tmp_path)
    store = tmp_path / "store.sqlite"

    with terminates_within(budget_s=60):
        first = analyze([path], store_path=store)
        second = analyze([path], store_path=store)

    first_codes = sorted(d.get("code") for d in first.diagnostics)
    assert first_codes == sorted(d.get("code") for d in second.diagnostics)
    assert "CIRCULAR_MODULE_INSTANTIATION" in first_codes

def test_tree_with_other_parameters_on_every_path_is_stopped_and_reported_per_module(monkeypatch) -> None:
    monkeypatch.setattr(width_walker, "_MAX_BODIES_PER_MODULE", 1_000)  # the production value is pinned in test_elaborated_widths
    code = """
    module top (output logic y);
      t #(.N(1)) u (.y(y));
    endmodule
    module t #(parameter int unsigned N = 1) (output logic y);
      if (N != 0) begin : g
        t #(.N(N * 2)) l (.y(y));
        t #(.N(N * 2 + 1)) r (.y(y));
      end
      assign y = 1'b0;
    endmodule
    """
    # the budget follows the speed of the machine: the capped tree is walked once, for the combinations that the
    # assignment rules judge their sites against, and the walk visits one body for each of the capped combinations
    with terminates_within(budget_s=30):
        result = run_inline_lint_case({"tree.sv": code}, allow_parse_errors=True)

    limits = result.for_code("ELABORATION_LIMIT")
    assert len(limits) == 1
    assert "'t'" in limits[0]["message"]
