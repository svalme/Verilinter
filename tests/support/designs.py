"""Small generated designs that the shape tests grow one quantity at a time."""
from __future__ import annotations


def else_if_chain(branches: int) -> str:
    """One `always_comb` block with an if / else-if chain of `branches` links, each reading signals."""
    lines = ["    if (sel == 16'd0) y = a;\n"]
    lines.extend(f"    else if (sel == 16'd{i}) y = a;\n" for i in range(1, branches))
    lines.append("    else y = 4'd0;\n")
    return (
        "module top(input logic [15:0] sel, input logic [3:0] a, output logic [3:0] y);\n  always_comb begin\n"
        + "".join(lines)
        + "  end\nendmodule\n"
    )
