"""Every place that can recurse over a hierarchy is on a list, so a new one is added on purpose.

The files that walk slang's elaborated hierarchy (the instance tree of the design under lint), which an
endless recursion in the design makes arbitrarily deep, are listed. A new walk in a file that is not listed
fails here. Add the file to the list below in the same change, bound the walk at slang's instance depth limit,
and cover it with a test that reaches the bound.
The loops of `src/pkg` and the reason each ends are listed in `test_loop_reasons.py`; the recursive functions
are checked in `test_recursion_and_depth_hygiene.py`."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.meta

SRC_PKG_DIR = Path(__file__).resolve().parents[2] / "src" / "pkg"

# Files that walk the elaborated instance hierarchy, by the slang names that start such a walk.
ELABORATED_WALK_MARKERS = ("topInstances", "getRoot(", "SymbolKind.InstanceArray", "SymbolKind.GenerateBlock")
ELABORATED_WALK_FILES = {
    "elaboration/width_walker.py",
    "elaboration/combos/recorder.py",  # visits no hierarchy itself: the width walk calls it for each node it reaches, bounded there
    "elaboration/recursion_check.py",
    "elaboration/constants/generate_conditions.py",  # visits no hierarchy: the recorder hands it one generate block, and it reads that block's own syntax
    "elaboration/generate/arms.py",  # visits no hierarchy: the recorder hands it one generate block, and it reads that block's own syntax
}


def _relative(path: Path) -> str:
    return path.relative_to(SRC_PKG_DIR).as_posix()


def _python_files() -> list[Path]:
    return sorted(SRC_PKG_DIR.rglob("*.py"))


def test_walks_of_the_elaborated_hierarchy_are_on_the_list() -> None:
    found = {
        _relative(path)
        for path in _python_files()
        if any(marker in path.read_text(encoding="utf-8") for marker in ELABORATED_WALK_MARKERS)
    }

    assert found == ELABORATED_WALK_FILES, (
        "The files that walk slang's elaborated hierarchy changed. An endless recursion in the design makes "
        "such a walk arbitrarily deep: bound it at slang's instance depth limit, cover it with an endless-"
        "hierarchy test, then update ELABORATED_WALK_FILES.\n"
        f"  found but not listed: {sorted(found - ELABORATED_WALK_FILES)}\n"
        f"  listed but not found: {sorted(ELABORATED_WALK_FILES - found)}"
    )


def test_the_connection_walk_stops_at_the_instance_depth_limit() -> None:
    source = (SRC_PKG_DIR / "elaboration" / "width_walker.py").read_text(encoding="utf-8")

    assert "_MAX_INSTANCE_DEPTH = sl.CompilationOptions().maxInstanceDepth" in source
    assert "depth >= _MAX_INSTANCE_DEPTH" in source
