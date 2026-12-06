"""Port connection widths of an elaborated file set: which instances are recorded and under which module name."""
from __future__ import annotations

from pathlib import Path

import pyslang as sl
import pytest

from src.pkg.elaboration import width_walker
from src.pkg.elaboration.elaborated_widths import ElaboratedWidths
from src.pkg.elaboration.width_walker import build_from_trees


def _build(tmp_path: Path, text: str, with_connections: bool = True, with_expressions: bool = True) -> ElaboratedWidths:
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "top.sv"
    path.write_bytes(text.encode("utf-8"))
    manager = sl.SourceManager()
    bag = width_walker._options_bag(None)
    tree = sl.SyntaxTree.fromFile(str(path), manager, options=bag)
    return build_from_trees([tree], bag, with_connections=with_connections, with_expressions=with_expressions)


LEAF = "module leaf(input logic [3:0] a); endmodule\n"


def test_instance_in_a_branch_that_is_on_is_found_under_the_enclosing_module(tmp_path: Path) -> None:
    record = _build(tmp_path, LEAF + "module top(input logic [3:0] p);\n  if (1) begin : g_on\n    leaf u_on(.a(p));\n  end\nendmodule\n")

    assert record.connection_widths("top", "u_on", "a") == frozenset({(4, 4)})


def test_instance_of_a_branch_that_is_off_has_no_connection_width_while_its_neighbour_has_one(tmp_path: Path) -> None:
    record = _build(
        tmp_path,
        LEAF + "module top(input logic [3:0] p);\n  if (0) begin : g_off\n    leaf u_off(.a(p));\n  end\n  leaf u_on(.a(p));\nend"
        "module\n".replace("end" "module", "endmodule"),
    )

    assert record.connection_widths("top", "u_off", "a") == frozenset()
    assert record.connection_widths("top", "u_on", "a") == frozenset({(4, 4)})


def test_instance_array_of_two_dimensions_is_found_by_the_array_name(tmp_path: Path) -> None:
    record = _build(tmp_path, LEAF + "module top(input logic [3:0] p);\n  leaf u_grid [1:0][1:0] (.a(p));\nendmodule\n")

    assert record.connection_widths("top", "u_grid", "a") == frozenset({(4, 4)})


def test_two_top_modules_that_share_a_child_each_keep_their_own_connection(tmp_path: Path) -> None:
    record = _build(
        tmp_path,
        LEAF
        + "module mid(input logic [3:0] x); leaf u_in_mid(.a(x)); endmodule\n"
        + "module top_a(input logic [3:0] p); mid u_m(.x(p)); leaf u_direct(.a(p)); endmodule\n"
        + "module top_b(input logic [1:0] q); mid u_m(.x({2'b0, q})); endmodule\n",
    )

    assert record.connection_widths("mid", "u_in_mid", "a") == frozenset({(4, 4)})
    assert record.connection_widths("top_a", "u_m", "x") == frozenset({(4, 4)})
    assert record.connection_widths("top_b", "u_m", "x") == frozenset({(4, 4)})
    assert record.connection_widths("top_a", "u_direct", "a") == frozenset({(4, 4)})


def test_a_record_built_without_connections_has_none_but_keeps_the_expression_widths(tmp_path: Path) -> None:
    record = _build(tmp_path, LEAF + "module top(input logic [3:0] p);\n  leaf u(.a(p));\nendmodule\n", with_connections=False)

    assert record.connection_widths("top", "u", "a") == frozenset()
    assert len(record) > 0


def test_instances_below_the_instance_depth_limit_are_not_recorded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(width_walker, "_MAX_INSTANCE_DEPTH", 2)
    record = _build(
        tmp_path,
        LEAF
        + "module c(input logic [3:0] a); leaf u_d(.a(a)); endmodule\n"
        + "module b(input logic [3:0] a); c u_c(.a(a)); endmodule\n"
        + "module top(input logic [3:0] p); b u_b(.a(p)); endmodule\n",
    )

    assert record.connection_widths("top", "u_b", "a") == frozenset({(4, 4)})
    assert record.connection_widths("b", "u_c", "a") == frozenset({(4, 4)})
    assert record.connection_widths("c", "u_d", "a") == frozenset()


def test_a_module_past_the_body_cap_keeps_the_connections_of_the_assignments_walked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(width_walker, "_MAX_BODIES_PER_MODULE", 1)
    record = _build(
        tmp_path,
        "module leaf #(parameter int W = 1) (input logic [W-1:0] a); endmodule\n"
        "module mid #(parameter int W = 1) (input logic [W-1:0] x); leaf #(W) u_leaf(.a(x)); endmodule\n"
        "module top(input logic [1:0] p, input logic [2:0] q); mid #(2) u_two(.x(p)); mid #(3) u_three(.x(q)); endmodule\n",
    )

    widths = record.connection_widths("mid", "u_leaf", "a")
    assert len(widths) == 1
    assert record.limited_modules


DESIGNS_WITH_CONNECTIONS = {
    "branch_and_array": LEAF
    + "module top(input logic [3:0] p);\n"
    + "  if (1) begin : g\n    leaf u_on(.a(p));\n  end\n"
    + "  leaf u_grid [1:0][1:0] (.a(p));\n"
    + "endmodule\n",
    "shared_by_two_tops": LEAF
    + "module mid(input logic [3:0] x); leaf u_in_mid(.a(x)); endmodule\n"
    + "module top_a(input logic [3:0] p); mid u_m(.x(p)); endmodule\n"
    + "module top_b(input logic [1:0] q); mid u_m(.x({2'b0, q})); endmodule\n",
    "overrides_differ": "module leaf #(parameter int W = 1) (input logic [W-1:0] a); endmodule\n"
    "module mid #(parameter int W = 1) (input logic [W-1:0] x); leaf #(W) u_leaf(.a(x)); endmodule\n"
    "module top(input logic [1:0] p, input logic [2:0] q); mid #(2) u_two(.x(p)); mid #(3) u_three(.x(q)); endmodule\n",
    "expression_in_connection": LEAF
    + "module top(input logic [3:0] p, input logic [1:0] q);\n"
    + "  leaf u_cat(.a({q, q}));\n"
    + "  leaf u_op(.a(p & {4{q[0]}}));\n"
    + "endmodule\n",
}


@pytest.mark.parametrize("name", sorted(DESIGNS_WITH_CONNECTIONS))
def test_the_connections_do_not_depend_on_recording_the_expressions(tmp_path: Path, name: str) -> None:
    text = DESIGNS_WITH_CONNECTIONS[name]
    full = _build(tmp_path, text)
    connections_only = _build(tmp_path, text, with_expressions=False)

    assert connections_only._connections == full._connections != {}
    assert connections_only.limited_modules == full.limited_modules
    assert (connections_only.file_count, connections_only.error_count) == (full.file_count, full.error_count)
    assert len(full) > 0
    assert len(connections_only) == 0


def test_the_body_cap_is_reported_without_recording_the_expressions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(width_walker, "_MAX_BODIES_PER_MODULE", 1)
    text = DESIGNS_WITH_CONNECTIONS["overrides_differ"]

    connections_only = _build(tmp_path, text, with_expressions=False)

    assert connections_only.limited_modules == _build(tmp_path, text).limited_modules != set()
