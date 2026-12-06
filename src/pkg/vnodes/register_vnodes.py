# src/pkg/vnodes/register_vnodes.py
from __future__ import annotations

from .vnode_factory import VNodeFactory, vnode_factory

from .base_vnode import BaseVNode
from ..vocabulary.findings.location import Location
from .syntax_vnode import SyntaxVNode
from .token_vnode import TokenVNode
from .identifier_vnode import IdentifierNameVNode


def build_vnode_factory() -> VNodeFactory:
    """Return a fresh VNodeFactory populated with all registered vnode mappings."""
    return VNodeFactory(node_map=vnode_factory._node_map)
