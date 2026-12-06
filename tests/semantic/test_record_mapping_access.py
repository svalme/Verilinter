"""The instance records read like a mapping over their stored fields.

`InstanceRecord`, `ParameterOverride` and `PortConnection` accept `record["name"]`, `record.get("name")`, `"name" in
record` and iteration, for the fields listed in `_FIELDS` only. A field that is not listed (`scope`, `expr_node`,
`connection_records`) is not part of the mapping. `get` gives the default for an unknown key and for a stored `None`
when a default is passed.
"""
from __future__ import annotations

from collections.abc import Mapping

import pytest

from src.pkg.semantic.models.instance_record import InstanceRecord
from src.pkg.semantic.models.parameter_override import ParameterOverride
from src.pkg.semantic.models.port_connection import PortConnection
from src.pkg.vocabulary.symbols.binding_style import BindingStyle

RECORDS = {
    "instance": lambda: InstanceRecord(child_module="leaf", instance_name="u0", scope=object()),
    "override": lambda: ParameterOverride(kind=BindingStyle.NAMED, param_name="WIDTH", expr_value=8),
    "connection": lambda: PortConnection(kind=BindingStyle.NAMED, port_name="clk", expr_node=object()),
}
STORED_NONE = {"instance": "parent_module", "override": "expr_text", "connection": "expr_width"}
NOT_LISTED = {"instance": "scope", "override": "no_such_field", "connection": "expr_node"}


@pytest.fixture(params=RECORDS)
def name(request: pytest.FixtureRequest) -> str:
    return request.param


def test_a_record_is_a_mapping_over_its_listed_fields(name: str) -> None:
    record = RECORDS[name]()

    assert isinstance(record, Mapping)
    assert list(record) == list(type(record)._FIELDS)
    assert len(record) == len(type(record)._FIELDS)
    assert list(dict(record)) == list(type(record)._FIELDS)


def test_a_listed_field_is_read_by_key_and_by_get(name: str) -> None:
    record = RECORDS[name]()
    field = type(record)._FIELDS[0]

    assert record[field] == getattr(record, field)
    assert record.get(field) == getattr(record, field)
    assert field in record


def test_a_key_that_is_not_listed_is_missing(name: str) -> None:
    record = RECORDS[name]()
    key = NOT_LISTED[name]

    assert key not in record
    assert record.get(key) is None
    assert record.get(key, "fallback") == "fallback"
    with pytest.raises(KeyError):
        record[key]


def test_a_stored_none_gives_the_default_only_when_one_is_passed(name: str) -> None:
    record = RECORDS[name]()
    field = STORED_NONE[name]

    assert record[field] is None
    assert field in record
    assert record.get(field) is None
    assert record.get(field, "fallback") == "fallback"


def test_a_stored_value_is_not_replaced_by_the_default() -> None:
    record = RECORDS["override"]()

    assert record.get("expr_value", 0) == 8
    assert record.get("param_name", "other") == "WIDTH"


def test_a_value_that_is_falsy_but_not_none_is_kept() -> None:
    record = PortConnection(kind=BindingStyle.NAMED, expr_width=0, is_shorthand=False)

    assert record.get("expr_width", 5) == 0
    assert record.get("is_shorthand", True) is False


def test_a_key_that_is_not_text_is_not_contained(name: str) -> None:
    record = RECORDS[name]()

    assert 5 not in record
    assert None not in record
