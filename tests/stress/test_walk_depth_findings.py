"""The queries that used to cut a walk at a fixed depth give the same findings at any depth, and record no truncation.

Each design is legal and has one logic at every size. A finding that appears or disappears past the former limit
(64 to 256 levels, by walk) is a walk that stops before the end of its input."""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze
from tests.support.termination import terminates_within


def _codes_and_truncations(tmp_path: Path, text: str, budget_s: int = 60) -> tuple[dict[str, int], list[dict]]:
    path = tmp_path / "m.sv"
    path.write_bytes(text.encode("utf-8"))
    with terminates_within(budget_s=budget_s):
        result = analyze([path])
    counts: dict[str, int] = {}
    for diagnostic in result.diagnostics:
        counts[diagnostic["code"]] = counts.get(diagnostic["code"], 0) + 1
    return counts, result.truncations


def _same_at_every_depth(tmp_path: Path, make, depths: tuple[int, ...], code: str, expected: int) -> None:
    for depth in depths:
        counts, truncations = _codes_and_truncations(tmp_path, make(depth))
        assert counts.get(code, 0) == expected, (depth, code, counts.get(code, 0))
        assert truncations == [], (depth, truncations[:3])


def _conditional_chain(depth: int) -> str:
    chain = "a"
    for _ in range(depth):
        chain = f"(b[0] ? {chain} : b)"
    return f"module m(input logic [7:0] a, b, output logic [3:0] y);\n  assign y = {chain};\nendmodule\n"


def _nested_concatenation(depth: int) -> str:
    return f"module m(input logic [7:0] a, output logic [3:0] y);\n  assign y = {'{' * depth}a{'}' * depth};\nendmodule\n"


def _nested_sum(depth: int) -> str:
    expression = "a"
    for _ in range(depth):
        expression = f"(b + {expression})"
    return f"module m(input logic [7:0] a, b, output logic [3:0] y);\n  assign y = {expression};\nendmodule\n"


def _nested_ifs_without_else(depth: int) -> str:
    body = "t = a;"
    for _ in range(depth):
        body = f"if (b[0]) begin {body} end"
    return (
        "module m(input logic [7:0] a, b, output logic [7:0] y);\n  logic [7:0] t;\n"
        f"  always_comb begin {body} end\n  assign y = t;\nendmodule\n"
    )


def _mismatch_under_a_switched_off_branch(depth: int) -> str:
    body = "assign y = a;"
    for level in range(depth):
        body = f"if (1) begin : g{level} {body} end"
    return (
        "module m(input logic [7:0] a, output logic [3:0] y);\n"
        f"  if (0) begin : off {body} end\nendmodule\n"
    )


def _feedback_ring(length: int) -> str:
    lines = [f"  assign s{(i + 1) % length} = s{i};" for i in range(length)]
    declarations = "".join(f"  logic s{i};\n" for i in range(length))
    return f"module m(output logic y);\n{declarations}{chr(10).join(lines)}\n  assign y = s0;\nendmodule\n"


def _instantiation_ring(length: int) -> str:
    modules = "".join(f"module m{i}; m{(i + 1) % length} u (); endmodule\n" for i in range(length))
    return modules


def test_conditional_chain_keeps_its_width_mismatch_at_any_depth(tmp_path: Path) -> None:
    _same_at_every_depth(tmp_path, _conditional_chain, (10, 70, 150), "ASSIGNMENT_WIDTH_MISMATCH", 1)


def test_nested_concatenation_keeps_its_width_mismatch_at_any_depth(tmp_path: Path) -> None:
    _same_at_every_depth(tmp_path, _nested_concatenation, (10, 70, 300), "ASSIGNMENT_WIDTH_MISMATCH", 1)


def test_nested_sum_keeps_its_result_truncation_at_any_depth(tmp_path: Path) -> None:
    _same_at_every_depth(tmp_path, _nested_sum, (10, 70, 150), "ARITHMETIC_RESULT_TRUNCATION", 1)


def test_latch_is_found_under_any_number_of_nested_ifs(tmp_path: Path) -> None:
    _same_at_every_depth(tmp_path, _nested_ifs_without_else, (10, 70, 130), "NO_LATCH_IN_ALWAYS_COMB", 1)


def test_branch_switched_off_by_an_outer_generate_condition_stays_off_at_any_depth(tmp_path: Path) -> None:
    _same_at_every_depth(tmp_path, _mismatch_under_a_switched_off_branch, (10, 70, 300), "ASSIGNMENT_WIDTH_MISMATCH", 0)


def test_feedback_ring_is_found_at_any_length(tmp_path: Path) -> None:
    _same_at_every_depth(tmp_path, _feedback_ring, (10, 70, 300), "COMBINATIONAL_LOOP", 1)


def test_instantiation_ring_is_found_at_any_length(tmp_path: Path) -> None:
    _same_at_every_depth(tmp_path, _instantiation_ring, (10, 70, 300), "CIRCULAR_MODULE_INSTANTIATION", 1)
