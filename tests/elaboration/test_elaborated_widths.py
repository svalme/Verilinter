from __future__ import annotations

from pathlib import Path

from src.pkg.elaboration import width_walker
from src.pkg.elaboration.elaborated_widths import ElaboratedWidths
from src.pkg.elaboration.limit_diagnostics import limit_diagnostics
from src.pkg.elaboration.width_walker import build_elaborated_widths
from src.pkg.engine import analyze
from tests.support.termination import terminates_within


def _build(tmp_path: Path, text: str) -> tuple[ElaboratedWidths, Path, str]:
    path = tmp_path / "top.sv"
    path.write_bytes(text.encode("utf-8"))
    return build_elaborated_widths([path]), path, text


def _width_of(record: ElaboratedWidths, path: Path, text: str, snippet: str, occurrence: int = 0) -> int | None:
    start = -1
    for _ in range(occurrence + 1):
        start = text.index(snippet, start + 1)
    found = record.widths_at(path, start, start + len(snippet))
    return None if found is None else found.width


STRUCTS = """
module child(input logic i);
endmodule
module top;
  typedef struct packed { logic SR; logic X; } perms_t;
  typedef struct packed { perms_t perms; logic [3:0] a; } cap_t;
  cap_t c;
  child u1(.i(c.perms.SR));
  child u2(.i(c.a[0]));
endmodule
"""


def test_member_of_a_struct_typed_member_has_its_declared_width(tmp_path: Path) -> None:
    record, path, text = _build(tmp_path, STRUCTS)

    assert _width_of(record, path, text, "c.perms.SR") == 1


def test_member_followed_by_a_select_has_its_selected_width(tmp_path: Path) -> None:
    record, path, text = _build(tmp_path, STRUCTS)

    assert _width_of(record, path, text, "c.a[0]") == 1


def test_whole_packed_member_keeps_its_full_width(tmp_path: Path) -> None:
    record, path, text = _build(tmp_path, STRUCTS.replace("c.a[0]", "c.a"))

    assert _width_of(record, path, text.replace("c.a[0]", "c.a"), "c.a") == 4


def test_call_to_a_function_has_its_declared_return_width(tmp_path: Path) -> None:
    record, path, text = _build(
        tmp_path,
        """
        module child(input logic [7:0] i);
        endmodule
        module top;
          function automatic logic [7:0] f(logic [7:0] x); return x; endfunction
          logic [7:0] a;
          child u1(.i(f(a)));
        endmodule
        """,
    )

    assert _width_of(record, path, text, "f(a)") == 8


def test_operand_under_an_implicit_conversion_keeps_its_own_width(tmp_path: Path) -> None:
    record, path, text = _build(
        tmp_path,
        """
        module top;
          logic [7:0] a; logic [3:0] b; wire [7:0] w = a + b;
        endmodule
        """,
    )

    assert _width_of(record, path, text, "b;") is None
    assert _width_of(record, path, text, "b", occurrence=1) == 4


def test_type_parameter_width_is_known_per_instance_and_disagrees_across_instances(tmp_path: Path) -> None:
    record, path, text = _build(
        tmp_path,
        """
        module leaf #(parameter type T = logic [3:0]) (input T d, output logic o);
          assign o = ^d;
        endmodule
        module top(input logic [3:0] a, input logic [7:0] b, output logic x, output logic y);
          leaf #(.T(logic [3:0])) u0(.d(a), .o(x));
          leaf #(.T(logic [7:0])) u1(.d(b), .o(y));
        endmodule
        """,
    )

    start = text.index("^d") + 1
    found = record.widths_at(path, start, start + 1)

    assert found is not None
    assert found.widths == frozenset({4, 8})
    assert found.width is None


def test_unknown_span_has_no_entry(tmp_path: Path) -> None:
    record, path, _text = _build(tmp_path, STRUCTS)

    assert record.widths_at(path, 0, 3) is None


def test_expression_from_a_macro_is_not_recorded(tmp_path: Path) -> None:
    record, path, text = _build(
        tmp_path,
        """
        `define SEL c.a
        module top;
          typedef struct packed { logic [3:0] a; } cap_t;
          cap_t c; logic [3:0] q;
          assign q = `SEL;
        endmodule
        """,
    )

    assert _width_of(record, path, text, "`SEL;") is None


CONNECTIONS = """
module child #(parameter int W = 4) (input logic [W-1:0] a, output logic [1:0] z);
endmodule
module top;
  logic [7:0] q; logic [3:0] p; logic [1:0] r;
  child #(.W(8)) u_wide(.a(q), .z(r));
  child u_default(.a(p), .z());
  for (genvar i = 0; i < 2; i++) begin : g
    child u_arr[1:0](.a(p), .z());
  end
  if (0) begin : g_off
    child u_off(.a(p), .z());
  end
endmodule
"""


def test_connection_widths_use_the_overrides_of_the_instance(tmp_path: Path) -> None:
    record, _path, _text = _build(tmp_path, CONNECTIONS)

    assert record.connection_widths("top", "u_wide", "a") == frozenset({(8, 8)})
    assert record.connection_widths("top", "u_default", "a") == frozenset({(4, 4)})


def test_open_port_has_no_expression_width(tmp_path: Path) -> None:
    record, _path, _text = _build(tmp_path, CONNECTIONS)

    assert record.connection_widths("top", "u_default", "z") == frozenset({(2, None)})


def test_instance_array_in_a_generate_loop_is_found_by_the_array_name(tmp_path: Path) -> None:
    record, _path, _text = _build(tmp_path, CONNECTIONS)

    assert record.connection_widths("top", "u_arr", "a") == frozenset({(4, 4)})


def test_two_instantiations_of_one_parent_with_different_overrides_keep_both_pairs(tmp_path: Path) -> None:
    record, _path, _text = _build(
        tmp_path,
        """
        module child #(parameter int W = 4) (input logic [W-1:0] a);
        endmodule
        module mid #(parameter int N = 4) (input logic [N-1:0] x);
          child #(.W(N)) u_c(.a(x));
        endmodule
        module top(input logic [3:0] p, input logic [7:0] q);
          mid #(.N(4)) u_m4(.x(p));
          mid #(.N(8)) u_m8(.x(q));
        endmodule
        """,
    )

    assert record.connection_widths("mid", "u_c", "a") == frozenset({(4, 4), (8, 8)})


def test_instance_in_a_switched_off_branch_has_no_connection_widths(tmp_path: Path) -> None:
    record, _path, _text = _build(tmp_path, CONNECTIONS)

    assert record.connection_widths("top", "u_off", "a") == frozenset()


def test_unknown_names_give_no_connection_widths(tmp_path: Path) -> None:
    record, _path, _text = _build(tmp_path, CONNECTIONS)

    assert record.connection_widths("top", "u_none", "a") == frozenset()
    assert record.connection_widths(None, "u_wide", "a") == frozenset()


def test_connection_expression_width_is_the_written_expression_not_the_port_type(tmp_path: Path) -> None:
    record, _path, _text = _build(
        tmp_path,
        """
        module child(input logic [7:0] a, output logic [7:0] o);
        endmodule
        module top(input logic [3:0] x, output logic [3:0] y);
          child u_c(.a(x), .o(y));
        endmodule
        """,
    )

    assert record.connection_widths("top", "u_c", "a") == frozenset({(8, 4)})
    assert record.connection_widths("top", "u_c", "o") == frozenset({(8, 4)})



def test_operator_expression_has_no_width_of_its_own_in_the_connection_pair(tmp_path: Path) -> None:
    """Slang types `p | q` and `s ? p : q` at the port's 5 bits, which says nothing of their own 4 bits."""
    record, _path, _text = _build(
        tmp_path,
        """
        module child(input logic [4:0] a, input logic [4:0] b, input logic [4:0] c);
        endmodule
        module top(input logic [3:0] p, input logic [3:0] q, input logic s);
          child u_c(.a(s ? p : q), .b(p | q), .c(p));
        endmodule
        """,
    )

    assert record.connection_widths("top", "u_c", "a") == frozenset({(5, None)})
    assert record.connection_widths("top", "u_c", "b") == frozenset({(5, None)})
    assert record.connection_widths("top", "u_c", "c") == frozenset({(5, 4)})


def test_endless_hierarchy_under_a_top_builds_a_record_in_bounded_time(tmp_path: Path) -> None:
    # `N / 2` stays 0, so the instance chain never reaches the leaf; slang stops it at its instance depth limit
    with terminates_within(budget_s=20):
        record, _, _ = _build(
            tmp_path,
            """
            module tree #(parameter int N = 4);
              if (N == 1) begin : g_leaf
              end else begin : g_split
                tree #(N / 2) u_half ();
              end
            endmodule
            module top;
              tree #(0) u_zero ();
            endmodule
            """,
        )

    assert record.error_count >= 1


def test_tree_that_instantiates_itself_twice_per_level_builds_a_record_in_bounded_time(tmp_path: Path) -> None:
    # the instance count doubles on every level below slang's depth limit; one body per module and parameters is walked
    with terminates_within(budget_s=20):
        record, _, _ = _build(
            tmp_path,
            """
            module tree;
              tree u_left ();
              tree u_right ();
            endmodule
            module top;
              tree u_root ();
            endmodule
            """,
        )

    assert record.error_count >= 1


def test_tree_whose_parameters_differ_on_every_path_stops_at_the_body_cap(tmp_path: Path, monkeypatch) -> None:
    # the parameter is read in a generate condition, so it decides which expressions exist and every instance has its
    # own body: only the cap ends the walk; a small cap proves the same mechanism as the production one without
    # walking thousands of bodies
    monkeypatch.setattr(width_walker, "_MAX_BODIES_PER_MODULE", 200)
    record, path, _ = _build(
        tmp_path,
        """
            module tree #(parameter longint P = 1);
              if (P != 0) begin : g
                tree #(P * 2) u_left ();
                tree #(P * 2 + 1) u_right ();
              end
            endmodule
            module top;
              tree #(1) u_root ();
            endmodule
        """,
    )

    assert record.error_count >= 1
    assert {name for name, *_ in record.limited_modules} == {"tree"}
    assert "more than 200 distinct parameter assignments" in limit_diagnostics(record, path)[0]["message"]


def test_module_past_the_body_cap_is_reported_once_through_the_pipeline(tmp_path: Path, monkeypatch) -> None:
    # the same tree as the full-size stress case, with a small cap so the whole run is quick
    monkeypatch.setattr(width_walker, "_MAX_BODIES_PER_MODULE", 200)
    code = """
    module top (output logic y);
      t #(.N(1)) u (.y(y));
    endmodule
    module t #(parameter int unsigned N = 1) (output logic y);
      if (N != 0) begin : g
        t #(.N(N * 2)) l (.y(y));
        t #(.N(N * 2 + 1)) r (.y(y));
      end
      assign y = 1'b0;
    endmodule
    """
    path = tmp_path / "tree.sv"
    path.write_bytes(code.encode("utf-8"))
    result = analyze([path], jobs=1, use_cache=False)

    limits = [d for d in result.diagnostics if d["code"] == "ELABORATION_LIMIT"]
    assert len(limits) == 1
    assert "'t'" in limits[0]["message"]
    assert "more than 200 distinct" in limits[0]["message"]


def test_the_body_cap_of_a_module_is_ten_thousand() -> None:
    assert width_walker._MAX_BODIES_PER_MODULE == 10_000


def test_instances_of_one_body_each_keep_their_connection_widths(tmp_path: Path) -> None:
    # the second instance of a module with the same parameters is not walked again, but its connections are recorded
    record, _path, _text = _build(
        tmp_path,
        """
        module leaf #(parameter int W = 4) (input logic [W-1:0] a);
        endmodule
        module top(input logic [3:0] p, input logic [1:0] q);
          leaf #(4) u_first(.a(p));
          leaf #(4) u_second(.a(q));
        endmodule
        """,
    )

    assert record.connection_widths("top", "u_first", "a") == frozenset({(4, 4)})
    assert record.connection_widths("top", "u_second", "a") == frozenset({(4, 2)})


def test_instances_with_differing_metadata_parameters_collapse_to_one_body_walk(tmp_path: Path) -> None:
    # 500 instances with unique IDs all share identical expression widths, so the body is walked once
    with terminates_within(budget_s=5):
        record, path, text = _build(
            tmp_path,
            """
            module leaf #(parameter int ID = 0) (output logic [7:0] y);
              assign y = 8'hA5;
            endmodule
            module top;
              for (genvar i = 0; i < 500; i++) begin : g
                leaf #(i) u_leaf (.y());
              end
            endmodule
            """,
        )

    assert _width_of(record, path, text, "8'hA5") == 8


def test_finite_tree_records_the_widths_of_its_deepest_module(tmp_path: Path) -> None:
    record, path, text = _build(
        tmp_path,
        """
        module node #(parameter int D = 3) (input logic [3:0] i);
          if (D > 0) begin : g_kids
            node #(D - 1) u_l (.i(i));
            node #(D - 1) u_r (.i(i));
          end else begin : g_leaf
            logic [7:0] leaf_value;
            assign leaf_value = {i, i};
          end
        endmodule
        module top(input logic [3:0] i);
          node #(3) u_root (.i(i));
        endmodule
        """,
    )

    assert _width_of(record, path, text, "{i, i}") == 8


def test_an_interface_port_connection_does_not_stop_the_width_record(tmp_path: Path) -> None:
    text = (
        "interface ifc; logic a; endinterface\n"
        "module child(ifc p, input logic [3:0] d, output logic q); assign q = p.a ^ d[0]; endmodule\n"
        "module top(input logic [3:0] wide, output logic q);\n"
        "  ifc i();\n"
        "  child u(.p(i), .d(wide), .q(q));\n"
        "endmodule\n"
    )

    record, path, source = _build(tmp_path, text)

    assert _width_of(record, path, source, "wide", occurrence=1) == 4
