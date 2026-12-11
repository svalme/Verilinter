"""The width record of one file, for the tests of the resolvers that read a record.

A run builds no such record: the resolvers get none and the estimator answers. A test that wants the record built the way
slang gives it, to check what a resolver does with one, builds it here: one file compiled alone, the widths of its own
expressions only."""
from __future__ import annotations

from pathlib import Path

import pyslang as sl

from src.pkg.elaboration.elaborated_widths import ElaboratedWidths
from src.pkg.elaboration.width_walker import _options_bag, build_from_trees


def file_width_record(path: str | Path) -> ElaboratedWidths:
    """Compile `path` alone and record the width of every expression in it."""
    manager = sl.SourceManager()
    bag = _options_bag(None)
    tree = sl.SyntaxTree.fromFile(str(path), manager, options=bag)
    return build_from_trees([tree], bag, with_connections=False, only_path=path)
