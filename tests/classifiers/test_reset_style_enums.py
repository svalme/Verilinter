"""The reset a block has and the count of edges in its sensitivity list are enums that store as the same text."""
from __future__ import annotations

import pyslang as sl

from src.pkg.classifiers.reset import classify_reset
from src.pkg.parser.syntax import EdgeCountClass, edge_count_class
from src.pkg.semantic.models import ResetStyle

BLOCKS = {
    "one edge, tested reset": ("always_ff @(posedge clk) if (!rst_n) q <= 0; else q <= d;", EdgeCountClass.SYNC, ResetStyle.SYNC),
    "two edges, listed reset": ("always_ff @(posedge clk or negedge rst_n) if (!rst_n) q <= 0; else q <= d;", EdgeCountClass.ASYNC, ResetStyle.ASYNC),
    "one edge, no reset": ("always_ff @(posedge clk) q <= d;", EdgeCountClass.SYNC, None),
    "no edge": ("always_comb q = d;", None, None),
}


def _block(body: str):
    tree = sl.SyntaxTree.fromText(f"module m(input logic clk, rst_n, d, output logic q); {body} endmodule")
    found = []

    def walk(node) -> None:
        if node.kind.name in ("AlwaysBlock", "AlwaysFFBlock", "AlwaysCombBlock"):
            found.append(node)
        for child in node:
            if child is not None and isinstance(child, sl.SyntaxNode):
                walk(child)

    walk(tree.root)
    return found[0]


def test_each_block_has_the_edge_count_class_and_reset_style_of_its_text() -> None:
    for body, edges, style in BLOCKS.values():
        raw = _block(body)
        reset = classify_reset(raw)

        assert edge_count_class(raw) is edges
        assert (reset.value if reset.is_stated else None) is style


def test_the_members_equal_the_text_the_records_store() -> None:
    assert ResetStyle("async") is ResetStyle.ASYNC and str(ResetStyle.SYNC) == "sync"
    assert EdgeCountClass("sync") is EdgeCountClass.SYNC
