"""Meta-test keeping the Stage 1 evaluation of generate constructs in `analysis/generate/`.

Which values the loops around a node take, which branch of an `if` or `case` generate the default parameters select, and
which indices a loop writes are answered there once, with their caps. A module that read the loop header or the branch
condition itself would repeat that work with caps of its own. Two questions are pinned:

- Who imports `analysis/generate/`: only the listed modules, and only its public names.
- Who asks what kind of generate construct a node is (the predicates below): only the rules that are about one construct, the
  scope handler that names a loop's genvar, and `analysis/generate/`. A change that adds a reader lists it here, or reads the
  question from `analysis/generate/`.

Both lists only shrink: the test fails when a listed module stops using the name, so the entry is removed in the same change.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.meta

SRC_ROOT = Path(__file__).resolve().parents[2] / "src" / "pkg"
PACKAGE = "analysis/generate/"

IMPORTERS_OF_THE_PACKAGE = {
    "analysis/assignments/write_regions.py",  # the part of an array a write touches
    "handlers/hierarchy_instantiation_handler.py",  # an instance in a branch the default parameters switch off, and the arms above it
    "pipeline/arm_collector.py",  # what the default parameters say of each generate arm of a file, kept for the comparison
    "pipeline/workers.py",  # gives the compilation's answer for the arms to the walk of the file
    "resolvers/instance_effects.py",  # the compilation's answer replaces the default parameters' for an instance whose arms it names
    "rules/rule_runner.py",  # the same question for the rules that skip such a branch
}

CONSTRUCT_KIND_PREDICATES = frozenset(
    {
        "is_if_generate_node",
        "is_case_generate_node",
        "is_loop_generate_node",
        "loop_generate_genvar_name",
        "generate_label_redefined",
    }
)

READERS_OF_THE_CONSTRUCT_KIND = {
    "handlers/statements/type_and_generate_scope_handler.py",  # names the genvar of a loop for its scope
    "rules/parameters_and_generate_logic/case_generate_site_collection.py",  # the site of a generate case: the rule is about this construct
    "rules/parameters_and_generate_logic/duplicate_generate_block_label.py",  # a label shared by two constructs
    "rules/parameters_and_generate_logic/no_case_generate.py",  # the rule is about this construct
    "rules/parameters_and_generate_logic/no_generate_for.py",
    "rules/parameters_and_generate_logic/no_if_generate.py",
}


def _modules_outside(*folders: str) -> list[tuple[str, ast.Module]]:
    found = []
    for path in SRC_ROOT.rglob("*.py"):
        rel = path.relative_to(SRC_ROOT).as_posix()
        if not any(rel.startswith(folder) for folder in folders):
            found.append((rel, ast.parse(path.read_text(encoding="utf-8"))))
    return found


def _resolved(rel: str, node: ast.ImportFrom) -> list[str]:
    """The package path of the module an import names, from `src/pkg` (`["analysis", "generate", "loops"]`)."""
    parts = (node.module or "").split(".") if node.module else []
    if node.level:
        here = rel.split("/")[:-1]
        return here[: len(here) - (node.level - 1)] + parts
    return parts[2:] if parts[:2] == ["src", "pkg"] else parts


def _importers() -> dict[str, list[ast.ImportFrom]]:
    found: dict[str, list[ast.ImportFrom]] = {}
    for rel, tree in _modules_outside(PACKAGE):
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and _resolved(rel, node)[:2] == ["analysis", "generate"]:
                found.setdefault(rel, []).append(node)
    return found


def test_only_the_listed_modules_import_the_generate_analysis() -> None:
    found = set(_importers())

    assert not found - IMPORTERS_OF_THE_PACKAGE, (
        f"Modules that import analysis/generate/ and are not listed: {sorted(found - IMPORTERS_OF_THE_PACKAGE)}. "
        "Read the answer from a module that already asks, or list the reader with its reason."
    )
    assert not IMPORTERS_OF_THE_PACKAGE - found, (
        f"Listed modules that no longer import analysis/generate/; remove them: {sorted(IMPORTERS_OF_THE_PACKAGE - found)}"
    )


def test_no_private_name_is_imported_from_the_generate_analysis() -> None:
    private = sorted(
        f"{rel}:{node.lineno} {alias.name}"
        for rel, imports in _importers().items()
        for node in imports
        for alias in node.names
        if alias.name.startswith("_")
    )

    assert not private, f"Private names of analysis/generate/ are imported: {private}"


def _readers_of_the_construct_kind() -> set[str]:
    return {
        rel
        for rel, tree in _modules_outside(PACKAGE, "parser/")
        if any(
            isinstance(node, ast.ImportFrom) and any(alias.name in CONSTRUCT_KIND_PREDICATES for alias in node.names)
            for node in ast.walk(tree)
        )
    }


def test_only_the_listed_modules_ask_what_kind_of_generate_construct_a_node_is() -> None:
    found = _readers_of_the_construct_kind()

    assert not found - READERS_OF_THE_CONSTRUCT_KIND, (
        f"Modules that ask the kind of a generate construct and are not listed: {sorted(found - READERS_OF_THE_CONSTRUCT_KIND)}. "
        "Read the answer from analysis/generate/, or list the reader with its reason."
    )
    assert not READERS_OF_THE_CONSTRUCT_KIND - found, (
        f"Listed modules that no longer ask; remove them: {sorted(READERS_OF_THE_CONSTRUCT_KIND - found)}"
    )
