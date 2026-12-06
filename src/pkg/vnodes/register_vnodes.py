# src/pkg/vnodes/register_vnodes.py
from __future__ import annotations

from typing import Any

from ..parser.types import IDENTIFIER_NAME_NODE_TYPES
from .base_vnode import BaseVNode
from .identifier_vnode import IdentifierNameVNode
from .syntax_vnode import SyntaxVNode
from .token_vnode import TokenVNode
from .vnode_factory import VNodeFactory

VNODE_MAPPINGS: dict[type[Any], type[BaseVNode]] = {
    raw_type: IdentifierNameVNode for raw_type in IDENTIFIER_NAME_NODE_TYPES
}


def build_vnode_factory() -> VNodeFactory:
    """Return a fresh VNodeFactory populated with all registered vnode mappings."""
    return VNodeFactory(node_map=VNODE_MAPPINGS)


vnode_factory: VNodeFactory = build_vnode_factory()
