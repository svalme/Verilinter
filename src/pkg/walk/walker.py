from collections.abc import Iterator
from typing import Any, Callable

from .dispatch import Dispatch
from .context import Context

from ..vnodes.register_vnodes import *
from ..vnodes.base_vnode import BaseVNode
from ..vnodes.vnode_factory import vnode_factory as default_vnode_factory
from ..resolvers.hierarchical_resolver import resolve_hierarchical_uses
from ..semantic.symbol_table import SymbolTable
from ..parser._syntax_queries.node_cache import NodeCache
from ..parser.types import RawNode, SyntaxTree


_NO_MORE_CHILDREN = object()


class Walker:
    def __init__(self, dispatch: Dispatch, vnode_factory: Any = None) -> None:
        self._dispatch = dispatch
        self._vnode_factory = vnode_factory if vnode_factory is not None else default_vnode_factory
        self._results: list[tuple[BaseVNode, Context]] = []

    @property
    def results(self) -> list[tuple[BaseVNode, Context]]:
        return self._results

    def walk(
        self,
        raw_node: RawNode | BaseVNode,
        tree: SyntaxTree,
        ctx: Context,
        symbol_table: SymbolTable,
        on_node: Callable[[BaseVNode, Context], None] | None = None,
    ) -> None:
        active: set[int] = set()  # the nodes on the path from the root to the node being walked
        frames: list[tuple[Iterator[Any], Any, BaseVNode, int, Context, NodeCache | None]] = []

        def enter(node: RawNode | BaseVNode, ctx: Context) -> None:
            raw = getattr(node, "raw", node)
            nid = id(raw)
            if nid in active:
                return
            active.add(nid)
            vnode = node if isinstance(node, BaseVNode) else self._vnode_factory.create(node, tree)
            handler = self._dispatch.get(vnode)
            parent_cache = getattr(ctx, "node_cache", None)
            ctx = handler.update_context(ctx, vnode, symbol_table)
            node_cache = getattr(ctx, "node_cache", None)
            owned_cache = (
                node_cache
                if on_node is not None and isinstance(node_cache, NodeCache) and node_cache is not parent_cache
                else None
            )
            try:
                if on_node is not None:
                    on_node(vnode, ctx)
                else:
                    self._results.append((vnode, ctx))
                child_iter = iter(handler.children(vnode))
            except BaseException:
                if owned_cache is not None:
                    owned_cache.close()
                active.discard(nid)
                raise
            frames.append((child_iter, handler, vnode, nid, ctx, owned_cache))

        # An explicit stack of frames, so the nesting of the design costs memory and not call stack, and no
        # depth stops the walk. A frame holds the children of one node, produced as the walk reaches them.
        try:
            enter(raw_node, ctx)
            while frames:
                children, handler, vnode, nid, node_ctx, owned_cache = frames[-1]
                child = next(children, _NO_MORE_CHILDREN)
                if child is _NO_MORE_CHILDREN:
                    frames.pop()
                    try:
                        handler.on_exit(node_ctx, vnode, symbol_table)
                    finally:
                        if owned_cache is not None:
                            owned_cache.close()
                        active.discard(nid)
                else:
                    enter(child, node_ctx)
        except BaseException:
            for _children, _handler, _vnode, _nid, _node_ctx, owned_cache in reversed(frames):
                if owned_cache is not None:
                    owned_cache.close()
            frames.clear()
            raise
        resolve_hierarchical_uses(symbol_table)
