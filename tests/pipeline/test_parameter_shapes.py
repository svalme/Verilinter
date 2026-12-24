"""A module is walked again under the parameter values of each combination of the design, and only that module takes them.

The first walk of a file reads every module's parameters at their defaults, so a signal width, a loop count or a branch that depends on a
parameter follows the defaults. Another instantiation can give the module other values (`pipeline/shape_pass.py`). The tests write real
files, because a combination is named by the file's path."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.elaboration.combos.model import Combination
from src.pkg.pipeline import shape_pass, workers
from src.pkg.pipeline.engine import analyze
from src.pkg.pipeline.prescans import file_fingerprint
from src.pkg.vocabulary.generate.limits import SHAPE_LIMIT
from src.pkg.vocabulary.generate.shape import ShapeAnswer
from tests.support.width_site_helpers import write

CONFLICT = "NO_MULTIPLE_DRIVERS"


def _module(default: int, loop: str = "g") -> str:
    """`mid` has a signal as wide as `N`, a loop that writes one bit of it for each `N`, and one more write of bit 1."""
    return f"""module mid #(parameter N = {default})(input logic [3:0] a, output logic [3:0] o);
  logic [N-1:0] s;
  for (genvar i = 0; i < N; i++) begin : {loop}
    assign s[i] = a[i];
  end
  assign s[1] = a[0];
  assign o = '0;
endmodule
"""


def _top(*values: int) -> str:
    lines = [f"  mid #(.N({value})) m{index}(.a(a), .o(o{index}));" for index, value in enumerate(values)]
    ports = ", ".join(f"output logic [3:0] o{index}" for index in range(len(values)))
    return f"module top(input logic [3:0] a, {ports});\n" + "\n".join(lines) + "\nendmodule\n"


def _conflicts(tmp_path: Path, text: str, name: str = "t.sv", **options: object):
    result = analyze([write(tmp_path, name, text)], jobs=1, use_cache=False, **options)
    return [d for d in result.diagnostics if d["code"] == CONFLICT], result


def test_a_loop_the_design_runs_and_the_defaults_do_not_writes_and_conflicts(tmp_path: Path) -> None:
    text = _module(0) + _top(4)
    assert len(_conflicts(tmp_path, text, elaborated_widths=False)[0]) == 0
    assert len(_conflicts(tmp_path, text)[0]) == 1


def test_a_loop_the_defaults_run_and_the_design_does_not_is_not_reported(tmp_path: Path) -> None:
    text = _module(4) + _top(0)
    assert len(_conflicts(tmp_path, text, elaborated_widths=False)[0]) == 1
    assert len(_conflicts(tmp_path, text)[0]) == 0


def test_the_values_the_design_gives_decide_each_shape(tmp_path: Path) -> None:
    """Two instances, the loop does not run in one and runs in the other: the conflict is reported once, from the shape that has it."""
    found, _ = _conflicts(tmp_path, _module(2) + _top(0, 4))
    assert len(found) == 1


def test_a_shape_with_the_defaults_is_not_walked_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[ShapeAnswer | None] = []
    original = workers.lint_single_tree
    monkeypatch.setattr(workers, "lint_single_tree", lambda *a, **k: calls.append(k.get("shape")) or original(*a, **k))
    _conflicts(tmp_path, _module(4) + _top(4))
    assert [shape for shape in calls if shape is not None] == []


def test_each_shape_is_walked_once_with_only_its_module_taking_the_values(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[ShapeAnswer | None] = []
    original = workers.lint_single_tree
    monkeypatch.setattr(workers, "lint_single_tree", lambda *a, **k: calls.append(k.get("shape")) or original(*a, **k))
    _conflicts(tmp_path, _module(2) + _top(3, 5, 3))
    assert sorted(shape.values for shape in calls if shape is not None) == [(("N", 3),), (("N", 5),)]
    assert {shape.module for shape in calls if shape is not None} == {"mid"}


def test_default_findings_go_when_no_instance_has_the_defaults(tmp_path: Path) -> None:
    """The defaults run the loop (a conflict); the design gives 0 and 1, where the loop writes no bit twice."""
    text = _module(4) + _top(0, 1)
    assert len(_conflicts(tmp_path, text, elaborated_widths=False)[0]) == 1
    assert _conflicts(tmp_path, text)[0] == []


def test_default_findings_stay_when_a_top_has_the_defaults(tmp_path: Path) -> None:
    """A module nothing instantiates is its own top: its default shape is in the design."""
    assert len(_conflicts(tmp_path, _module(4))[0]) == 1


def test_default_findings_stay_for_a_module_with_more_combinations_than_the_limit(tmp_path: Path) -> None:
    text = _module(4) + _top(*range(5, 5 + SHAPE_LIMIT + 1))
    found, result = _conflicts(tmp_path, text)
    assert len(found) == 1  # the default walk's
    [limit] = result.limits.default_only_modules
    assert limit[0] == "mid" and limit[3] == "too_many"


def test_a_type_parameter_beside_an_integer_one_is_not_a_reason_to_skip(tmp_path: Path) -> None:
    text = """module mid #(parameter type T = logic, parameter N = 0)(input T a, output logic [3:0] o);
  logic [N-1:0] s;
  for (genvar i = 0; i < N; i++) begin : g
    assign s[i] = 1'b0;
  end
  assign s[1] = 1'b1;
  assign o = '0;
endmodule
module top(input logic a, output logic [3:0] o);
  mid #(.T(logic), .N(4)) m(.a(a), .o(o));
endmodule
"""
    found, result = _conflicts(tmp_path, text)
    assert len(found) == 1
    assert result.limits.default_only_modules == ()


def test_the_arms_of_each_shape_are_its_own(tmp_path: Path) -> None:
    """The branch holds an instance that drives `w`. One combination switches it on, the other off: only the first has a conflict."""
    text = """module leaf(output logic y); assign y = 1'b0; endmodule
module mid #(parameter EN = 5)(input logic a, output logic w);
  if (EN == 1) begin : g
    leaf u(.y(w));
  end
  assign w = a;
endmodule
module top(input logic a, output logic w0, output logic w1);
  mid #(.EN(1)) on(.a(a), .w(w0));
  mid #(.EN(0)) off(.a(a), .w(w1));
endmodule
"""
    found = [d for d in _conflicts(tmp_path, text)[0]] + [
        d for d in analyze([tmp_path / "t.sv"], jobs=1, use_cache=False).diagnostics if d["code"] == "INSTANCE_OUTPUT_DRIVER_CONFLICT"
    ]
    assert len([d for d in found if d["code"] == "INSTANCE_OUTPUT_DRIVER_CONFLICT"]) == 1


def test_a_module_with_a_non_integer_combination_keeps_its_default_findings(tmp_path: Path) -> None:
    from src.pkg.elaboration.combos.model import ModuleCombinations, ModuleCombosRecord
    from src.pkg.source_keys.keys import ModuleKey, SourceKey, normal_path

    path = write(tmp_path, "t.sv", _module(4))
    key = ModuleKey("mid", SourceKey(normal_path(path), 0, 3, None))
    record = ModuleCombosRecord()
    record.modules[key] = ModuleCombinations(combinations=[Combination((("N", '"text"'),))])
    extent = {"name": "mid", "start_line": 1, "end_line": 8, "type_parameters": [], "defaults": {"N": 4}}
    plan = shape_pass._plan_module(extent, record, normal_path(path), "t.sv")
    assert plan is not None and plan.drop_default is False and plan.limit.reason == "not_integer"


def test_a_warm_run_walks_no_module_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = write(tmp_path, "t.sv", _module(2) + _top(3, 5))
    store = tmp_path / "store.db"
    cold = analyze([path], jobs=1, store_path=store)
    calls: list[int] = []
    original = workers.lint_single_tree
    monkeypatch.setattr(workers, "lint_single_tree", lambda *a, **k: calls.append(1) or original(*a, **k))
    warm = analyze([path], jobs=1, store_path=store)
    assert calls == []
    assert [(d["code"], d["line"]) for d in warm.diagnostics] == [(d["code"], d["line"]) for d in cold.diagnostics]


def test_the_key_of_a_walk_under_a_shape_has_the_shape_and_other_keys_do_not_change() -> None:
    plain = file_fingerprint({}, {}, [], None)
    shaped = file_fingerprint({}, {}, [], None, None, ShapeAnswer("mid", (("N", 4),)))
    other = file_fingerprint({}, {}, [], None, None, ShapeAnswer("mid", (("N", 5),)))
    assert plain is None
    assert shaped is not None and shaped != other


@pytest.mark.parametrize(
    ("text", "value"),
    [("7", 7), ("32'd5", 5), ("-32'sd3", -3), ("1'b0", 0), ("1'b1", 1), ("8'hFF", 255), ("4'b1010", 10), ("8'hxF", None), ('"text"', None), ("1.5", None), ("<unset>", None)],
)
def test_the_compilers_spelling_of_a_value_is_read_as_an_integer(text: str, value: int | None) -> None:
    from src.pkg.elaboration.combos.parameter_values import parameter_integer

    assert parameter_integer(text) == value


def test_a_finding_one_walk_reports_twice_stays_twice(tmp_path: Path) -> None:
    """A macro that uses another macro twice gives two findings with the same place, message and macro. The merge keeps both."""
    text = """`define ONE assign o = $time;
`define TWICE `ONE `ONE
module mid #(parameter N = 1)(output logic [63:0] o);
  `TWICE
endmodule
module top(output logic [63:0] o);
  mid #(.N(2)) m(.o(o));
endmodule
"""
    path = write(tmp_path, "t.sv", text)

    def times(**options: object) -> int:
        return len([d for d in analyze([path], jobs=1, use_cache=False, **options).diagnostics if d["code"] == "NO_TIME_SYSTEM_FUNCTION"])

    assert times(elaborated_widths=False) == 2
    assert times() == 2
