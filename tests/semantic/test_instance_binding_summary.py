"""The way one instance writes its whole port list and its whole override list is an enum, stored as the same text."""
from __future__ import annotations

import json

import pytest

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.parse import parse_text
from src.pkg.semantic.models import InstanceRecord
from src.pkg.vocabulary.symbols.binding_style import InstanceConnectionStyle, InstanceOverrideStyle
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker

HEAD = "module sub #(parameter W = 4, parameter D = 2) (input logic a, input logic b); endmodule\n"

CASES = {
    "named ports and named overrides": ("sub #(.W(8)) u (.a(x), .b(y));", InstanceConnectionStyle.NAMED, InstanceOverrideStyle.NAMED),
    "ordered ports and ordered overrides": ("sub #(8, 3) u (x, y);", InstanceConnectionStyle.ORDERED, InstanceOverrideStyle.ORDERED),
    "named and ordered ports are mixed": ("sub u (.a(x), y);", InstanceConnectionStyle.MIXED, InstanceOverrideStyle.NONE),
    "named and ordered overrides are mixed": ("sub #(8, .D(3)) u (.a(x), .b(y));", InstanceConnectionStyle.NAMED, InstanceOverrideStyle.MIXED),
    "a wildcard beside named ports is named": ("sub u (.a(x), .*);", InstanceConnectionStyle.NAMED, InstanceOverrideStyle.NONE),
    "a wildcard alone": ("sub u (.*);", InstanceConnectionStyle.WILDCARD, InstanceOverrideStyle.NONE),
    "no connections and no overrides": ("sub u ();", InstanceConnectionStyle.EMPTY, InstanceOverrideStyle.NONE),
}


def _first_instance(body: str) -> InstanceRecord:
    source = HEAD + f"module top(input logic x, input logic y); {body} endmodule\n"
    tree = parse_text(source)
    symbol_table = SymbolTable()
    Walker(dispatch).walk(tree.root, tree, Context(scope=symbol_table.global_scope), symbol_table)
    return next(i for i in symbol_table.instantiations if i.child_module == "sub")


@pytest.mark.parametrize(("body", "connections", "overrides"), [pytest.param(*v, id=k) for k, v in CASES.items()])
def test_an_instance_records_the_style_of_its_whole_list(body, connections, overrides) -> None:
    instance = _first_instance(body)

    assert instance.connection_style is connections
    assert instance.parameter_override_style is overrides


def test_the_styles_serialize_as_plain_text_and_read_back_as_members() -> None:
    instance = _first_instance("sub #(8, .D(3)) u (.a(x), y);")

    stored = json.loads(json.dumps(instance.to_dict()))
    restored = InstanceRecord.from_dict(stored)

    assert stored["connection_style"] == "mixed" and stored["parameter_override_style"] == "mixed"
    assert restored.connection_style is InstanceConnectionStyle.MIXED
    assert restored.parameter_override_style is InstanceOverrideStyle.MIXED


def test_an_unknown_style_in_stored_data_is_rejected() -> None:
    with pytest.raises(ValueError):
        InstanceRecord.from_dict({"connection_style": "diagonal"})
