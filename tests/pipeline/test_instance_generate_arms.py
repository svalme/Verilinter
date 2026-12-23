"""Each instance record keeps the arms of the generate constructs it sits in, as the compilation names them.

The arms depend on the text of the file alone, so they are kept with the file's result and a later step can ask the compilation
(`Combination.arms`) whether any instance elaborates them."""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from src.pkg.elaboration.width_walker import build_elaborated_widths
from src.pkg.parser.parse import parse_file
from src.pkg.pipeline.workers import lint_single_tree, worker_result_from_payload
from src.pkg.semantic.models import InstanceRecord
from tests.support.width_site_helpers import write

TEXT = """module leaf(input logic a, output logic y); assign y = a; endmodule
module top #(parameter EN = 0, N = 2)(input logic a, output logic y);
  leaf plain(a, y);
  if (EN) begin : on
    leaf in_on(a, y);
  end else begin : off
    leaf in_off(a, y);
  end
  for (genvar i = 0; i < N; i++) begin : run
    if (EN) begin : deep
      leaf in_deep(a, y);
    end
  end
endmodule
"""


def _instances(path: Path) -> dict[str, InstanceRecord]:
    result = lint_single_tree(str(path), parse_file(str(path)))
    return {str(inst.instance_name): inst for inst in result.instantiations}


def test_an_instance_outside_every_generate_construct_has_no_arms(tmp_path: Path) -> None:
    assert _instances(write(tmp_path, "t.sv", TEXT))["plain"].generate_arms == ()


def test_an_instance_names_the_arm_of_each_construct_above_it(tmp_path: Path) -> None:
    found = _instances(write(tmp_path, "t.sv", TEXT))
    assert [arm.arm for arm in found["in_on"].generate_arms] == [0]
    assert [arm.arm for arm in found["in_off"].generate_arms] == [1]
    assert len(found["in_deep"].generate_arms) == 2  # the loop first, then the `if` inside it
    assert found["in_deep"].generate_arms[0].construct != found["in_deep"].generate_arms[1].construct


def test_the_arms_are_the_ones_the_compilation_recorded_for_the_same_file(tmp_path: Path) -> None:
    path = write(tmp_path, "t.sv", TEXT)
    record = build_elaborated_widths([path], with_combos=True).combos
    (found,) = [found for key, found in record.modules.items() if key.name == "top"]
    recorded = found.combinations[0].arms
    instances = _instances(path)
    for name in ("in_on", "in_off", "in_deep"):
        assert all(arm in recorded for arm in instances[name].generate_arms), name
    elaborated = {name: all(recorded[arm] for arm in instances[name].generate_arms) for name in ("in_on", "in_off", "in_deep")}
    assert elaborated == {"in_on": False, "in_off": True, "in_deep": False}


def test_the_arms_survive_the_stored_form(tmp_path: Path) -> None:
    for instance in _instances(write(tmp_path, "t.sv", TEXT)).values():
        again = InstanceRecord.from_dict(json.loads(json.dumps(instance.to_dict())))
        assert again.generate_arms == instance.generate_arms
        assert again.to_dict() == instance.to_dict()


def test_a_result_stored_before_the_arms_were_kept_has_none() -> None:
    assert InstanceRecord.from_dict({"parent_module": "top", "child_module": "leaf"}).generate_arms == ()


def test_the_arms_survive_the_stored_result_of_a_file(tmp_path: Path) -> None:
    """The form a file's result takes in the analysis store (the result as plain data, written as JSON)."""
    path = write(tmp_path, "t.sv", TEXT)
    result = lint_single_tree(str(path), parse_file(str(path)))
    again = worker_result_from_payload(json.loads(json.dumps(asdict(result), default=str)))
    assert [inst.generate_arms for inst in again.instantiations] == [inst.generate_arms for inst in result.instantiations]
    assert any(inst.generate_arms for inst in again.instantiations)
