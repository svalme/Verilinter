"""What the lowest level may hold.

`vocabulary/` holds the value types that several levels name, and imports nothing else of the package, so any module may
import from it and no import can point the wrong way. A module there defines only enums, frozen records, named tuples,
`TypedDict`s and constants. It has no function (a property or a dunder method of a type is allowed) and no import from the
package, at runtime or under `TYPE_CHECKING`. A type with `@classmethod` constructors or other behavior stays with the
behavior; it is not admitted.

The layering test checks that the folder stays a leaf at runtime; this test also covers the imports written for annotations
and the kinds of definition."""
from __future__ import annotations

import ast
from pathlib import Path

VOCABULARY = Path(__file__).resolve().parents[2] / "src" / "pkg" / "vocabulary"
MODULES = sorted(path for path in VOCABULARY.rglob("*.py") if "__pycache__" not in path.parts)

# Base classes of a type that is a plain value: an enum, a named tuple, a typed dict.
VALUE_BASES = {"Enum", "StrEnum", "IntEnum", "Flag", "IntFlag", "NamedTuple", "TypedDict"}
ALLOWED_DECORATORS = {"property", "cached_property", "dataclass", "unique", "staticmethod"}


def _imports_of_the_package(tree: ast.Module, path: Path) -> list[str]:
    """Every import in `tree` (anywhere in it, annotations included) that names a module of this package."""
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level > 0:
                own_package = len(path.relative_to(VOCABULARY.parent).parts) - 1  # folders between src/pkg and the file
                if node.level > own_package:
                    found.append(f"line {node.lineno}: reaches above vocabulary/ with {'.' * node.level}{node.module or ''}")
                elif node.level == own_package and node.module is None:
                    found.append(f"line {node.lineno}: imports from the folder itself without naming a module")
            elif (node.module or "").split(".")[:2] == ["src", "pkg"]:
                found.append(f"line {node.lineno}: {node.module}")
        elif isinstance(node, ast.Import):
            found.extend(f"line {node.lineno}: {alias.name}" for alias in node.names if alias.name.split(".")[:2] == ["src", "pkg"])
    return found


def _base_names(node: ast.ClassDef) -> set[str]:
    names = set()
    for base in node.bases:
        names.add(base.id if isinstance(base, ast.Name) else base.attr if isinstance(base, ast.Attribute) else "")
    return names


def _decorator_names(node: ast.ClassDef | ast.FunctionDef) -> set[str]:
    names = set()
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        names.add(target.id if isinstance(target, ast.Name) else target.attr if isinstance(target, ast.Attribute) else "")
    return names


def _is_frozen_record(node: ast.ClassDef) -> bool:
    for decorator in node.decorator_list:
        if isinstance(decorator, ast.Call) and getattr(decorator.func, "id", "") == "dataclass":
            return any(k.arg == "frozen" and getattr(k.value, "value", False) is True for k in decorator.keywords)
    return False


def _definitions_that_are_not_values(tree: ast.Module) -> list[str]:
    problems: list[str] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            problems.append(f"line {node.lineno}: function `{node.name}` (a module here has no function)")
        elif isinstance(node, ast.ClassDef):
            if not (_base_names(node) & VALUE_BASES) and not _is_frozen_record(node):
                problems.append(f"line {node.lineno}: class `{node.name}` is not an enum, a frozen record, a named tuple or a typed dict")
            for member in node.body:
                if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    decorators = _decorator_names(member)
                    if "classmethod" in decorators:
                        problems.append(f"line {member.lineno}: `{node.name}.{member.name}` is a classmethod constructor")
                    elif not (member.name.startswith("__") or decorators & {"property", "cached_property"}):
                        problems.append(f"line {member.lineno}: method `{node.name}.{member.name}` (only properties and dunders)")
    return problems


def test_the_folder_has_a_docstring_that_lists_its_types() -> None:
    init = VOCABULARY / "__init__.py"
    assert init.is_file(), "vocabulary/ needs an __init__.py"
    docstring = ast.get_docstring(ast.parse(init.read_text(encoding="utf-8"))) or ""
    for module in MODULES:
        if module.name == "__init__.py":
            continue
        assert f"`{module.stem}." in docstring, f"{module.name} is not listed in the docstring of vocabulary/__init__.py"


def test_no_module_of_the_lowest_level_imports_the_package() -> None:
    problems = {
        path.relative_to(VOCABULARY).as_posix(): found
        for path in MODULES
        if (found := _imports_of_the_package(ast.parse(path.read_text(encoding="utf-8")), path))
    }

    assert not problems, f"The lowest level imports the package, at runtime or for an annotation: {problems}"


def test_no_module_of_the_lowest_level_defines_anything_but_value_types() -> None:
    problems = {
        path.relative_to(VOCABULARY).as_posix(): found
        for path in MODULES
        if (found := _definitions_that_are_not_values(ast.parse(path.read_text(encoding="utf-8"))))
    }

    assert not problems, (
        f"vocabulary/ holds enums, frozen records, named tuples, typed dicts and constants only: {problems}. "
        "A type with behavior stays with its behavior."
    )


def test_the_checks_reject_what_they_are_meant_to_reject() -> None:
    bad = ast.parse(
        "from dataclasses import dataclass\n"
        "def helper(): pass\n"
        "class Thing:\n    pass\n"
        "@dataclass(frozen=True)\nclass Record:\n    x: int\n    @classmethod\n    def build(cls): return cls(1)\n"
        "    def compute(self): return 1\n"
    )

    problems = _definitions_that_are_not_values(bad)

    assert any("function `helper`" in p for p in problems)
    assert any("class `Thing`" in p for p in problems)
    assert any("classmethod" in p for p in problems)
    assert any("method `Record.compute`" in p for p in problems)
    assert not any("class `Record`" in p for p in problems)
    assert _imports_of_the_package(ast.parse("from ..parser import types\nfrom src.pkg.semantic import x"), VOCABULARY / "location.py")
