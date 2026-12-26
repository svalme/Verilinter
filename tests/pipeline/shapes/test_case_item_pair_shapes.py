"""How the work of comparing the items of one case grows with the number of items.

Two items that each name one value are the same exactly when they are equal, so a case of single values is searched with one
table and no pair is compared. An item with a wildcard bit is compared with the others one by one, so a case with one wildcard
item costs a number of comparisons that follows the number of items, and not the number of pairs of items."""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze
from tests.support.pass_counting import count_calls

COMPARISONS = "case_items_judgment.py:_overlap"


def _case_design(items: int, keyword: str, wildcard_item: bool) -> str:
    labels = "".join(f"    8'd{value}: y = 8'd{value};\n" for value in range(items))
    wildcard = "    8'b1???_????: y = 8'd255;\n" if wildcard_item else ""
    return (
        "module top(input logic [7:0] s, output logic [7:0] y);\n"
        "  always_comb begin\n"
        f"    {keyword} (s)\n"
        f"{labels}{wildcard}"
        "    default: y = 8'd0;\n"
        "    endcase\n"
        "  end\n"
        "endmodule\n"
    )


def _comparisons(root: Path, source: str) -> int:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(source.encode("utf-8"))
    return count_calls(lambda: analyze([path], jobs=1, use_cache=False), [COMPARISONS])[COMPARISONS]


def test_a_case_of_single_values_compares_no_pair(tmp_path: Path) -> None:
    sixteen, thirty_two, sixty_four = (
        _comparisons(tmp_path / f"n{n}", _case_design(n, "case", wildcard_item=False)) for n in (16, 32, 64)
    )

    assert sixteen == thirty_two == sixty_four == 0, (sixteen, thirty_two, sixty_four)


def test_a_case_with_one_wildcard_item_compares_it_once_with_each_other_item(tmp_path: Path) -> None:
    sixteen, thirty_two, sixty_four = (
        _comparisons(tmp_path / f"n{n}", _case_design(n, "casez", wildcard_item=True)) for n in (16, 32, 64)
    )

    assert sixteen >= 16, "the wildcard item was not compared with the others"
    assert thirty_two - sixteen == 16 and sixty_four - thirty_two == 32, (sixteen, thirty_two, sixty_four)
