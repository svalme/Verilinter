"""Meta-test keeping the declared width and bound fields of a symbol out of the rules.

`Symbol.bit_width`, `whole_width`, `msb`, `lsb`, `packed_dimension_widths`, `unpacked_dimension_widths` and
`member_widths` are the values a declaration gives at the default parameters. They are not the compiler's values for an
instance: the same construct accepts a parameter, a localparam or a typedef where a test writes literal bounds. A rule or a
site collector that reads them judges, or decides whether to judge, on the default design. The width, sign and bound rules
ask the elaborated design of each instance instead (Stage 2), and a site collector never gates on a declared width.

Only the modules below read these fields under `rules/` and `resolvers/`:

- `REGISTERED_EXEMPTIONS` are Stage 1 structural analyses that hold an entry in the Valid Exemptions table of Area A of the
  principles compliance register, with a cause and a guardrail.
- `TO_BE_MIGRATED` are modules that still read a declared width and are open items of the register. The set only shrinks:
  the test fails when a listed module stops reading the fields, so the entry is removed in the same change.

A new reader is not added to either set to make a change pass: the rule moves to Stage 2, or a register entry is made first.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.meta

SRC_ROOT = Path(__file__).resolve().parents[2] / "src" / "pkg"
SCANNED_FOLDERS = ("rules", "resolvers")

DECLARED_WIDTH_FIELDS = frozenset(
    {
        "bit_width",
        "whole_width",
        "msb",
        "lsb",
        "packed_dimension_widths",
        "unpacked_dimension_widths",
        "member_widths",
    }
)

REGISTERED_EXEMPTIONS = {
    # the declared bounds of a plain one-dimensional vector, to list the bits no write reaches (partial drive)
    "resolvers/partial_drive.py",
}

TO_BE_MIGRATED = {
    # uses the declared width only as a guard before the site is judged against the elaborated design
    "rules/arrays_and_indexing/select_site_collection.py",
    # compares the declared width of the state register with the number of state values
    "rules/fsms/one_hot_encoding_violation.py",
}

_ATTRIBUTE_CALLS = {"getattr", "hasattr", "setattr"}


def _reads_declared_width(path: Path) -> bool:
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Attribute) and node.attr in DECLARED_WIDTH_FIELDS:
            return True
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in _ATTRIBUTE_CALLS
            and len(node.args) >= 2
            and isinstance(node.args[1], ast.Constant)
            and node.args[1].value in DECLARED_WIDTH_FIELDS
        ):
            return True
    return False


def _readers() -> set[str]:
    return {
        path.relative_to(SRC_ROOT).as_posix()
        for folder in SCANNED_FOLDERS
        for path in (SRC_ROOT / folder).rglob("*.py")
        if _reads_declared_width(path)
    }


def test_only_the_listed_modules_read_a_declared_width() -> None:
    unlisted = _readers() - REGISTERED_EXEMPTIONS - TO_BE_MIGRATED
    assert not unlisted, (
        "a declared width is a value at the default parameters; a rule judges widths on the elaborated design of each "
        "instance, and a site collector does not gate on a declared width:\n" + "\n".join(sorted(unlisted))
    )


def test_every_listed_module_still_reads_a_declared_width() -> None:
    stale = (REGISTERED_EXEMPTIONS | TO_BE_MIGRATED) - _readers()
    assert not stale, "Remove from the list, the module no longer reads a declared width:\n" + "\n".join(sorted(stale))


def test_an_exemption_is_not_also_listed_for_migration() -> None:
    assert not REGISTERED_EXEMPTIONS & TO_BE_MIGRATED
