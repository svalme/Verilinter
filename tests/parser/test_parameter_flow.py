"""A name read only in the override of a child parameter is width-affecting only if that child parameter is.

Each case is a design and the parameters of module `m` that can change a width. The pairs differ in one property:
what the child parameter does, whether the child is found, or whether the name is read anywhere else."""
from __future__ import annotations

from pathlib import Path

import pyslang as sl
import pytest

from src.pkg.parser.elaboration import elaborated_widths
from src.pkg.parser.elaboration.elaborated_widths import ElaboratedWidths
from src.pkg.parser.elaboration.parameter_invariance import ParameterFlow, _declared_parameters

LEAF_VECTOR = "module leaf #(parameter int Q = 1) (); logic [Q-1:0] v; endmodule\n"
LEAF_PLAIN = "module leaf #(parameter int Q = 1) (); logic v; endmodule\n"
LEAF_GENERATE = "module leaf #(parameter int Q = 1) (); if (Q > 1) begin : g logic v; end endmodule\n"
LEAF_TYPE = "module leaf #(parameter type Q = logic) (); Q v; endmodule\n"
LEAF_UNTYPED = "module leaf #(parameter Q = 1) (); logic v; endmodule\n"
LEAF_TWO = "module leaf #(parameter int A = 1, parameter int B = 1) (); logic [B-1:0] v; endmodule\n"

# (design, width-affecting parameters of m)
CASES = {
    "flows only to an invariant child parameter, named": (LEAF_PLAIN + "module m #(parameter int P = 1) (); leaf #(.Q(P)) u (); endmodule", frozenset()),
    "flows only to an invariant child parameter, positional": (LEAF_PLAIN + "module m #(parameter int P = 1) (); leaf #(P) u (); endmodule", frozenset()),
    "flows to a child parameter that sizes a vector": (LEAF_VECTOR + "module m #(parameter int P = 1) (); leaf #(.Q(P)) u (); endmodule", frozenset({"P"})),
    "flows to a child parameter that sizes a vector, positional": (LEAF_VECTOR + "module m #(parameter int P = 1) (); leaf #(P) u (); endmodule", frozenset({"P"})),
    "flows to a child parameter read in a generate condition": (LEAF_GENERATE + "module m #(parameter int P = 1) (); leaf #(.Q(P)) u (); endmodule", frozenset({"P"})),
    "flows to a child type parameter": (LEAF_TYPE + "module m #(parameter int P = 1) (); leaf #(.Q(logic [P-1:0])) u (); endmodule", frozenset({"P"})),
    "flows to an untyped child parameter": (LEAF_UNTYPED + "module m #(parameter int P = 1) (); leaf #(.Q(P)) u (); endmodule", frozenset({"P"})),
    "flows to the second positional parameter that sizes a vector": (LEAF_TWO + "module m #(parameter int P = 1) (); leaf #(1, P) u (); endmodule", frozenset({"P"})),
    "flows to the first positional parameter that does not": (LEAF_TWO + "module m #(parameter int P = 1) (); leaf #(P, 1) u (); endmodule", frozenset()),
    "child module not found": ("module m #(parameter int P = 1) (); missing #(.Q(P)) u (); endmodule", frozenset({"P"})),
    "child parameter not declared": (LEAF_PLAIN + "module m #(parameter int P = 1) (); leaf #(.NOPE(P)) u (); endmodule", frozenset({"P"})),
    "positional override past the child's parameters": (LEAF_PLAIN + "module m #(parameter int P = 1) (); leaf #(1, P) u (); endmodule", frozenset({"P"})),
    "also read in a vector width": (LEAF_PLAIN + "module m #(parameter int P = 1) (); logic [P-1:0] w; leaf #(.Q(P)) u (); endmodule", frozenset({"P"})),
    "through a localparam to an invariant child parameter": (LEAF_PLAIN + "module m #(parameter int P = 1) (); localparam int L = P * 2; leaf #(.Q(L)) u (); endmodule", frozenset()),
    "through a localparam to a child parameter that sizes a vector": (LEAF_VECTOR + "module m #(parameter int P = 1) (); localparam int L = P * 2; leaf #(.Q(L)) u (); endmodule", frozenset({"P"})),
    "child parameter read through a hierarchical reference": (LEAF_PLAIN + "module m #(parameter int P = 1) (); leaf #(.Q(P)) u (); logic [u.Q-1:0] w; endmodule", frozenset({"P"})),
    "child parameter read in a hierarchical reference of another module": (LEAF_PLAIN + "module other (); leaf u (); logic [u.Q-1:0] w; endmodule\nmodule m #(parameter int P = 1) (); leaf #(.Q(P)) u (); endmodule", frozenset({"P"})),
    "body parameter of a module with no port list": (LEAF_PLAIN + "module m (); parameter int P = 1; leaf #(.Q(P)) u (); endmodule", frozenset()),
}


def _instance_of(source: str, module: str) -> object:
    """The body of an instance of `module` in a design where a top module `top` instantiates it as `u`."""
    compilation = sl.Compilation()
    compilation.addSyntaxTree(sl.SyntaxTree.fromText(source + f"\nmodule top; {module} u (); endmodule\n"))
    compilation.getAllDiagnostics()
    top = next(inst for inst in compilation.getRoot().topInstances if inst.name == "top")
    return next(member for member in top.body if member.kind == sl.SymbolKind.Instance and member.name == "u"), compilation


@pytest.mark.parametrize("name", sorted(CASES))
def test_a_name_in_an_override_follows_the_child_parameter(name: str) -> None:
    source, expected = CASES[name]
    instance, compilation = _instance_of(source, "m")
    flow = ParameterFlow.from_compilation(compilation, compilation.getRoot())

    assert flow.width_affecting(instance.body.definition, instance.body.parameters) == expected


def test_a_self_instantiating_tree_with_an_invariant_parameter_is_invariant() -> None:
    source = "module tree #(parameter longint P = 1); tree #(P * 2) l (); tree #(P * 2 + 1) r (); endmodule"
    instance, compilation = _instance_of(source, "tree")
    flow = ParameterFlow.from_compilation(compilation, compilation.getRoot())

    assert flow.width_affecting(instance.body.definition, instance.body.parameters) == frozenset()


def test_a_self_instantiating_tree_whose_parameter_sizes_a_vector_keeps_it() -> None:
    source = "module tree #(parameter longint P = 1); logic [P-1:0] v; tree #(P * 2) l (); endmodule"
    instance, compilation = _instance_of(source, "tree")
    flow = ParameterFlow.from_compilation(compilation, compilation.getRoot())

    assert flow.width_affecting(instance.body.definition, instance.body.parameters) == frozenset({"P"})


def test_two_modules_that_pass_a_parameter_back_and_forth_stay_invariant() -> None:
    source = (
        "module a #(parameter int X = 1) (); b #(.Y(X)) u (); endmodule\n"
        "module b #(parameter int Y = 1) (); a #(.X(Y)) u (); endmodule"
    )
    instance, compilation = _instance_of(source, "a")
    flow = ParameterFlow.from_compilation(compilation, compilation.getRoot())

    assert flow.width_affecting(instance.body.definition, instance.body.parameters) == frozenset()


def test_one_definition_entry_keeps_every_override_name() -> None:
    from src.pkg.parser.elaboration.parameter_invariance import find_width_affecting_parameters

    instance, _ = _instance_of(LEAF_PLAIN + "module m #(parameter int P = 1) (); leaf #(.Q(P)) u (); endmodule", "m")

    assert find_width_affecting_parameters(instance.body.definition.syntax, instance.body.parameters) == frozenset({"P"})


@pytest.mark.parametrize(
    "header, body",
    [
        ("#(parameter int A1, A2, localparam int L1 = 1, L2 = 2, parameter type T = logic, int B = 3, C = 4)", ""),
        ("#(parameter int A = 1)", "parameter int BODY = 1; localparam int LB = 2;"),
        ("", "parameter int P1 = 1, P2 = 2; localparam int Q = 3; parameter type T = logic;"),
        ("#()", "parameter int P = 1;"),
        ("#(N = 1)", ""),
        ("#(parameter signed [3:0] S = 1, parameter U = 2)", ""),
    ],
)
def test_the_overridable_parameters_read_from_the_syntax_are_the_ones_slang_reports(header: str, body: str) -> None:
    source = f"module m {header} (); {body} endmodule"
    instance, _ = _instance_of(source, "m")
    syntax_names, _always = _declared_parameters(instance.body.definition.syntax)
    slang_names = [p.name for p in instance.body.parameters if not p.isLocalParam]

    assert list(syntax_names) == slang_names


def test_the_untyped_and_type_parameters_are_the_always_width_ones() -> None:
    syntax = sl.SyntaxTree.fromText(
        "module m #(parameter int A = 1, parameter U = 2, parameter type T = logic, parameter signed [3:0] S = 1) (); endmodule"
    ).root

    names, always = _declared_parameters(syntax)

    assert list(names) == ["A", "U", "T", "S"]
    assert always == frozenset({"U", "T"})


def test_a_binary_tree_whose_parameter_only_feeds_itself_builds_one_body(tmp_path: Path) -> None:
    path = tmp_path / "top.sv"
    path.write_bytes(
        b"module tree #(parameter longint P = 1); tree #(P * 2) l (); tree #(P * 2 + 1) r (); endmodule\n"
        b"module top; tree #(1) u (); endmodule\n"
    )

    record = ElaboratedWidths.build([path])

    assert record.limited_modules == set()


def test_a_tree_whose_parameter_is_a_generate_condition_still_reaches_the_cap(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(elaborated_widths, "_MAX_BODIES_PER_MODULE", 50)
    path = tmp_path / "top.sv"
    path.write_bytes(
        b"module t #(parameter int unsigned N = 1) (); if (N != 0) begin : g t #(.N(N * 2)) l (); t #(.N(N * 2 + 1)) r (); end endmodule\n"
        b"module top; t #(.N(1)) u (); endmodule\n"
    )

    record = ElaboratedWidths.build([path])

    assert {name for name, *_ in record.limited_modules} == {"t"}
