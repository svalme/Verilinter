from __future__ import annotations

from .base_handler import BaseHandler
from ..vnodes.base_vnode import BaseVNode
from ..walk.context import Context
from ..semantic.symbol_table import SymbolTable
from ..vnodes.register_vnodes import vnode_factory
from ..vnodes.vnode_factory import VNodeFactory


class DefaultHandler(BaseHandler[BaseVNode]):
    def __init__(self, factory: VNodeFactory | None = None) -> None:
        self._vnode_factory = factory if factory is not None else vnode_factory

    def children(self, vnode: BaseVNode) -> list[BaseVNode]:
        return [self._vnode_factory.create(child, vnode.tree) for child in vnode.raw_children]

    def update_context(self, ctx: Context, vnode: BaseVNode, _symbol_table: SymbolTable) -> Context:
        return ctx.push(vnode)

    def __str__(self) -> str:
        return "DefaultHandler"
