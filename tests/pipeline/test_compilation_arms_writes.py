"""A write in a generate arm the compilation does not elaborate is not made, in the second walk of the file.

The walk unrolls a generate loop and selects a generate `if` from the default values of the parameters. When another instantiation
overrides a parameter so that the compilation does not elaborate the arm, the write inside it does not happen in the design, and
the file is walked again without it (`pipeline/arm_pass.py`). The tests write real files, because an arm is named by the file's path.

An arm the compilation elaborates and the default values do not is a different question: the walk would have to know how many times
a loop runs and with which values. It is not answered here, and the cases below that show it are marked."""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from src.pkg.parser.parse import parse_file
from src.pkg.pipeline.arm_pass import disagreements
from src.pkg.pipeline.engine import analyze
from src.pkg.pipeline.workers import lint_single_tree, worker_result_from_payload
from src.pkg.source_keys.generate_arm import arm_from_payload
from tests.support.width_site_helpers import write

CONFLICT = "NO_MULTIPLE_DRIVERS"

LOOP = """  for (genvar i = 0; i < N; i++) begin : g
    assign o[i] = a[i];
  end"""

BRANCH = """  if (N) begin : g
    assign o[1] = a[1];
  end"""


def _design(body: str, default: int, override: int) -> str:
    """`mid` writes `o[1]` once outside the construct, and again inside it when `N` selects the arm. `top` overrides `N`."""
    return f"""module mid #(parameter N = {default})(input logic [3:0] a, output logic [3:0] o);
{body}
  assign o[1] = a[0];
endmodule
module top(input logic [3:0] a, output logic [3:0] o);
  mid #(.N({override})) m(.a(a), .o(o));
endmodule
"""


def _conflicts(tmp_path: Path, body: str, default: int, override: int, elaborated_widths: bool = True) -> int:
    path = write(tmp_path, "t.sv", _design(body, default, override))
    result = analyze([path], jobs=1, use_cache=False, elaborated_widths=elaborated_widths)
    return len([d for d in result.diagnostics if d["code"] == CONFLICT])


def test_a_loop_the_parent_stops_does_not_write(tmp_path: Path) -> None:
    assert _conflicts(tmp_path, LOOP, default=4, override=0, elaborated_widths=False) == 1
    assert _conflicts(tmp_path, LOOP, default=4, override=0) == 0


def test_a_branch_the_parent_switches_off_does_not_write(tmp_path: Path) -> None:
    assert _conflicts(tmp_path, BRANCH, default=4, override=0, elaborated_widths=False) == 1
    assert _conflicts(tmp_path, BRANCH, default=4, override=0) == 0


def test_a_loop_the_parent_keeps_running_still_conflicts(tmp_path: Path) -> None:
    assert _conflicts(tmp_path, LOOP, default=4, override=4) == 1
    assert _conflicts(tmp_path, LOOP, default=4, override=2) == 1


def test_a_branch_the_parent_keeps_on_still_conflicts(tmp_path: Path) -> None:
    assert _conflicts(tmp_path, BRANCH, default=4, override=1) == 1


def test_an_arm_that_runs_in_the_design_and_not_by_default_is_not_yet_written(tmp_path: Path) -> None:
    """The remaining gap: the design drives `o[1]` twice and nothing is reported, because the walk does not know how often the
    loop runs. The count that this case asserts is the gap, not the wanted answer."""
    assert _conflicts(tmp_path, LOOP, default=0, override=4) == 0
    assert _conflicts(tmp_path, BRANCH, default=0, override=4) == 0


def _defaults(tmp_path: Path, text: str) -> dict[tuple[str, int], bool]:
    """The arms the walk kept, as (the construct's text up to its first line break, arm number) -> elaborated by the default values."""
    path = write(tmp_path, "t.sv", text)
    result = lint_single_tree(str(path), parse_file(str(path)))
    again = worker_result_from_payload(json.loads(json.dumps(asdict(result))))
    assert again.generate_arm_defaults == result.generate_arm_defaults
    found = {}
    for entry in again.generate_arm_defaults:
        arm = arm_from_payload(entry[0])
        found[(text[arm.construct.start : arm.construct.end].splitlines()[0], arm.arm)] = entry[1]
    return found


def test_the_walk_keeps_what_the_default_values_say_of_each_arm(tmp_path: Path) -> None:
    text = """module m #(parameter A = 1, B = 0)(input logic x);
  if (A) begin : on wire w1; end else begin : off wire w2; end
  if (B) begin : never wire w3; end
  for (genvar i = 0; i < B; i++) begin : none wire w4; end
  for (genvar j = 0; j < 2; j++) begin : two wire w5; end
  case (A)
    1: begin : one wire w6; end
    default: begin : other wire w7; end
  endcase
endmodule
"""
    assert _defaults(tmp_path, text) == {
        ("if (A) begin : on wire w1; end else begin : off wire w2; end", 0): True,
        ("if (A) begin : on wire w1; end else begin : off wire w2; end", 1): False,
        ("if (B) begin : never wire w3; end", 0): False,
        ("for (genvar i = 0; i < B; i++) begin : none wire w4; end", 0): False,
        ("for (genvar j = 0; j < 2; j++) begin : two wire w5; end", 0): True,
        ("case (A)", 0): True,
        ("case (A)", 1): False,
    }


def test_an_arm_nested_in_an_arm_that_is_off_is_off(tmp_path: Path) -> None:
    text = """module m #(parameter B = 0)(input logic x);
  if (B) begin : outer
    for (genvar i = 0; i < 3; i++) begin : inner wire w; end
  end
endmodule
"""
    assert _defaults(tmp_path, text) == {
        ("if (B) begin : outer", 0): False,
        ("for (genvar i = 0; i < 3; i++) begin : inner wire w; end", 0): False,
    }


def test_only_the_arms_the_two_answers_differ_on_are_given_to_the_second_walk(tmp_path: Path) -> None:
    path = write(tmp_path, "t.sv", _design(LOOP, 4, 0))
    result = lint_single_tree(str(path), parse_file(str(path)))
    arm = arm_from_payload(result.generate_arm_defaults[0][0])
    assert disagreements([result], {arm: False}) == [{arm: False}]
    assert disagreements([result], {arm: True}) == [None]
    assert disagreements([result], {}) == [None]
