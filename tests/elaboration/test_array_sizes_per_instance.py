"""The size of an unpacked array that an index is compared with is the size in the instance, not the one the declared
default parameter value gives.

The declaration `logic [3:0] mem [0:N-1]` has 16 entries when `N` keeps its default of 16 and 2 when an instance
overrides it. A two-bit index is too narrow for the first and wide enough for the second."""
from __future__ import annotations

from pathlib import Path

from src.pkg.engine import analyze
from src.pkg.vocabulary.findings.rule_selection import RuleSelection

SOURCE = """module t #(parameter int unsigned N = 16) (output logic y);
  logic [3:0] sized_by_n [0:N-1];
  logic [3:0] fixed_size [0:15];
  logic [1:0] idx;
  logic [3:0] d;
  assign d = sized_by_n[idx];
  assign d = fixed_size[idx];
endmodule
module top (output logic y);
%s
endmodule
"""
SIZED_LINE = 6
FIXED_LINE = 7


def _lines(tmp_path: Path, instances: str) -> list[int]:
    path = tmp_path / "t.sv"
    path.write_bytes((SOURCE % instances).encode("utf-8"))
    selection = RuleSelection(enabled_codes=frozenset({"ARRAY_INDEX_WIDTH_TOO_NARROW"}))
    result = analyze([path], jobs=1, use_cache=False, rule_selection=selection)
    return sorted(d["line"] for d in result.diagnostics if d["code"] == "ARRAY_INDEX_WIDTH_TOO_NARROW")


def test_an_override_that_makes_the_array_small_enough_for_the_index_is_not_reported(tmp_path: Path) -> None:
    assert _lines(tmp_path, "  t #(.N(2)) u (.y());") == [FIXED_LINE]


def test_an_override_that_keeps_the_array_too_large_for_the_index_is_reported(tmp_path: Path) -> None:
    assert _lines(tmp_path, "  t #(.N(40)) u (.y());") == [SIZED_LINE, FIXED_LINE]


def test_the_default_size_is_used_where_the_instance_keeps_the_default(tmp_path: Path) -> None:
    assert _lines(tmp_path, "  t u (.y());") == [SIZED_LINE, FIXED_LINE]


def test_an_index_too_narrow_for_the_array_of_one_instance_is_reported_whatever_the_other_instances_have(tmp_path: Path) -> None:
    both = "  t #(.N(2)) few (.y());\n  t #(.N(40)) many (.y());"

    assert _lines(tmp_path, both) == [SIZED_LINE, FIXED_LINE]


def test_the_instances_that_are_all_wide_enough_give_no_report_for_the_sized_array(tmp_path: Path) -> None:
    both = "  t #(.N(2)) a (.y());\n  t #(.N(3)) b (.y());"

    assert _lines(tmp_path, both) == [FIXED_LINE]


def test_the_array_sizes_survive_the_store() -> None:
    from src.pkg.elaboration.elaborated_widths import ElaboratedWidths, _normal_path
    from src.pkg.elaboration.width_payload import from_payload, to_payload

    name = _normal_path("a.sv")  # the walk records the normalized path
    record = ElaboratedWidths()
    record.add_array((name, 3, 15), 40, True, (2,))
    record.add_array((name, 3, 15), 40, True, (16, 4))
    location = {"file": "a.sv", "line": 3, "col": 15}

    restored = from_payload(to_payload(record)).array_sizes(location)

    assert restored is not None and restored.sizes == {(2,), (16, 4)} and restored.single is None
    assert from_payload(to_payload(record)).array_sizes({"file": "a.sv", "line": 9, "col": 1}) is None
