"""A symbol rule reports a finding on a name written in a macro body at the macro use and carries the macro and the
place in its body, as a rule that reports from a syntax node does."""
from __future__ import annotations

from tests.support.lint_harness import run_inline_lint_case

SOURCE = """`define DECL logic undriven_sig;
module m (output logic q);
  `DECL
  assign q = undriven_sig;
endmodule
"""


def test_undriven_signal_declared_in_a_macro_body_names_the_macro() -> None:
    result = run_inline_lint_case({"m.sv": SOURCE}, allow_parse_errors=False)

    (finding,) = result.for_code("NO_UNDRIVEN_SIGNAL")
    assert (finding["line"], finding["col"]) == (3, 3)
    assert finding["expansion"]["macro"] == "DECL"
    assert finding["expansion"]["line"] == 1
