"""Helpers for the tests of width-check site emission: write files, collect the sites of one file, and read the keys
a compilation of the same files gives its expressions."""
from __future__ import annotations

from pathlib import Path

import pyslang as sl

from src.pkg.analysis.assignments.width_sites import WidthSiteFamily
from src.pkg.analysis.assignments.width_sites import AssignmentWidthSite
from src.pkg.analysis.comparisons.comparison_sites import ComparisonWidthSite
from src.pkg.analysis.case_coverage.case_items import CaseItemsSite
from src.pkg.analysis.indexing.index_sites import IndexWidthSite
from src.pkg.analysis.call_arguments.call_argument_sites import CallArgumentSite
from src.pkg.analysis.port_connections.port_connection_sites import PortConnectionSite
from src.pkg.analysis.shifts.shift_sites import ShiftWidthSite
from src.pkg.analysis.expressions.width_shapes.model import BinaryShape, ConditionalShape, ExprShape, Leaf, UnaryShape
from src.pkg.parser.parse import parse_file
from src.pkg.source_keys.keys import source_key
from src.pkg.pipeline.workers import lint_single_tree


def write(folder: Path, name: str, text: str) -> Path:
    path = folder / name
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def sites_of(path: Path, include_dirs: list[str] | None = None, collect: bool = True) -> list[AssignmentWidthSite]:
    tree = parse_file(path, include_dirs=include_dirs)
    result = lint_single_tree(str(path), tree, site_families={WidthSiteFamily.ASSIGNMENT} if collect else frozenset())
    return [AssignmentWidthSite.from_payload(payload) for payload in result.width_sites]


def comparison_sites_of(path: Path, include_dirs: list[str] | None = None) -> list[ComparisonWidthSite]:
    """The comparison sites of one file (the assignment sites are not collected)."""
    tree = parse_file(path, include_dirs=include_dirs)
    result = lint_single_tree(str(path), tree, site_families={WidthSiteFamily.COMPARISON})
    return [ComparisonWidthSite.from_payload(payload) for payload in result.width_sites]


def leaves_of(shape: ExprShape | None) -> list[Leaf]:
    """Every leaf of a shape, left to right."""
    if shape is None:
        return []
    if isinstance(shape, Leaf):
        return [shape]
    if isinstance(shape, UnaryShape):
        return leaves_of(shape.operand)
    if isinstance(shape, BinaryShape):
        return leaves_of(shape.left) + leaves_of(shape.right)
    if isinstance(shape, ConditionalShape):
        return leaves_of(shape.then) + leaves_of(shape.otherwise)
    return []


def compiled_keys(paths: list[Path], include_dirs: list[str] | None = None) -> set[tuple]:
    """The key of every expression in one compilation of `paths`. The files are parsed again on a source manager of their
    own, so the keys cannot depend on anything the syntax tree of the first stage held."""
    manager = sl.SourceManager()
    for directory in include_dirs or []:
        manager.addUserDirectories(directory)
    compilation = sl.Compilation()
    for path in paths:
        compilation.addSyntaxTree(sl.SyntaxTree.fromFile(str(path), manager))
    keys: set[tuple] = set()

    def visit(node: object) -> None:
        if isinstance(node, sl.Expression):
            key = source_key(manager, node.sourceRange)
            if key is not None:
                keys.add((key.path, (key.start, key.end), key.call_site))

    compilation.getRoot().visit(visit)
    return keys


def leaf_key(leaf: Leaf) -> tuple:
    return (leaf.path, leaf.span, leaf.call_site)


def shift_sites_of(path: Path, include_dirs: list[str] | None = None) -> list[ShiftWidthSite]:
    """The shift sites of one file (the other families are not collected)."""
    tree = parse_file(path, include_dirs=include_dirs)
    result = lint_single_tree(str(path), tree, site_families={WidthSiteFamily.SHIFT})
    return [ShiftWidthSite.from_payload(payload) for payload in result.width_sites]


def case_items_sites_of(path: Path, include_dirs: list[str] | None = None) -> list[CaseItemsSite]:
    """The case items sites of one file (the other families are not collected)."""
    tree = parse_file(path, include_dirs=include_dirs)
    result = lint_single_tree(str(path), tree, site_families={WidthSiteFamily.CASE_ITEMS})
    return [CaseItemsSite.from_payload(payload) for payload in result.width_sites]


def index_sites_of(path: Path, include_dirs: list[str] | None = None) -> list[IndexWidthSite]:
    """The index sites of one file (the other families are not collected)."""
    tree = parse_file(path, include_dirs=include_dirs)
    result = lint_single_tree(str(path), tree, site_families={WidthSiteFamily.INDEX})
    return [IndexWidthSite.from_payload(payload) for payload in result.width_sites]


def call_argument_sites_of(path: Path, include_dirs: list[str] | None = None) -> list[CallArgumentSite]:
    """The call argument sites of one file (the other families are not collected)."""
    tree = parse_file(path, include_dirs=include_dirs)
    result = lint_single_tree(str(path), tree, site_families={WidthSiteFamily.CALL_ARGUMENT})
    return [CallArgumentSite.from_payload(payload) for payload in result.width_sites]


def port_connection_sites_of(path: Path, include_dirs: list[str] | None = None) -> list[PortConnectionSite]:
    """The port connection sites of one file (the other families are not collected)."""
    tree = parse_file(path, include_dirs=include_dirs)
    result = lint_single_tree(str(path), tree, site_families={WidthSiteFamily.PORT_CONNECTION})
    return [PortConnectionSite.from_payload(payload) for payload in result.width_sites]

