"""How often the generate arm collector looks for arms, and that asking by kind loses no arm.

The collector sees every node of a walk. It reads the kind of the node once and asks for arms only at the kinds that can
hold some, so the number of times it looks for arms follows the generate constructs of the file and not its nodes."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.parser.parse import parse_file
from src.pkg.pipeline import arm_collector
from src.pkg.pipeline.engine import analyze
from src.pkg.pipeline.workers import lint_single_tree
from tests.support.pass_counting import count_calls

ARMS = "arms.py:arms_of_construct"

SOURCE = """
module top #(parameter A = 1, parameter B = 2) (output logic y);
  if (A) begin : a0
    logic p;
  end else if (B) begin : a1
    logic q;
  end else begin : a2
    logic r;
  end
  case (B)
    1: begin : c1 logic s; end
    default: begin : c2 logic t; end
  endcase
  for (genvar i = 0; i < 2; i++) begin : l
    logic u;
  end
endmodule
"""


def _design(fillers: int) -> str:
    extra = "".join(f"  assign w{i} = {i % 2};\n" for i in range(fillers))
    wires = "".join(f"  wire w{i};\n" for i in range(fillers))
    return "module top #(parameter A = 1) ();\n" + wires + extra + "  if (A) begin : g\n    logic p;\n  end\nendmodule\n"


def _looked(root: Path, fillers: int) -> int:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(_design(fillers).encode("utf-8"))
    return count_calls(lambda: analyze([path], jobs=1, use_cache=False), [ARMS])[ARMS]


def test_the_collector_looks_for_arms_once_for_each_construct_not_for_each_node(tmp_path: Path) -> None:
    none, ten, forty = (_looked(tmp_path / f"n{n}", n) for n in (0, 10, 40))

    assert none >= 1, "the construct was not looked at"
    assert none == ten == forty, (none, ten, forty)


class _NoRules:
    def check(self, *_args, **_kwargs) -> list:
        return []


def _every_node(self, vnode, ctx):
    if not arm_collector.arms_of_construct(vnode.raw):
        return
    for arm, active in arm_collector.arm_defaults(vnode.raw, ctx.scope(), vnode.tree.sourceManager, ctx):
        self._active[arm] = self._active.get(arm, False) or active


def _payloads(path: Path) -> list:
    return lint_single_tree(str(path), parse_file(path), rule_runner_inst=_NoRules(), site_families=frozenset()).generate_arm_defaults


def test_asking_by_kind_finds_the_arms_that_asking_every_node_finds(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    path = tmp_path / "arms.sv"
    path.write_text(SOURCE, encoding="utf-8")
    by_kind = _payloads(path)
    monkeypatch.setattr(arm_collector.GenerateArmCollector, "observe", _every_node)
    assert by_kind and by_kind == _payloads(path)
