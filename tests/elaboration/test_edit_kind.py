"""What an edit to a plain module file changed: its body, its structure (instances, generate, localparams, functions) or its interface."""
from __future__ import annotations

import pyslang as sl
import pytest

from src.pkg.elaboration.combos.interface_profile import EditKind, edit_kind, profile_of

BASE = """module child #(parameter int W = 4)(input logic [W-1:0] a, output logic [W-1:0] y);
  assign y = a;
endmodule
module top #(parameter int N = 8)(input logic [N-1:0] d, output logic [N-1:0] q);
  localparam int M = N;
  logic [N-1:0] t;
  child #(.W(N)) u (.a(d), .y(t));
  assign q = t;
endmodule
"""


def _kind(before: str, after: str) -> EditKind:
    old = profile_of(sl.SyntaxTree.fromText(before).root)
    new = profile_of(sl.SyntaxTree.fromText(after).root)
    return edit_kind(new, old.fingerprint, old.interface)


def test_an_edit_to_a_continuous_assignment_is_a_body_edit() -> None:
    assert _kind(BASE, BASE.replace("assign q = t;", "assign q = ~t;")) is EditKind.BODY


def test_an_edit_to_a_variable_declaration_is_a_body_edit() -> None:
    assert _kind(BASE, BASE.replace("logic [N-1:0] t;", "logic [N:0] t;")) is EditKind.BODY


@pytest.mark.parametrize(
    "old, new",
    [
        ("child #(.W(N)) u", "child #(.W(N+1)) u"),  # a value passed to a child
        ("child #(.W(N)) u (.a(d), .y(t));", "child #(.W(N)) u (.a(d), .y(t));\n  child #(.W(2)) v (.a(d[1:0]), .y());"),  # an instance added
        ("localparam int M = N;", "localparam int M = N + 1;"),  # a localparam
        ("localparam int M = N;", "localparam int M = N;\n  function automatic int f(int x); return x; endfunction"),  # a function
        ("child #(.W(N)) u (.a(d), .y(t));", "if (N > 4) begin : g\n    child #(.W(N)) u (.a(d), .y(t));\n  end"),  # a generate construct
    ],
)
def test_an_edit_to_the_instances_or_items_of_a_body_leaves_the_header(old: str, new: str) -> None:
    assert _kind(BASE, BASE.replace(old, new)) is EditKind.STRUCTURE


@pytest.mark.parametrize(
    "old, new",
    [
        ("parameter int N = 8", "parameter int N = 16"),  # a default
        ("parameter int N = 8", "parameter int N = 8, parameter int K = 1"),  # a parameter
        ("input logic [N-1:0] d", "input logic [N:0] d"),  # a port width
        ("output logic [N-1:0] q", "output logic [N-1:0] q, output logic r"),  # a port
        ("module top", "module top2"),  # the name
    ],
)
def test_an_edit_to_a_header_is_an_interface_edit(old: str, new: str) -> None:
    assert _kind(BASE, BASE.replace(old, new)) is EditKind.INTERFACE


def test_a_non_ansi_port_declaration_is_part_of_the_interface() -> None:
    old = "module m #(parameter int W = 4)(a);\n  input logic [W-1:0] a;\n  logic t;\nendmodule\n"

    assert _kind(old, old.replace("[W-1:0] a;", "[W:0] a;")) is EditKind.INTERFACE
    assert _kind(old, old.replace("logic t;", "logic [1:0] t;")) is EditKind.BODY


def test_a_set_stored_without_the_interface_hash_reads_a_changed_fingerprint_as_an_interface_edit() -> None:
    old = profile_of(sl.SyntaxTree.fromText(BASE).root)
    new = profile_of(sl.SyntaxTree.fromText(BASE.replace("N+1", "N").replace("localparam int M = N;", "localparam int M = 2;")).root)

    assert edit_kind(new, old.fingerprint, None) is EditKind.INTERFACE
    assert edit_kind(profile_of(sl.SyntaxTree.fromText(BASE).root), old.fingerprint, None) is EditKind.BODY
