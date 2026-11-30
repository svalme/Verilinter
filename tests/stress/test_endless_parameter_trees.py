"""A tree whose instances all differ in a width-affecting parameter ends at the body cap of the production build.

The small-cap version of this case is in `tests/parser/test_elaborated_widths.py`; this one walks the full cap, so its
time follows the speed of the machine running it."""
from __future__ import annotations

from pathlib import Path

from src.pkg.parser.elaborated_widths import ElaboratedWidths
from tests.support.termination import terminates_within


def test_tree_whose_parameters_differ_on_every_path_builds_a_record_in_bounded_time(tmp_path: Path) -> None:
    path = tmp_path / "top.sv"
    path.write_bytes(
        b"""
            module tree #(parameter longint P = 1);
              tree #(P * 2) u_left ();
              tree #(P * 2 + 1) u_right ();
            endmodule
            module top;
              tree #(1) u_root ();
            endmodule
        """.replace(b"%", b"%")
    )
    with terminates_within(budget_s=40):
        record = ElaboratedWidths.build([path])

    assert record.error_count >= 1
    assert {name for name, *_ in record.limited_modules} == {"tree"}
