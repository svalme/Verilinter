"""The walks under the parameter values of a combination grow with the combinations, one module at a time, and stop at a limit.

A file with several modules is walked once for each (module, combination), not once for each choice of a combination in every
module, so the work is the sum of the modules' combinations and not their product. A module with more combinations than
`SHAPE_LIMIT` is not walked under any of them."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.pipeline import workers
from src.pkg.pipeline.engine import analyze
from src.pkg.vocabulary.generate.limits import SHAPE_LIMIT
from tests.support.width_site_helpers import write


def _design(modules: int, shapes: int) -> str:
    """`modules` modules in one file, each instantiated with `shapes` distinct values of its one parameter (none is its default)."""
    text = ""
    for module in range(modules):
        text += f"""module m{module} #(parameter N = 1)(input logic [7:0] a, output logic [7:0] o);
  logic [N:0] s;
  for (genvar i = 0; i < N; i++) begin : g
    assign s[i] = a[i];
  end
  assign o = '0;
endmodule
"""
    ports = ", ".join(f"output logic [7:0] o{m}_{s}" for m in range(modules) for s in range(shapes))
    text += f"module top(input logic [7:0] a, {ports});\n"
    for module in range(modules):
        for shape in range(shapes):
            text += f"  m{module} #(.N({shape + 2})) u{module}_{shape}(.a(a), .o(o{module}_{shape}));\n"
    return text + "endmodule\n"


def _shape_walks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, modules: int, shapes: int) -> list:
    calls: list = []
    original = workers.lint_single_tree
    monkeypatch.setattr(workers, "lint_single_tree", lambda *a, **k: calls.append(k.get("shape")) or original(*a, **k))
    analyze([write(tmp_path, f"d{modules}_{shapes}.sv", _design(modules, shapes))], jobs=1, use_cache=False)
    return [shape for shape in calls if shape is not None]


def test_a_file_of_several_modules_is_walked_once_for_each_module_and_combination(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    walks = _shape_walks(tmp_path, monkeypatch, modules=3, shapes=3)
    assert len(walks) == 9  # the sum over the modules; their product would be 27
    assert sorted({shape.module for shape in walks}) == ["m0", "m1", "m2"]


def test_the_walks_grow_in_a_line_with_the_combinations(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    counts = [len(_shape_walks(tmp_path, monkeypatch, modules=2, shapes=shapes)) for shapes in (2, 4, 8)]
    assert counts == [4, 8, 16]


def test_a_module_past_the_limit_is_walked_under_no_combination(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert len(_shape_walks(tmp_path, monkeypatch, modules=1, shapes=SHAPE_LIMIT)) == SHAPE_LIMIT
    assert _shape_walks(tmp_path, monkeypatch, modules=1, shapes=SHAPE_LIMIT + 1) == []
