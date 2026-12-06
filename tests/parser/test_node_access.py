"""Unit tests for `parser/node_access.py` (`kind_of` and `SyntaxNodeLike`)."""
from __future__ import annotations

from types import SimpleNamespace

from src.pkg.parser.node_access import SyntaxNodeLike, kind_of
from src.pkg.parser.parse import parse_text


def test_kind_of_reads_pyslang_syntax_node_and_token_kinds() -> None:
    tree = parse_text("module top; endmodule\n")
    root = tree.root

    assert isinstance(root, SyntaxNodeLike)
    assert kind_of(root) == root.kind


def test_kind_of_supports_mocks_and_missing_attributes() -> None:
    mock_node = SimpleNamespace(kind="FakeKind")

    assert isinstance(mock_node, SyntaxNodeLike)
    assert kind_of(mock_node) == "FakeKind"
    assert kind_of(None) is None
    assert kind_of(object()) is None
    assert not isinstance(object(), SyntaxNodeLike)
