"""Shape test for the index of a case item among its siblings.

The index is found by a scan over the case's items, one `enumerate` per case item, so a case of `n` items takes about
`n * n / 2` steps. The scan is inside one generator expression: the function that holds it is called once per item
whatever `n` is, so `count_calls` cannot see it, and the steps are counted by the items the `enumerate` of that module
hands out (`count_items_scanned`).
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.pipeline.engine import analyze
from src.pkg.parser._syntax_queries.procedural import branches
from tests.support.pass_counting import count_items_scanned


def _case_design(items: int) -> str:
    arms = "\n".join(f"      {index}: y = a{index};" for index in range(items))
    inputs = ", ".join(f"a{index}" for index in range(items))
    return (
        f"module m (input logic [7:0] s, input logic {inputs}, output logic y);\n"
        "  always_comb begin\n"
        "    case (s)\n"
        f"{arms}\n"
        "      default: y = 1'b0;\n"
        "    endcase\n"
        "  end\n"
        "endmodule\n"
    )


def _steps_to_find_branch_indexes(root: Path, items: int) -> int:
    path = root / f"case_{items}.sv"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_case_design(items).encode("utf-8"))
    return count_items_scanned(lambda: analyze([path], jobs=1, use_cache=False), branches)


@pytest.mark.xfail(
    strict=True,
    reason="the index of a case item is found by a scan over the items of the case, once per item (P35)",
)
def test_finding_the_branch_of_each_case_item_does_not_scan_the_case_again_for_each_item(tmp_path: Path) -> None:
    # the work must grow linearly with the number of items of the case, not as items times items
    sixteen, thirty_two, sixty_four = (_steps_to_find_branch_indexes(tmp_path, items) for items in (16, 32, 64))

    assert sixty_four - thirty_two == 2 * (thirty_two - sixteen), (sixteen, thirty_two, sixty_four)
