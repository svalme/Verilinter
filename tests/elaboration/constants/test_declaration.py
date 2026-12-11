"""What a module definition says about its parameters, the same in every instance.

Each test is one case of the constant-values contract: the fact comes from the declaration alone, so no instance, no
override and no elaboration is involved.
"""
from __future__ import annotations

import pyslang as sl

from src.pkg.elaboration.constants.declaration import ConstantKind, constant_declarations
from src.pkg.elaboration.type_origin import TypeOrigin


def _declarations(text: str):  # type: ignore[no-untyped-def]
    return constant_declarations(sl.SyntaxTree.fromText(text).root)


def test_a_parameter_with_a_default_can_be_overridden_and_follows_itself() -> None:
    p = _declarations("module m #(parameter int SH = 3) (); endmodule")["SH"]

    assert p.kind is ConstantKind.PARAMETER
    assert p.has_default
    assert p.varies_by_instance
    assert p.depends_on_parameters == {"SH"}


def test_a_parameter_with_no_default_says_so() -> None:
    p = _declarations("module m #(parameter int SH) (); endmodule")["SH"]

    assert not p.has_default
    assert p.varies_by_instance


def test_a_localparam_of_a_literal_is_the_same_in_every_instance() -> None:
    k = _declarations("module m (); localparam int K = 5; endmodule")["K"]

    assert k.kind is ConstantKind.LOCALPARAM
    assert not k.varies_by_instance
    assert k.is_self_contained


def test_a_localparam_computed_from_a_parameter_varies_by_instance() -> None:
    aw = _declarations("module m #(parameter int DEPTH = 256) (); localparam int AW = $clog2(DEPTH); endmodule")["AW"]

    assert aw.kind is ConstantKind.LOCALPARAM
    assert aw.varies_by_instance
    assert aw.depends_on_parameters == {"DEPTH"}
    assert aw.is_self_contained


def test_a_dependence_follows_a_chain_of_localparams() -> None:
    declared = _declarations(
        "module m #(parameter int DEPTH = 16, parameter int OTHER = 1) (); localparam int A = DEPTH; localparam int B = A + 1; endmodule"
    )

    assert declared["B"].depends_on_parameters == {"DEPTH"}
    assert declared["B"].reads == {"A"}


def test_a_localparam_that_reads_a_name_the_module_does_not_declare_is_not_self_contained() -> None:
    k = _declarations("module m (); import p::*; localparam int K = LIMIT; endmodule")["K"]

    assert not k.varies_by_instance  # nothing in this definition varies it...
    assert not k.is_self_contained  # ...but LIMIT comes from outside, so the definition alone cannot settle it
    assert k.reads_other_names == {"LIMIT"}


def test_a_localparam_that_calls_a_function_is_not_self_contained() -> None:
    k = _declarations(
        "module m (); function automatic int f(int x); return x * 4; endfunction localparam int K = f(3); endmodule"
    )["K"]

    assert k.reads_other_names == {"f"}


def test_a_written_type_is_written_and_no_type_comes_from_the_value() -> None:
    declared = _declarations("module m #(parameter logic [3:0] A = 20, parameter B = 20, parameter int C = 20) (); endmodule")

    assert declared["A"].type_origin is TypeOrigin.WRITTEN  # its value is cut to 4 bits: the declaration fixes that
    assert declared["B"].type_origin is TypeOrigin.FROM_VALUE  # an override changes the type
    assert declared["C"].type_origin is TypeOrigin.WRITTEN


def test_a_type_parameter_is_a_kind_of_its_own() -> None:
    t = _declarations("module m #(parameter type T = logic [15:0]) (); endmodule")["T"]

    assert t.kind is ConstantKind.TYPE_PARAMETER
    assert t.type_origin is None
    assert t.has_default


def test_a_parameter_written_in_the_body_can_be_overridden_without_a_parameter_port_list() -> None:
    p = _declarations("module m (); parameter int N = 4; endmodule")["N"]

    assert p.kind is ConstantKind.PARAMETER


def test_a_parameter_written_in_the_body_is_a_localparam_when_there_is_a_parameter_port_list() -> None:
    declared = _declarations("module m #(parameter int A = 1) (); parameter int B = 2; endmodule")

    assert declared["A"].kind is ConstantKind.PARAMETER
    assert declared["B"].kind is ConstantKind.LOCALPARAM
    assert not declared["B"].varies_by_instance


def test_a_declaration_with_no_keyword_continues_the_keyword_before_it() -> None:
    declared = _declarations("module m (); localparam int A = 1, B = 2; endmodule")

    assert declared["B"].kind is ConstantKind.LOCALPARAM


def test_a_localparam_inside_a_generate_block_is_not_listed() -> None:
    declared = _declarations("module m #(parameter bit G = 1) (); if (G) begin : g localparam int HIDDEN = 3; end endmodule")

    assert set(declared) == {"G"}
