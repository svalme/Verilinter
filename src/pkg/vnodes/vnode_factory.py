# vnode/vnode_factory.py
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Callable, Type, TypeVar

from ..parser.types import RawNode, SyntaxTree, Token
from .base_vnode import BaseVNode
from .syntax_vnode import SyntaxVNode
from .token_vnode import TokenVNode

_VNodeT = TypeVar("_VNodeT", bound=BaseVNode)


class VNodeFactory:
    def __init__(self, node_map: Mapping[type[Any], type[BaseVNode]] | None = None) -> None:
        self._node_map: dict[type[Any], type[BaseVNode]] = dict(node_map) if node_map is not None else {}

    def register(self, raw_type: type[Any]) -> Callable[[Type[_VNodeT]], Type[_VNodeT]]:
        def decorator(vnode_class: Type[_VNodeT]) -> Type[_VNodeT]:
            self._node_map[raw_type] = vnode_class
            return vnode_class

        return decorator

    def create(self, raw: RawNode, tree: SyntaxTree) -> BaseVNode:
        # if a vnode is passed in, return it unchanged
        if isinstance(raw, BaseVNode) or hasattr(raw, "raw"):
            return raw  # type: ignore[return-value]

        for base in type(raw).__mro__:
            if base in self._node_map:
                return self._node_map[base](raw, tree)

        if isinstance(raw, Token):
            return TokenVNode(raw, tree)

        return SyntaxVNode(raw, tree)


vnode_factory = VNodeFactory()
