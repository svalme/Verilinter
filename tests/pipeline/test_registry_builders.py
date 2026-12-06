"""Tests for explicit registry builders and decoupled Dispatch construction."""
from __future__ import annotations

from unittest.mock import Mock

import pytest

from src.pkg.handlers.default_handler import DefaultHandler
from src.pkg.handlers.register_handlers import build_dispatch, dispatch
from src.pkg.rules.register_rules import build_rule_runners, module_rule_runner, rule_runner, symbol_rule_runner
from src.pkg.vnodes.base_vnode import BaseVNode
from src.pkg.vnodes.register_vnodes import build_vnode_factory, vnode_factory
from src.pkg.walk.dispatch import Dispatch


def test_dispatch_without_default_raises_on_unmatched_node() -> None:
    empty = Dispatch()
    vnode = Mock(spec=BaseVNode)
    vnode.raw = object()

    with pytest.raises(RuntimeError, match="no default handler"):
        empty.get(vnode)


def test_build_dispatch_returns_isolated_table_with_injected_factory() -> None:
    factory = build_vnode_factory()
    built = build_dispatch(factory)

    assert built is not dispatch
    assert built._registry.keys() == dispatch._registry.keys()
    assert isinstance(built._default, DefaultHandler)
    assert built._default._vnode_factory is factory
    assert built._default is not dispatch._default

    for raw_cls in built._registry:
        assert built._registry[raw_cls] is not dispatch._registry[raw_cls]


def test_build_rule_runners_returns_isolated_fresh_runners() -> None:
    runners = build_rule_runners()

    assert runners.node is not rule_runner
    assert runners.symbol is not symbol_rule_runner
    assert runners.module is not module_rule_runner
    assert [r.code for r in runners.node._rules] == [r.code for r in rule_runner._rules]
    assert [r.code for r in runners.symbol._rules] == [r.code for r in symbol_rule_runner._rules]
    assert [r.code for r in runners.module._rules] == [r.code for r in module_rule_runner._rules]


def test_build_vnode_factory_is_isolated_from_default() -> None:
    built = build_vnode_factory()
    built._node_map[str] = BaseVNode

    assert str not in vnode_factory._node_map
