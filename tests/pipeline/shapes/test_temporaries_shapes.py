"""How the work of the block-local temporary and latch checks grows with assigned variables and combinational blocks.

When a combinational block has a latch candidate, `NO_LATCH_IN_ALWAYS_COMB` checks each conditionally assigned variable
for whether it is a block-local temporary. Indexing the module's ports and identifier occurrences once per module in the
module cache keeps identifier iteration linear in the module size (instead of variables times module size) and port
extraction constant per module, while sharing one `SubtreeAssignmentTargets` index across the latch checks of one block.
"""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze
from tests.support.designs import assigned_variables_in_block
from tests.support.pass_counting import count_calls


def _cold_counts(root: Path, source: str, names: list[str]) -> dict[str, int]:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(source.encode("utf-8"))
    return count_calls(lambda: analyze([path], jobs=1, use_cache=False), names)


def _multiple_comb_blocks(blocks: int) -> str:
    decls = "".join(f"  logic [3:0] v_{i}, t_{i};\n" for i in range(blocks))
    comb_blocks = "".join(
        f"  always_comb begin\n"
        f"    if (cond) begin\n"
        f"      t_{i} = a;\n"
        f"      v_{i} = t_{i};\n"
        f"    end\n"
        f"  end\n"
        for i in range(blocks)
    )
    return (
        "module top(input logic cond, input logic [3:0] a, output logic [3:0] y);\n"
        f"{decls}{comb_blocks}  assign y = v_0;\nendmodule\n"
    )


def test_module_identifiers_are_not_rescanned_per_assigned_variable_in_a_block(tmp_path: Path) -> None:
    names = [
        "blocks.py:iter_identifier_nodes",
        "module_ports.py:module_port_directions",
        "temporaries.py:is_block_local_temporary",
        "branches.py:__init__",
    ]
    four, eight, sixteen = (
        _cold_counts(tmp_path / f"n{n}", assigned_variables_in_block(n), names) for n in (4, 8, 16)
    )

    assert eight["temporaries.py:is_block_local_temporary"] - four["temporaries.py:is_block_local_temporary"] == 4
    assert sixteen["temporaries.py:is_block_local_temporary"] - eight["temporaries.py:is_block_local_temporary"] == 8
    step_low = eight["blocks.py:iter_identifier_nodes"] - four["blocks.py:iter_identifier_nodes"]
    step_high = sixteen["blocks.py:iter_identifier_nodes"] - eight["blocks.py:iter_identifier_nodes"]
    assert step_high == 2 * step_low, (
        four["blocks.py:iter_identifier_nodes"],
        eight["blocks.py:iter_identifier_nodes"],
        sixteen["blocks.py:iter_identifier_nodes"],
    )
    assert (
        four["module_ports.py:module_port_directions"]
        == eight["module_ports.py:module_port_directions"]
        == sixteen["module_ports.py:module_port_directions"]
    )
    assert four["branches.py:__init__"] == eight["branches.py:__init__"] == sixteen["branches.py:__init__"] == 1


def test_multiple_combinational_blocks_in_one_module_share_the_module_index(tmp_path: Path) -> None:
    names = ["module_ports.py:module_port_directions", "branches.py:__init__", "blocks.py:iter_identifier_nodes"]
    two, four, eight = (_cold_counts(tmp_path / f"b{b}", _multiple_comb_blocks(b), names) for b in (2, 4, 8))

    assert (
        two["module_ports.py:module_port_directions"]
        == four["module_ports.py:module_port_directions"]
        == eight["module_ports.py:module_port_directions"]
    )
    assert two["branches.py:__init__"] == 2
    assert four["branches.py:__init__"] == 4
    assert eight["branches.py:__init__"] == 8
    step_low = four["blocks.py:iter_identifier_nodes"] - two["blocks.py:iter_identifier_nodes"]
    step_high = eight["blocks.py:iter_identifier_nodes"] - four["blocks.py:iter_identifier_nodes"]
    assert step_high == 2 * step_low, (
        two["blocks.py:iter_identifier_nodes"],
        four["blocks.py:iter_identifier_nodes"],
        eight["blocks.py:iter_identifier_nodes"],
    )
