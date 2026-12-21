"""Every module of `parser/` and `analysis/` opens with a docstring that says what the module is for.

A module's name and docstring state its theme (`AGENTS.md` rule 19), and the file purposes list says what must not go in it. A
module with no docstring has no stated theme, so a function is added to it because it is nearby. A new module is written with its
docstring; an empty `__init__.py` is exempt."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.meta

PKG_ROOT = Path(__file__).resolve().parents[2] / "src" / "pkg"
CHECKED_FOLDERS = ("parser", "analysis")


def modules_without_a_docstring(roots: list[Path], base: Path) -> list[str]:
    missing = []
    for root in roots:
        for path in sorted(root.rglob("*.py")):
            source = path.read_text(encoding="utf-8")
            if path.name == "__init__.py" and not source.strip():
                continue
            if not ast.get_docstring(ast.parse(source)):
                missing.append(path.relative_to(base).as_posix())
    return missing


def test_every_module_of_the_parser_and_the_analysis_opens_with_a_docstring() -> None:
    missing = modules_without_a_docstring([PKG_ROOT / folder for folder in CHECKED_FOLDERS], PKG_ROOT)
    assert not missing, "modules with no docstring (state what the module is for and what does not belong in it): " + ", ".join(missing)


def test_the_check_names_a_module_without_a_docstring_and_passes_the_others(tmp_path: Path) -> None:
    (tmp_path / "bare.py").write_text("import os\n", encoding="utf-8")
    (tmp_path / "described.py").write_text('"""What it is for."""\nimport os\n', encoding="utf-8")
    (tmp_path / "__init__.py").write_text("", encoding="utf-8")
    assert modules_without_a_docstring([tmp_path], tmp_path) == ["bare.py"]
