"""Guards the explicit registration tables.

Every concrete rule, handler, and vnode class is listed in its register_*.py table, and no
class registers itself as an import side effect.
"""

from __future__ import annotations

import ast
import importlib
import inspect
import pkgutil
from collections.abc import Iterator
from pathlib import Path

import pytest

pytestmark = pytest.mark.meta

PKG_ROOT = Path(__file__).resolve().parents[2] / "src" / "pkg"
REGISTRY_NAMES = {
    "rule_runner",
    "symbol_rule_runner",
    "module_rule_runner",
    "dispatch",
    "vnode_factory",
}


def _import_all(package: str) -> None:
    pkg = importlib.import_module(package)
    for info in pkgutil.walk_packages(pkg.__path__, f"{package}."):
        importlib.import_module(info.name)


def _subclasses(cls: type) -> Iterator[type]:
    for sub in cls.__subclasses__():
        yield sub
        yield from _subclasses(sub)


def _unlisted(base: type, listed: set[type], package_prefix: str) -> list[str]:
    return sorted(
        f"{sub.__module__}.{sub.__qualname__}"
        for sub in set(_subclasses(base))
        if sub.__module__.startswith(package_prefix)
        and not inspect.isabstract(sub)
        and sub not in listed
    )


def test_no_class_registers_itself_with_a_registry() -> None:
    offenders: list[str] = []
    for path in PKG_ROOT.rglob("*.py"):
        tree = ast.parse(path.read_bytes())
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            for deco in node.decorator_list:
                target = deco.func if isinstance(deco, ast.Call) else deco
                if (
                    isinstance(target, ast.Attribute)
                    and target.attr == "register"
                    and isinstance(target.value, ast.Name)
                    and target.value.id in REGISTRY_NAMES
                ):
                    offenders.append(f"{path.relative_to(PKG_ROOT)}:{node.name}")
    assert not offenders, "Classes registering on import (list them in register_*.py instead): " + ", ".join(offenders)


def test_every_rule_class_is_listed_in_a_rule_table() -> None:
    from src.pkg.rules.base_rule import Rule
    from src.pkg.rules.base_symbol_rule import BaseSymbolRule
    from src.pkg.rules.register_rules import (
        MODULE_RULE_CLASSES,
        SYMBOL_RULE_CLASSES,
        SYNTAX_RULE_CLASSES,
    )

    _import_all("src.pkg.rules")
    listed = {*SYNTAX_RULE_CLASSES, *SYMBOL_RULE_CLASSES, *MODULE_RULE_CLASSES}
    assert len(listed) == len(SYNTAX_RULE_CLASSES) + len(SYMBOL_RULE_CLASSES) + len(MODULE_RULE_CLASSES), (
        "a rule class appears in more than one rule table, or twice in one"
    )
    missing = _unlisted(Rule, listed, "src.pkg.rules") + _unlisted(BaseSymbolRule, listed, "src.pkg.rules")
    assert not missing, "Rule classes missing from register_rules.py tables: " + ", ".join(sorted(set(missing)))


def test_every_handler_class_is_listed_in_the_handler_table() -> None:
    from src.pkg.handlers.base_handler import BaseHandler
    from src.pkg.handlers.default_handler import DefaultHandler
    from src.pkg.handlers.register_handlers import HANDLER_MAPPINGS

    _import_all("src.pkg.handlers")
    listed = {handler_cls for _, handler_cls in HANDLER_MAPPINGS} | {DefaultHandler}
    missing = _unlisted(BaseHandler, listed, "src.pkg.handlers")
    assert not missing, "Handler classes missing from HANDLER_MAPPINGS: " + ", ".join(missing)


def test_every_vnode_class_is_listed_in_the_vnode_table() -> None:
    from src.pkg.vnodes.base_vnode import BaseVNode
    from src.pkg.vnodes.register_vnodes import VNODE_MAPPINGS
    from src.pkg.vnodes.syntax_vnode import SyntaxVNode
    from src.pkg.vnodes.token_vnode import TokenVNode

    _import_all("src.pkg.vnodes")
    # SyntaxVNode and TokenVNode are the factory's built-in wrappers for nodes and tokens.
    listed = set(VNODE_MAPPINGS.values()) | {SyntaxVNode, TokenVNode}
    missing = _unlisted(BaseVNode, listed, "src.pkg.vnodes")
    assert not missing, "VNode classes missing from VNODE_MAPPINGS: " + ", ".join(missing)
