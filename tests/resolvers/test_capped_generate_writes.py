"""A module is listed when a generate-loop limit hid which part of an array a write touches, and only then.

The listed module is the cause of the gap (a loop past the limit whose genvar a selector reads); a loop past the limit that no
selector reads, and a loop within the limit, leave the analysis nothing to hide.
"""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze
from src.pkg.vocabulary.generate.limits import COMBINATION_LIMIT, ITERATION_LIMIT

PAST_ITERATIONS = ITERATION_LIMIT + 44


def _modules(tmp_path: Path, text: str) -> list[str]:
    path = tmp_path / "a.sv"
    path.write_text(text, encoding="utf-8")
    return [name for name, *_ in analyze([path]).limits.capped_loops]


def test_a_loop_past_the_iteration_limit_whose_genvar_a_selector_reads_lists_the_module(tmp_path: Path) -> None:
    text = f"""module past (output logic [{PAST_ITERATIONS - 1}:0] o);
  for (genvar i = 0; i < {PAST_ITERATIONS}; i++) begin : g
    assign o[(i * i) % {PAST_ITERATIONS}] = 1'b0;
  end
endmodule
"""
    assert _modules(tmp_path, text) == ["past"]


def test_a_loop_within_the_limit_with_the_same_selector_lists_nothing(tmp_path: Path) -> None:
    text = f"""module within (output logic [{ITERATION_LIMIT - 1}:0] o);
  for (genvar i = 0; i < {ITERATION_LIMIT}; i++) begin : g
    assign o[i] = 1'b0;
  end
endmodule
"""
    assert _modules(tmp_path, text) == []


def test_a_loop_past_the_limit_that_no_selector_reads_lists_nothing(tmp_path: Path) -> None:
    text = f"""module unread (output logic [3:0] o);
  logic [{PAST_ITERATIONS - 1}:0] s;
  for (genvar i = 0; i < {PAST_ITERATIONS}; i++) begin : g
    assign s[0] = 1'b0;
  end
  assign o = 4'd0;
endmodule
"""
    assert _modules(tmp_path, text) == []


def test_loops_that_together_take_more_values_than_the_combination_limit_list_the_module(tmp_path: Path) -> None:
    side = int(COMBINATION_LIMIT**0.5) + 1
    text = f"""module nested (output logic [{side * side - 1}:0] o);
  for (genvar i = 0; i < {side}; i++) begin : gi
    for (genvar j = 0; j < {side}; j++) begin : gj
      assign o[i * {side} + j] = 1'b0;
    end
  end
endmodule
"""
    assert _modules(tmp_path, text) == ["nested"]


def test_a_loop_past_the_limit_with_a_selector_that_is_a_straight_line_in_the_genvar_lists_nothing(tmp_path: Path) -> None:
    text = f"""module line (output logic [{PAST_ITERATIONS * 2 + 1}:0] o);
  for (genvar i = 0; i < {PAST_ITERATIONS}; i++) begin : g
    assign o[2 * i +: 2] = 2'b0;
  end
endmodule
"""
    assert _modules(tmp_path, text) == []


def test_the_same_loop_with_gaps_between_the_indices_of_two_iterations_lists_the_module(tmp_path: Path) -> None:
    text = f"""module gaps (output logic [{PAST_ITERATIONS * 2 + 1}:0] o);
  for (genvar i = 0; i < {PAST_ITERATIONS}; i++) begin : g
    assign o[3 * i] = 1'b0;
  end
endmodule
"""
    assert _modules(tmp_path, text) == ["gaps"]
