"""The compiler questions about generate condition operands grow with the distinct operand texts, not with the instances.

An operand that is neither a name nor a literal is asked of the compiler as one-line modules (see
`elaboration/generate/operand_values.py`). Each distinct text is parsed once for a recording, whatever the number of
parameter combinations of the module or of constructs that repeat the text.
"""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze
from tests.support.pass_counting import count_calls

PARSE = "slang:fromText"


def _instances(count: int) -> str:
    uses = "".join(f"  gc #(.N({n + 2})) u{n} (.y(y[{n}]));\n" for n in range(count))
    return (
        "module gc #(parameter logic [3:0] P = 4'd3, parameter int N = 4)(output logic y);\n"
        "  if (P == $clog2(N)) begin : gen\n    assign y = 1'b1;\n  end else begin : alt\n    assign y = 1'b0;\n  end\nendmodule\n"
        f"module top(output logic [{count - 1}:0] y);\n{uses}endmodule\n"
    )


def _conditions(count: int) -> str:
    arms = "".join(
        f"  if (P == $clog2(N)) begin : g{n}\n    assign y[{n}] = 1'b1;\n  end\n" for n in range(count)
    )
    return (
        f"module gc #(parameter logic [3:0] P = 4'd3, parameter int N = 4)(output logic [{count - 1}:0] y);\n{arms}endmodule\n"
        f"module top(output logic [{count - 1}:0] y);\n  gc u (.y(y));\nendmodule\n"
    )


def _parses(root: Path, text: str) -> int:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(text.encode("utf-8"))
    return count_calls(lambda: analyze([path], jobs=1, use_cache=False), [PARSE])[PARSE]


def test_question_parses_do_not_grow_with_the_parameter_combinations_of_a_module(tmp_path: Path) -> None:
    # each added instance is a new combination of `gc`; the operand text is the same in all of them
    two, four, eight = (_parses(tmp_path / f"n{n}", _instances(n)) for n in (2, 4, 8))

    assert two > 0, two
    assert two == four == eight, (two, four, eight)


def test_question_parses_do_not_grow_with_the_constructs_that_repeat_an_operand_text(tmp_path: Path) -> None:
    two, four, eight = (_parses(tmp_path / f"n{n}", _conditions(n)) for n in (2, 4, 8))

    assert two > 0, two
    assert two == four == eight, (two, four, eight)
