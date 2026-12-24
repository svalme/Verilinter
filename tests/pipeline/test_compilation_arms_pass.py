"""A file with an instance in a generate arm that the default parameter values judge wrongly is walked again with the compilation's answer.

The walk of a file switches an arm off from the default values of the parameters. Another instantiation can override a parameter and
switch it on, or the reverse. Once the compilation of the set says which arms it elaborated, the files with an instance the two
answers differ on are walked again (`pipeline/arm_pass.py`). The tests write real files, because an arm is named by the file's path."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.pipeline import arm_pass, stage2, workers
from src.pkg.pipeline.engine import analyze
from src.pkg.pipeline.prescans import file_fingerprint
from src.pkg.source_keys.generate_arm import GenerateArm
from src.pkg.source_keys.keys import SourceKey
from src.pkg.vocabulary.findings.rule_selection import RuleSelection
from tests.support.width_site_helpers import write

LEAF = "module leaf(input logic a, output logic y); assign y = a; endmodule\n"

def _design(default: int, override: int) -> str:
    """The instance `u` drives `w`, which an assign drives too, when `EN` is 1. `mid` declares the default and `top` overrides it."""
    return LEAF + f"""module mid #(parameter EN = {default})(input logic a, output logic y);
  logic w;
  if (EN) begin : g
    leaf u(.a(a), .y(w));
  end
  assign w = a;
  assign y = w;
endmodule
module top(input logic a, output logic y);
  mid #(.EN({override})) m(.a(a), .y(y));
endmodule
"""


# the default of EN switches the arm off and the parent switches it on
SWITCHED_ON = _design(0, 1)
# the default of EN leaves the arm on and the parent switches it off
SWITCHED_OFF = _design(1, 0)

AGREES = LEAF + """module mid #(parameter EN = 1)(input logic a, output logic y);
  logic w;
  if (EN) begin : g
    leaf u(.a(a), .y(w));
  end
  assign y = w;
endmodule
module top(input logic a, output logic y);
  mid #(.EN(1)) m(.a(a), .y(y));
endmodule
"""


def _codes(result: object, code: str) -> list[dict]:
    return [d for d in result.diagnostics if d["code"] == code]


def _instance(result: object, name: str) -> object:
    (found,) = [i for i in result.symbol_table.instantiations if i.instance_name == name]
    return found


CONFLICT = "INSTANCE_OUTPUT_DRIVER_CONFLICT"


def test_an_arm_the_parent_switches_on_gives_its_instance_the_driver_it_has(tmp_path: Path) -> None:
    path = write(tmp_path, "t.sv", SWITCHED_ON)
    walked_alone = analyze([path], jobs=1, use_cache=False, elaborated_widths=False)
    compiled = analyze([path], jobs=1, use_cache=False)
    assert _instance(walked_alone, "u").in_inactive_generate_branch is True
    assert _codes(walked_alone, CONFLICT) == []
    assert _instance(compiled, "u").in_inactive_generate_branch is False
    assert len(_codes(compiled, CONFLICT)) == 1


def test_an_arm_the_parent_switches_off_takes_the_driver_of_its_instance_away(tmp_path: Path) -> None:
    path = write(tmp_path, "t.sv", SWITCHED_OFF)
    walked_alone = analyze([path], jobs=1, use_cache=False, elaborated_widths=False)
    compiled = analyze([path], jobs=1, use_cache=False)
    assert _instance(walked_alone, "u").in_inactive_generate_branch is False
    assert len(_codes(walked_alone, CONFLICT)) == 1
    assert _instance(compiled, "u").in_inactive_generate_branch is True
    assert _codes(compiled, CONFLICT) == []


def test_an_instance_the_two_answers_agree_on_is_not_walked_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = write(tmp_path, "t.sv", AGREES)
    walked: list[int] = []
    original = arm_pass.walk_again
    monkeypatch.setattr(arm_pass, "walk_again", lambda *a, **k: walked.append(1) or original(*a, **k))
    result = analyze([path], jobs=1, use_cache=False)
    assert walked == []
    assert _instance(result, "u").in_inactive_generate_branch is False


def test_the_set_is_compiled_once_whether_or_not_the_sites_are_judged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = write(tmp_path, "t.sv", SWITCHED_ON)
    calls: list[str] = []
    for module, name in ((arm_pass, "arm_pass"), (stage2, "stage2")):
        original = module.combos_for_set
        monkeypatch.setattr(module, "combos_for_set", lambda *a, _o=original, _n=name, **k: calls.append(_n) or _o(*a, **k))
    analyze([path], jobs=1, use_cache=False)
    assert calls == ["arm_pass"]


def test_a_set_with_no_instance_in_a_generate_arm_is_not_compiled_for_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = write(tmp_path, "t.sv", LEAF + "module top(input logic a, output logic y); leaf u(.a(a), .y(y)); endmodule\n")
    calls: list[int] = []
    original = arm_pass.combos_for_set
    monkeypatch.setattr(arm_pass, "combos_for_set", lambda *a, **k: calls.append(1) or original(*a, **k))
    analyze([path], jobs=1, use_cache=False)
    assert calls == []


def test_no_symbol_rule_enabled_means_no_second_walk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = write(tmp_path, "t.sv", SWITCHED_ON)
    calls: list[int] = []
    original = arm_pass.combos_for_set
    monkeypatch.setattr(arm_pass, "combos_for_set", lambda *a, **k: calls.append(1) or original(*a, **k))
    analyze([path], jobs=1, use_cache=False, rule_selection=RuleSelection(enabled_codes=frozenset({"NO_GENERATE_FOR"})))
    assert calls == []


def test_a_warm_run_gives_the_findings_of_the_cold_run_and_one_entry_for_each_file(tmp_path: Path) -> None:
    first = write(tmp_path, "a.sv", SWITCHED_ON)
    second = write(tmp_path, "b.sv", AGREES.replace("module leaf", "module leaf2").replace("leaf u(", "leaf2 u2(").replace("module mid", "module mid2").replace("mid #", "mid2 #").replace("module top", "module top2"))
    store = tmp_path / "store.db"
    cold = analyze([first, second], jobs=1, store_path=store)
    warm = analyze([first, second], jobs=1, store_path=store)
    assert cold.cache_stats == {"hits": 0, "misses": 2}
    assert warm.cache_stats == {"hits": 2, "misses": 0}
    assert warm.diagnostics == cold.diagnostics
    assert _instance(warm, "u").in_inactive_generate_branch is False


def _fingerprint(arm_elaborated: dict | None) -> str | None:
    return file_fingerprint({}, {}, [], None, arm_elaborated)


def test_the_fingerprint_of_a_file_with_nothing_to_change_is_what_it_was() -> None:
    assert _fingerprint(None) == file_fingerprint({}, {}, [], None)
    assert _fingerprint({}) == _fingerprint(None)


def test_the_fingerprint_follows_the_answer_for_each_arm() -> None:
    arm = GenerateArm(SourceKey("f.sv", 1, 2), 0)
    other = GenerateArm(SourceKey("f.sv", 1, 2), 1)
    assert _fingerprint({arm: True}) != _fingerprint(None)
    assert _fingerprint({arm: True}) != _fingerprint({arm: False})
    assert _fingerprint({arm: True}) != _fingerprint({other: True})
    assert _fingerprint({arm: True, other: False}) == _fingerprint({other: False, arm: True})


def _walks(monkeypatch: pytest.MonkeyPatch, paths: list[Path], store: Path | None = None) -> int:
    """The number of files the workers walked in one run, not counting the walks of one module under another combination's
    parameter values (`test_parameter_shapes.py` counts those)."""
    walked: list[str] = []
    original = workers.lint_single_tree
    monkeypatch.setattr(
        workers,
        "lint_single_tree",
        lambda file_name, *a, **k: (walked.append(file_name) if k.get("shape") is None else None) or original(file_name, *a, **k),
    )
    analyze(paths, jobs=1, use_cache=store is not None, store_path=store)
    return len(walked)


def test_a_file_is_walked_again_only_when_an_instance_in_it_is_contradicted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    contradicted = write(tmp_path, "a.sv", SWITCHED_ON)
    agreeing = write(tmp_path, "b.sv", AGREES.replace("leaf", "leaf2").replace("mid", "mid2").replace("top", "top2"))
    assert _walks(monkeypatch, [agreeing]) == 1
    assert _walks(monkeypatch, [contradicted]) == 2
    assert _walks(monkeypatch, [contradicted, agreeing]) == 3


def test_a_warm_run_walks_no_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    paths = [write(tmp_path, "a.sv", SWITCHED_ON)]
    store = tmp_path / "store.db"
    assert _walks(monkeypatch, paths, store) == 2
    assert _walks(monkeypatch, paths, store) == 0
