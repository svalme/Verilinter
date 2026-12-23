"""Each combination records which arm of every generate construct the compiler elaborated.

The compiler makes a block for every arm and marks the ones no instance takes as uninstantiated. An arm is named by the text of its
construct and its position in it (`source_keys/generate_arm.py`), and a combination says for each arm it made a block for whether
it elaborates it."""
from __future__ import annotations

import json
from pathlib import Path

from src.pkg.analysis.generate.arms import generate_arms_above
from src.pkg.elaboration.combos.slices import decode_slice, encode_slice, modules_by_file
from src.pkg.elaboration.width_walker import build_elaborated_widths
from src.pkg.parser._syntax_queries.procedural.syntax_walks import node_syntax_children
from src.pkg.parser.parse import parse_file
from src.pkg.parser.traversal.preorder import preorder
from tests.support.width_site_helpers import write

TEXT = """module leaf #(parameter EN = 0, M = 3, N = 2)(input logic a, output logic y);
  if (EN) begin : on wire w_on; end else begin : off wire w_off; end
  if (EN) wire bare;
  case (M)
    0: begin : zero wire z0; end
    3: begin : three wire z3; end
    default: begin : other wire zd; end
  endcase
  for (genvar i = 0; i < N; i++) begin : run wire q; end
  for (genvar j = 0; j < 0; j++) begin : none wire q; end
  if (EN) begin : outer_on
    if (M) begin : inner wire n; end
    for (genvar k = 0; k < 2; k++) begin : inner_loop wire r; end
  end else if (M == 3) begin : chain_mid wire m; end
  else begin : chain_last wire l; end
endmodule
module top(input logic a, output logic y);
  leaf u(a, y);
endmodule
"""


def _elaborated(tmp_path: Path, text: str = TEXT, module: str = "leaf") -> dict[tuple[str, int], bool]:
    """The arms of `module`, as (text of the construct up to its first line break, arm) -> elaborated."""
    path = write(tmp_path, "t.sv", text)
    record = build_elaborated_widths([path], with_combos=True).combos
    (found,) = [found for key, found in record.modules.items() if key.name == module]
    (combination,) = found.combinations
    return {(text[arm.construct.start : arm.construct.end].split("\n")[0], arm.arm): elaborated for arm, elaborated in combination.arms.items()}


def test_an_if_generate_elaborates_the_arm_its_condition_selects(tmp_path: Path) -> None:
    arms = _elaborated(tmp_path)
    assert arms[("if (EN) begin : on wire w_on; end else begin : off wire w_off; end", 0)] is False
    assert arms[("if (EN) begin : on wire w_on; end else begin : off wire w_off; end", 1)] is True


def test_an_arm_with_no_begin_end_block_is_an_arm_too(tmp_path: Path) -> None:
    assert _elaborated(tmp_path)[("if (EN) wire bare;", 0)] is False


def test_a_case_generate_names_its_arms_by_the_position_of_the_item(tmp_path: Path) -> None:
    arms = {arm: elaborated for (construct, arm), elaborated in _elaborated(tmp_path).items() if construct == "case (M)"}
    assert arms == {0: False, 1: True, 2: False}


def test_a_loop_body_is_elaborated_when_it_runs_at_least_once(tmp_path: Path) -> None:
    arms = _elaborated(tmp_path)
    assert arms[("for (genvar i = 0; i < N; i++) begin : run wire q; end", 0)] is True
    assert arms[("for (genvar j = 0; j < 0; j++) begin : none wire q; end", 0)] is False


def test_an_arm_inside_an_arm_that_is_switched_off_is_not_elaborated(tmp_path: Path) -> None:
    arms = _elaborated(tmp_path)
    assert arms[("if (M) begin : inner wire n; end", 0)] is False
    assert arms[("for (genvar k = 0; k < 2; k++) begin : inner_loop wire r; end", 0)] is False


def test_the_arms_of_an_else_if_chain_belong_to_the_construct_that_holds_them(tmp_path: Path) -> None:
    arms = _elaborated(tmp_path)
    chain = "if (M == 3) begin : chain_mid wire m; end"
    assert arms[(chain + "", 0)] is True
    assert [arm for (construct, arm) in arms if construct.startswith("if (M == 3)")] == [0, 1]
    assert arms[("if (M == 3) begin : chain_mid wire m; end", 1)] is False


def test_a_module_with_no_generate_construct_has_no_arms(tmp_path: Path) -> None:
    assert _elaborated(tmp_path, "module plain(input logic a, output logic y); assign y = a; endmodule\n", "plain") == {}


def test_the_arms_survive_the_stored_form(tmp_path: Path) -> None:
    path = write(tmp_path, "t.sv", TEXT)
    record = build_elaborated_widths([path], with_combos=True).combos
    for modules in modules_by_file(record).values():
        payload, slice_hash = encode_slice(modules)
        again = decode_slice(json.loads(json.dumps(payload)))
        assert encode_slice(again) == (payload, slice_hash)
        assert {k.name: found.combinations[0].arms for k, found in again.items()} == {k.name: found.combinations[0].arms for k, found in modules.items()}


def test_the_syntax_names_the_arms_above_a_node_as_the_compilation_does(tmp_path: Path) -> None:
    """Every arm above a declaration is one the compilation recorded, and the arms say what the compilation says of the block."""
    path = write(tmp_path, "t.sv", TEXT)
    record = build_elaborated_widths([path], with_combos=True).combos
    (found,) = [found for key, found in record.modules.items() if key.name == "leaf"]
    recorded = found.combinations[0].arms
    tree = parse_file(str(path))
    wires = {
        node.declarators[0].name.value: node
        for node in preorder(tree.root, lambda n: list(node_syntax_children(n)))
        if type(node).__name__ == "NetDeclarationSyntax"
    }
    expected = {"w_on": False, "w_off": True, "bare": False, "z0": False, "z3": True, "zd": False, "q": True, "n": False, "r": False, "m": True, "l": False}
    seen = set()
    for name, node in wires.items():
        arms = generate_arms_above(node, tree.sourceManager)
        assert arms and None not in arms, name
        assert all(arm in recorded for arm in arms), name
        if name in expected and name != "q":
            assert all(recorded[arm] for arm in arms) is expected[name], name
        seen.add(name)
    assert {"w_on", "w_off", "bare", "z0", "z3", "zd", "n", "r", "m", "l"} <= seen
