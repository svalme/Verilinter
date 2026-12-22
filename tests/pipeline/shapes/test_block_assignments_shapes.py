"""Shape test for the assignments of one procedural block.

The mixed-style and repeated-write triggers, the write summary of each module member and the state machine search each need
"the assignments inside this block". Each used to walk the block itself, so a block was walked once for every consumer. The
walk is made once for the block (`block_assignments`) and every consumer reads it, so the walks of a design follow the size of
its blocks and not the number of consumers.
"""
from __future__ import annotations

from pathlib import Path

from src.pkg.analysis.assignments.block_assignments import block_assignments
from src.pkg.caching.node_cache import NodeCache
from src.pkg.classifiers.assignment_triggers import procedural_block_assignment_triggers
from src.pkg.parser.parse import parse_file
from src.pkg.parser.types import ProceduralBlockNode, SyntaxNode
from tests.support.pass_counting import count_calls

WALKED = "branches.py:_same_block_children"


def _block(path: Path) -> object:
    tree = parse_file(path)
    stack = [tree.root]
    while stack:
        node = stack.pop()
        if isinstance(node, ProceduralBlockNode):
            return node
        stack.extend(child for child in node if isinstance(child, SyntaxNode))
    raise AssertionError("no procedural block")


def _write(root: Path) -> Path:
    path = root / "block.sv"
    path.write_text(
        "module m(input logic clk, input logic a, output logic y);\n"
        "  logic [3:0] r, s;\n"
        "  always_ff @(posedge clk) begin\n"
        "    if (a) r <= 4'd1; else r <= 4'd2;\n"
        "    s <= r;\n"
        "  end\n"
        "  assign y = a;\n"
        "endmodule\n",
        encoding="utf-8",
    )
    return path


def test_a_block_is_walked_once_for_every_consumer_that_asks(tmp_path: Path) -> None:
    block = _block(_write(tmp_path))
    cache = NodeCache()
    first = count_calls(lambda: block_assignments(block, cache), [WALKED])[WALKED]
    triggers = count_calls(lambda: procedural_block_assignment_triggers(block, cache), [WALKED])[WALKED]
    again = count_calls(lambda: block_assignments(block, cache), [WALKED])[WALKED]

    assert first > 0
    assert triggers == again == 0, (first, triggers, again)


def test_without_a_cache_the_block_is_walked_for_each_call(tmp_path: Path) -> None:
    block = _block(_write(tmp_path))
    once = count_calls(lambda: block_assignments(block, None), [WALKED])[WALKED]
    twice = count_calls(lambda: (block_assignments(block, None), block_assignments(block, None)), [WALKED])[WALKED]

    assert twice == 2 * once


def test_the_assignments_of_a_block_are_listed_in_source_order(tmp_path: Path) -> None:
    block = _block(_write(tmp_path))
    found = block_assignments(block, NodeCache())

    assert [view.target_names for view in found.views] == [("r",), ("r",), ("s",)]
    assert found.written_names == frozenset({"r", "s"})
