"""How a port connection or a parameter override is written, as one value instead of four or two kind tests."""
from __future__ import annotations

import json

import pytest

from src.pkg.parser.parse import parse_text
from src.pkg.parser.syntax import node_syntax_children, parameter_override_style, port_connection_style
from src.pkg.parser.traversal.preorder import preorder
from src.pkg.semantic.models import ParameterOverride, PortConnection
from src.pkg.vocabulary.symbols.binding_style import POSITIONAL_STYLES, BindingStyle

DESIGN = """
module sub #(parameter W = 4, parameter D = 2) (input logic a, input logic b, input logic c);
endmodule

module top(input logic x, input logic y, input logic z);
  sub #(.W(8), .D(3)) named (.a(x), .b(y), .c());
  sub #(8, 3) ordered (x, y, z);
  sub wild (.*);
  sub gap (x, , z);
endmodule
"""


def _styles(function) -> list[BindingStyle]:
    tree = parse_text(DESIGN)
    nodes = preorder(tree.root, lambda node: list(node_syntax_children(node)))
    return [style for style in (function(node) for node in nodes) if style is not None]


def test_the_port_connections_of_each_instance_are_sorted_into_their_style() -> None:
    assert _styles(port_connection_style) == [
        BindingStyle.NAMED, BindingStyle.NAMED, BindingStyle.NAMED,
        BindingStyle.ORDERED, BindingStyle.ORDERED, BindingStyle.ORDERED,
        BindingStyle.WILDCARD,
        BindingStyle.ORDERED, BindingStyle.EMPTY, BindingStyle.ORDERED,
    ]


def test_the_parameter_overrides_of_each_instance_are_sorted_into_their_style() -> None:
    assert _styles(parameter_override_style) == [
        BindingStyle.NAMED, BindingStyle.NAMED,
        BindingStyle.ORDERED, BindingStyle.ORDERED,
    ]


def test_a_node_that_is_neither_has_no_style() -> None:
    assert port_connection_style(None) is None
    assert parameter_override_style(None) is None
    assert port_connection_style(object()) is None


def test_the_positional_styles_are_the_ordered_and_the_empty_one() -> None:
    assert POSITIONAL_STYLES == {BindingStyle.ORDERED, BindingStyle.EMPTY}
    assert BindingStyle.NAMED not in POSITIONAL_STYLES and BindingStyle.WILDCARD not in POSITIONAL_STYLES


def test_a_style_equals_the_string_a_stored_record_holds() -> None:
    assert BindingStyle.NAMED == "named" and "wildcard" == BindingStyle.WILDCARD
    assert "ordered" in POSITIONAL_STYLES and "empty" in POSITIONAL_STYLES and "named" not in POSITIONAL_STYLES
    assert {BindingStyle(text) for text in ("named", "ordered", "wildcard", "empty")} == set(BindingStyle)


@pytest.mark.parametrize("model", [PortConnection, ParameterOverride])
def test_a_record_reads_the_stored_string_as_a_style_and_writes_it_back_as_a_string(model: type) -> None:
    record = model.from_dict({"kind": "named"})

    assert record.kind is BindingStyle.NAMED
    written = record.to_dict()
    assert type(written["kind"]) is str and written["kind"] == "named"
    assert json.loads(json.dumps(written))["kind"] == "named"


def test_a_record_with_no_kind_reads_as_the_default_of_its_kind_of_list() -> None:
    assert PortConnection.from_dict({}).kind is BindingStyle.EMPTY
    assert ParameterOverride.from_dict({}).kind is BindingStyle.ORDERED


def test_a_kind_that_is_not_a_style_is_rejected() -> None:
    with pytest.raises(ValueError):
        PortConnection.from_dict({"kind": "mixed"})
