"""Small generated designs that the shape tests grow one quantity at a time."""
from __future__ import annotations

_LEAF = "module leaf(input logic [3:0] a, output logic [3:0] y);\n  assign y = a;\nendmodule\n"


def _mid_body(leaves_per_mid: int, *, width_expr: str = "3:0", leaf_override: str = "") -> str:
    wires = "".join(f"  logic [{width_expr}] t_{i};\n" for i in range(leaves_per_mid))
    insts = "".join(f"  leaf{leaf_override} u_{i}(.a(a), .y(t_{i}));\n" for i in range(leaves_per_mid))
    return f"{wires}{insts}  assign y = t_0;\n"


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


def modules_in_one_file(modules: int) -> str:
    """`modules` leaf modules and one `top` instantiating each once, all declared in one file."""
    leaves = "".join(
        f"module m_{i}(input logic [3:0] a, output logic [3:0] y);\n  assign y = a;\nendmodule\n"
        for i in range(modules)
    )
    decls = "".join(f"  logic [3:0] t_{i};\n" for i in range(modules))
    insts = "".join(f"  m_{i} u_{i}(.a(a), .y(t_{i}));\n" for i in range(modules))
    top = f"module top(input logic [3:0] a, output logic [3:0] y);\n{decls}{insts}  assign y = t_0;\nendmodule\n"
    return leaves + top


def generate_loop_instances(iterations: int, leaves_per_mid: int = 4) -> dict[str, str]:
    """A generate loop whose body does not depend on the genvar, instantiating `mid` (which holds `leaves_per_mid` leaves)."""
    mid = (
        "module mid(input logic [3:0] a, output logic [3:0] y);\n"
        + _mid_body(leaves_per_mid)
        + "endmodule\n"
    )
    top = (
        "module top(input logic [3:0] a);\n"
        f"  for (genvar i = 0; i < {iterations}; i++) begin : g_i\n"
        "    logic [3:0] t;\n"
        "    mid u(.a(a), .y(t));\n"
        "  end\nendmodule\n"
    )
    return {"leaf.sv": _LEAF, "mid.sv": mid, "top.sv": top}


def module_chain(depth: int) -> str:
    """A chain of `depth` modules where `m_0` instantiates `m_1` down to `m_{depth-1}`."""
    mods = [f"module m_{depth - 1}(input logic [3:0] a, output logic [3:0] y);\n  assign y = a;\nendmodule\n"]
    for k in range(depth - 2, -1, -1):
        mods.append(
            f"module m_{k}(input logic [3:0] a, output logic [3:0] y);\n"
            f"  m_{k + 1} u(.a(a), .y(y));\nendmodule\n"
        )
    return "".join(mods)


def non_width_parameter_instances(count: int, leaves_per_mid: int = 4) -> dict[str, str]:
    """`count` instances of `mid` differing only in a parameter `ID` that affects no width."""
    mid = (
        "module mid #(parameter int ID = 0)(input logic [3:0] a, output logic [3:0] y);\n"
        "  localparam int TAG = ID;\n"
        + _mid_body(leaves_per_mid)
        + "endmodule\n"
    )
    decls = "".join(f"  logic [3:0] y_{k};\n" for k in range(1, count + 1))
    insts = "".join(f"  mid #(.ID({k})) u_{k}(.a(a), .y(y_{k}));\n" for k in range(1, count + 1))
    top = f"module top(input logic [3:0] a, output logic [3:0] y);\n{decls}{insts}  assign y = y_1;\nendmodule\n"
    return {"leaf.sv": _LEAF, "mid.sv": mid, "top.sv": top}


def width_parameter_instances(count: int, leaves_per_mid: int = 4) -> dict[str, str]:
    """`count` instances of `mid` differing in a parameter `W` that sizes its ports and internal signals."""
    leaf = "module leaf #(parameter int W = 4)(input logic [W-1:0] a, output logic [W-1:0] y);\n  assign y = a;\nendmodule\n"
    mid = (
        "module mid #(parameter int W = 4)(input logic [W-1:0] a, output logic [W-1:0] y);\n"
        + _mid_body(leaves_per_mid, width_expr="W-1:0", leaf_override=" #(.W(W))")
        + "endmodule\n"
    )
    decls = "".join(f"  logic [{k - 1}:0] y_{k};\n" for k in range(1, count + 1))
    insts = "".join(f"  mid #(.W({k})) u_{k}(.a(a[{k - 1}:0]), .y(y_{k}));\n" for k in range(1, count + 1))
    top = f"module top(input logic [{count - 1}:0] a, output logic y);\n{decls}{insts}  assign y = y_1[0];\nendmodule\n"
    return {"leaf.sv": leaf, "mid.sv": mid, "top.sv": top}


def instance_port_connections(ports: int) -> dict[str, str]:
    """One leaf module with `ports` inputs plus one output, instantiated once with named port connections."""
    port_list = ",\n".join([*(f"  input logic [3:0] p_{i}" for i in range(ports)), "  output logic [3:0] y"])
    leaf = f"module leaf(\n{port_list}\n);\n  assign y = p_0;\nendmodule\n"
    conns = ", ".join([*(f".p_{i}(a)" for i in range(ports)), ".y(y)"])
    top = f"module top(input logic [3:0] a, output logic [3:0] y);\n  leaf u({conns});\nendmodule\n"
    return {"leaf.sv": leaf, "top.sv": top}


def package_declarations(declarations: int) -> dict[str, str]:
    """One package declaring `declarations` localparams, imported by one module."""
    params = "".join(f"  localparam int C_{i} = {i};\n" for i in range(declarations))
    pkg = f"package p;\n{params}endpackage\n"
    top = "import p::*;\nmodule top(output logic [3:0] y);\n  assign y = C_0[3:0];\nendmodule\n"
    return {"pkg.sv": pkg, "top.sv": top}


def assigned_variables_in_block(variables: int) -> str:
    """One `always_comb` block conditionally assigning `variables` module-level signals."""
    decls = "".join(f"  logic [3:0] v_{i};\n" for i in range(variables))
    stmts = "".join(f"    if (cond) v_{i} = a;\n" for i in range(variables))
    return (
        "module top(input logic cond, input logic [3:0] a, output logic [3:0] y);\n"
        f"{decls}  always_comb begin\n{stmts}  end\n  assign y = v_0;\nendmodule\n"
    )


def files_including_header(files: int, *, include_header: bool = True) -> dict[str, str]:
    """`files` modules in separate files, either all including one shared header or using a literal width."""
    sources: dict[str, str] = {}
    if include_header:
        sources["shared.svh"] = "localparam int SHARED_W = 4;\n"
        for i in range(files):
            sources[f"m_{i}.sv"] = (
                '`include "shared.svh"\n'
                f"module m_{i}(input logic [SHARED_W-1:0] a, output logic [SHARED_W-1:0] y);\n"
                "  assign y = a;\nendmodule\n"
            )
    else:
        for i in range(files):
            sources[f"m_{i}.sv"] = (
                f"module m_{i}(input logic [3:0] a, output logic [3:0] y);\n"
                "  assign y = a;\nendmodule\n"
            )
    return sources


def else_if_chain_of_blocks(branches: int) -> str:
    """The same chain with a `begin ... end` block as the branch of every link."""
    lines = ["    if (sel == 16'd0) begin y = a; end\n"]
    lines.extend(f"    else if (sel == 16'd{i}) begin y = a; end\n" for i in range(1, branches))
    lines.append("    else begin y = 4'd0; end\n")
    return (
        "module top(input logic [15:0] sel, input logic [3:0] a, output logic [3:0] y);\n  always_comb begin\n"
        + "".join(lines)
        + "  end\nendmodule\n"
    )


def nested_generate_writes(depth: int) -> str:
    """A module whose output bit `k` is written inside the `k`-th of `depth` nested `if` generate blocks, so that a use
    at level `k` has `k` generate constructs above it and no subroutine call anywhere."""
    lines = [f"module top(input logic a, output logic [{depth - 1}:0] y);"]
    for level in range(depth):
        lines.append(f"  if (1) begin : g{level}")
        lines.append(f"    assign y[{level}] = a;")
    lines.extend(["  end"] * depth)
    lines.append("endmodule")
    return "\n".join(lines) + "\n"


def nested_temporary_reads(depth: int) -> str:
    """One `always_comb` block of `depth` nested `if` levels. A temporary is written at the top and read at every level,
    and each level assigns its own signal conditionally."""
    decls = "  logic [3:0] t;\n" + "".join(f"  logic [3:0] v_{i};\n" for i in range(depth))
    body = "    if (cond) begin\n      t = a;\n"
    for i in range(depth):
        body += f"      if (cond) begin\n        v_{i} = t;\n"
    body += "      end\n" * depth + "    end\n"
    return (
        "module top(input logic cond, input logic [3:0] a, output logic [3:0] y);\n"
        f"{decls}  always_comb begin\n{body}  end\n  assign y = v_0;\nendmodule\n"
    )


def nested_assignments_in_block(depth: int, block_keyword: str = "always_comb") -> str:
    """One procedural block of `depth` nested `if` levels with a blocking assignment to its own signal at each level."""
    sensitivity = " @(posedge clk)" if block_keyword == "always_ff" else ""
    decls = "".join(f"  logic [3:0] v_{i};\n" for i in range(depth))
    body = "    if (c) begin\n"
    for i in range(depth):
        body += f"      if (c) begin\n        v_{i} = a;\n"
    body += "      end\n" * depth + "    end\n"
    return (
        "module top(input logic clk, input logic c, input logic [3:0] a, output logic y);\n"
        f"{decls}  {block_keyword}{sensitivity} begin\n{body}  end\n  assign y = v_0[0];\nendmodule\n"
    )


def deeply_nested_late_branch_block(links: int) -> str:
    """An `if ... else if` chain of `links` links inside one `if` block, the last branch a block. The chain crosses the
    nesting threshold, so the finding is placed on the head of the chain, `links` conditionals above that block."""
    chain = "      if (c) y = a;\n" + "".join(f"      else if (c) y = a + 4'd{i};\n" for i in range(1, links))
    chain += "      else begin y = 4'd0; end\n"
    return (
        "module top(input logic c, input logic [3:0] a, output logic [3:0] y);\n  always_comb begin\n"
        f"    if (c) begin\n{chain}    end\n  end\nendmodule\n"
    )
