"""Stage 1 emission of port connection sites: which connections give a site, and what a site holds."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.analysis.expressions.width_shapes.model import BinaryShape, Leaf
from src.pkg.analysis.port_connections.port_connection_sites import PortConnectionSite
from src.pkg.vocabulary.symbols.binding_style import BindingStyle
from tests.support.width_site_helpers import port_connection_sites_of, write

CHILD = "module child(input logic [3:0] a, input logic [3:0] b, output logic [3:0] y);\nendmodule\n"


def _sites(tmp_path: Path, instance: str) -> list[PortConnectionSite]:
    text = f"{CHILD}module top(input logic [3:0] p, input logic [3:0] q, output logic [3:0] r);\n  {instance}\nendmodule\n"
    return port_connection_sites_of(write(tmp_path, "p.sv", text))


def test_a_named_connection_gives_one_site_with_the_shape_of_its_expression(tmp_path: Path) -> None:
    sites = _sites(tmp_path, "child u (.a(p), .b(q), .y(r));")
    assert [(site.port_name, site.style, site.is_shorthand, site.expr_text) for site in sites] == [
        ("a", BindingStyle.NAMED, False, "p"),
        ("b", BindingStyle.NAMED, False, "q"),
        ("y", BindingStyle.NAMED, False, "r"),
    ]
    assert all(isinstance(site.expr, Leaf) and site.instance_name == "u" and site.child_name == "child" for site in sites)


def test_a_shorthand_connection_is_the_name_of_its_port(tmp_path: Path) -> None:
    (site,) = [site for site in _sites(tmp_path, "child u (.p, .b(q), .y(r));") if site.is_shorthand]
    assert (site.port_name, site.expr_text) == ("p", "p")
    assert isinstance(site.expr, Leaf) and site.expr.is_name


def test_an_ordered_connection_has_the_position_of_its_port_and_blank_positions_count(tmp_path: Path) -> None:
    sites = _sites(tmp_path, "child u (p, , r);")
    assert [(site.port_name, site.port_index, site.style) for site in sites] == [(None, 0, BindingStyle.ORDERED), (None, 2, BindingStyle.ORDERED)]


def test_a_connection_left_open_has_no_site(tmp_path: Path) -> None:
    sites = _sites(tmp_path, "child u (.a(p), .b(), .y(r));")
    assert [site.port_name for site in sites] == ["a", "y"]


def test_an_expression_keeps_its_shape(tmp_path: Path) -> None:
    (site,) = [site for site in _sites(tmp_path, "child u (.a(p + q), .b(q), .y(r));") if site.port_name == "a"]
    assert isinstance(site.expr, BinaryShape) and site.expr_text == "p + q"


def test_a_select_is_one_leaf_that_covers_its_whole_text_and_is_not_a_name(tmp_path: Path) -> None:
    (site,) = [site for site in _sites(tmp_path, "child u (.a(p[1:0]), .b(q), .y(r));") if site.port_name == "a"]
    assert isinstance(site.expr, Leaf) and not site.expr.is_name
    assert site.expr_text == "p[1:0]"


def test_a_wildcard_is_one_site_of_the_instance_and_lists_the_ports_written_by_name(tmp_path: Path) -> None:
    sites = _sites(tmp_path, "child u (.a(p), .b(), .*);")
    wildcard = [site for site in sites if site.style is BindingStyle.WILDCARD]
    assert len(wildcard) == 1
    assert wildcard[0].explicit_ports == ("a", "b") and wildcard[0].expr is None and wildcard[0].port_name is None
    named = [site for site in sites if site.style is BindingStyle.NAMED]
    assert [site.port_name for site in named] == ["a"]
    assert wildcard[0].position.line < named[0].position.line or wildcard[0].position.offset <= named[0].position.offset


def test_each_instance_of_one_instantiation_has_its_own_sites(tmp_path: Path) -> None:
    sites = _sites(tmp_path, "child u0 (.a(p), .b(q), .y(r)), u1 (.a(q), .b(p), .y(r));")
    assert sorted({site.instance_name for site in sites}) == ["u0", "u1"]
    assert len(sites) == 6


def test_a_site_survives_its_stored_form(tmp_path: Path) -> None:
    for site in _sites(tmp_path, "child u (.a(p + q), .b, .*);"):
        assert PortConnectionSite.from_payload(site.to_payload()) == site


def test_a_payload_of_another_family_is_refused(tmp_path: Path) -> None:
    (site, *_rest) = _sites(tmp_path, "child u (.a(p), .b(q), .y(r));")
    payload = {**site.to_payload(), "family": "assignment"}
    with pytest.raises(ValueError):
        PortConnectionSite.from_payload(payload)
